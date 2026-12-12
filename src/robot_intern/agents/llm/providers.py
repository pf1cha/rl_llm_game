import hashlib
import json
import math
import os
import random
import re
import threading
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator

from ...core.office import ROOT


class ModelProfile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str = Field(pattern=r"^llm-[a-z0-9][a-z0-9_-]{0,63}$")
    name: str = Field(min_length=1, max_length=100)
    model: str = Field(min_length=1, max_length=200)
    base_url: str
    api: Literal["chat_completions", "responses"] = "chat_completions"
    control_mode: Literal["primitive", "options"] = "primitive"
    api_key_env: str | None = None
    timeout_seconds: float = Field(default=60, ge=1, le=600, allow_inf_nan=False)
    max_tokens: int = Field(default=256, ge=16, le=32768)
    max_calls: int = Field(default=600, ge=1, le=10000)
    requests_per_minute: int = Field(default=0, ge=0, le=100000)
    max_retries: int = Field(default=3, ge=0, le=10)
    retry_budget_seconds: float = Field(default=180, ge=1, le=600, allow_inf_nan=False)
    extra_body: dict = Field(default_factory=dict)

    @field_validator("base_url")
    @classmethod
    def valid_url(cls, value):
        url = urlsplit(value)
        if (
            url.scheme not in ("http", "https")
            or not url.hostname
            or url.username
            or url.password
            or url.query
            or url.fragment
        ):
            raise ValueError("Use an HTTP(S) API base URL without embedded credentials")
        return value.rstrip("/")

    @field_validator("api_key_env")
    @classmethod
    def valid_env(cls, value):
        if value is not None and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
            raise ValueError("api_key_env must be an environment variable name")
        return value

    @field_validator("extra_body")
    @classmethod
    def safe_parameters(cls, value):
        allowed = {
            "temperature",
            "top_p",
            "seed",
            "reasoning_effort",
            "response_format",
            "chat_template_kwargs",
            "stop",
            "frequency_penalty",
            "presence_penalty",
        }
        if value.keys() - allowed:
            raise ValueError("Unsupported extra_body parameter")
        return value

    def ready(self):
        return not self.api_key_env or bool(os.getenv(self.api_key_env))

    def signature(self):
        values = self.model_dump(exclude={"id", "name", "api_key_env"})
        if self.control_mode == "primitive":
            values.pop("control_mode")
        return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()[
            :12
        ]


def profiles():
    configured = os.getenv("MODEL_CONFIG_PATH")
    path = Path(configured) if configured else ROOT / "configs/models.local.json"
    if not path.is_absolute():
        path = ROOT / path
    if not path.exists() and not configured:
        return {}
    try:
        values = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(values, list) or len(values) > 100:
            raise ValueError("Expected a list of at most 100 profiles")
        result = {}
        for value in values:
            profile = ModelProfile.model_validate(value)
            if profile.id in result:
                raise ValueError("Duplicate profile ID")
            result[profile.id] = profile
        return result
    except (OSError, ValueError, TypeError):
        raise ValueError(
            "Invalid model configuration. Check MODEL_CONFIG_PATH and the model profile schema."
        ) from None


def legacy_profile(model_id):
    if model_id == "openai" and os.getenv("OPENAI_MODEL"):
        return ModelProfile(
            id="llm-legacy-openai",
            name=os.environ["OPENAI_MODEL"],
            model=os.environ["OPENAI_MODEL"],
            base_url="https://api.openai.com/v1",
            api="responses",
            api_key_env="OPENAI_API_KEY",
            max_calls=int(os.getenv("LLM_MAX_CALLS", "600")),
        )
    if (
        model_id == "compatible"
        and os.getenv("COMPATIBLE_MODEL")
        and os.getenv("COMPATIBLE_BASE_URL")
    ):
        return ModelProfile(
            id="llm-legacy-compatible",
            name=os.environ["COMPATIBLE_MODEL"],
            model=os.environ["COMPATIBLE_MODEL"],
            base_url=os.environ["COMPATIBLE_BASE_URL"],
            api_key_env="COMPATIBLE_API_KEY"
            if os.getenv("COMPATIBLE_API_KEY")
            else None,
            max_calls=int(os.getenv("LLM_MAX_CALLS", "600")),
        )
    return None


class InferenceError(RuntimeError):
    def __init__(self, code, message):
        self.code = code
        self.public_message = message
        super().__init__(message)


def failure(exc):
    if isinstance(exc, InferenceError):
        return exc.code, exc.public_message
    if isinstance(exc, httpx.TimeoutException):
        return (
            "timeout",
            "Model request timed out. Check provider availability or increase timeout_seconds.",
        )
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        if status in (401, 403):
            return (
                "authentication",
                (
                    "Model authentication/access failed. Check the backend API key and "
                    "model permissions."
                ),
            )
        if status == 429:
            return (
                "rate_limit",
                (
                    "Provider rate limit remained active after retries. Wait before "
                    "starting a new run or lower requests_per_minute."
                ),
            )
        if status == 402:
            return (
                "billing",
                (
                    "Provider rejected the request for billing/credit reasons. Check "
                    "your inference balance."
                ),
            )
        return (
            "provider_http",
            (
                f"Model provider returned HTTP {status}. Check model configuration and "
                "provider availability."
            ),
        )
    if isinstance(exc, httpx.RequestError):
        return (
            "connection",
            "Could not reach the model provider. Check the endpoint and network connection.",
        )
    return (
        "invalid_response",
        "Model inference failed. Check the provider response format and backend configuration.",
    )


def header_delay(value):
    if value is None:
        return None
    try:
        delay = float(value.removesuffix("s"))
    except ValueError:
        try:
            delay = (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds()
        except (ValueError, TypeError, OverflowError):
            return None
    return max(0.0, delay) if math.isfinite(delay) else None


class RateGate:
    def __init__(self):
        self.lock = threading.Lock()
        self.next_at = 0.0
        self.server_rpm = 0
        self.configured_rpm = 0

    def acquire(self, rpm, deadline, stats):
        while True:
            with self.lock:
                if rpm > 0:
                    self.configured_rpm = (
                        min(self.configured_rpm, rpm) if self.configured_rpm else rpm
                    )
                now = time.monotonic()
                delay = max(0.0, self.next_at - now)
                if now + delay >= deadline:
                    raise InferenceError(
                        "rate_limit",
                        "Provider pacing/retry wait exceeded retry_budget_seconds. "
                        "Lower the request rate or try again later.",
                    )
                if not delay:
                    limits = [
                        x for x in (self.configured_rpm, self.server_rpm) if x > 0
                    ]
                    self.next_at = now + (60 / min(limits) if limits else 0)
                    return
            started = time.monotonic()
            time.sleep(min(delay, 1.0))
            stats["rate_wait_ms"] += (time.monotonic() - started) * 1000

    def observe(self, response, retry_delay=None):
        with self.lock:
            try:
                limit = int(response.headers.get("x-ratelimit-limit-requests", "0"))
                if limit > 0:
                    self.server_rpm = limit
                    self.next_at = max(self.next_at, time.monotonic() + 60 / limit)
            except ValueError:
                pass
            delays = [retry_delay or 0.0]
            for kind in ("requests", "tokens"):
                if response.headers.get(f"x-ratelimit-remaining-{kind}") == "0":
                    delays.append(
                        header_delay(response.headers.get(f"x-ratelimit-reset-{kind}"))
                        or 0.0
                    )
            self.next_at = max(self.next_at, time.monotonic() + max(delays))


_gates = {}
_gates_lock = threading.Lock()


def gate_for(profile):
    with _gates_lock:
        return _gates.setdefault((profile.base_url, profile.model), RateGate())


def infer(profile, api_key, rules, observation, stats=None, on_attempt=None):
    stats = stats if stats is not None else {"retries": 0, "rate_wait_ms": 0.0}
    deadline = time.monotonic() + profile.retry_budget_seconds
    gate = gate_for(profile)
    headers = {"Authorization": "Bearer " + api_key} if api_key else {}
    body = {"model": profile.model, **profile.extra_body, "stream": False}
    if profile.api == "responses":
        endpoint = "/responses"
        body.update(
            instructions=rules,
            input=observation,
            max_output_tokens=profile.max_tokens,
            store=False,
        )
    else:
        endpoint = "/chat/completions"
        body.update(
            messages=[
                {"role": "system", "content": rules},
                {"role": "user", "content": observation},
            ],
            max_tokens=profile.max_tokens,
        )
    with httpx.Client(timeout=profile.timeout_seconds, trust_env=False) as client:
        for attempt in range(profile.max_retries + 1):
            gate.acquire(profile.requests_per_minute, deadline, stats)
            if on_attempt:
                on_attempt()
            if attempt:
                stats["retries"] += 1
            response = client.post(
                profile.base_url + endpoint,
                headers=headers,
                json=body,
                timeout=min(
                    profile.timeout_seconds, max(0.01, deadline - time.monotonic())
                ),
            )
            retryable = response.status_code in (429, 502, 503, 504)
            delay = (
                header_delay(response.headers.get("Retry-After")) if retryable else None
            )
            if retryable and delay is None:
                delay = min(30.0, 2.0**attempt) + random.uniform(0, 0.25)
            gate.observe(response, delay)
            if retryable and attempt < profile.max_retries:
                continue
            response.raise_for_status()
            data = response.json()
            break
    if profile.api == "responses":
        text = "".join(
            part.get("text", "")
            for item in data.get("output", [])
            for part in item.get("content", [])
            if part.get("type") == "output_text"
        )
    else:
        text = data["choices"][0]["message"]["content"]
    usage = data.get("usage") or {}
    tokens = usage.get("total_tokens")
    if tokens is None:
        tokens = usage.get("input_tokens", 0) + usage.get("output_tokens", 0)
    return text, tokens
