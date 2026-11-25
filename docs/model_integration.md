# Robot Intern: connecting language models

The simulator and local agents work without credentials. The backend implements OpenAI Responses and compatible Chat Completions through `agents.py` and `providers.py`. The [current local/cloud configuration guide](additional/local_and_cloud_models.md) covers multiple profiles, keys, Docker and exact backend behavior. SDK sketches and other providers below are learning references. No paid calls were made during implementation.

Configure the legacy environment variables or the new JSON profiles described in the current guide. The default HTTP timeout is 60 seconds; profiles support per-model pacing, timeouts, bounded retries for rate limits/transient HTTP failures, and call ceilings. There is no monetary spending limit. Native Anthropic/Gemini adapters and richer budget policies below remain future work.

## Adapter design

Expose an internal interface `decide(observation, rules, budget) -> Decision`, where a decision contains an integer action, raw response or redacted reference, latency, token usage, provider/model ID, and an error category if applicable. Use separate adapters for OpenAI Responses, OpenAI-compatible Chat Completions, Anthropic Messages, and optionally Gemini. An OpenAI-compatible endpoint supports a subset of an API; do not assume it implements Responses, tools, JSON schemas, or every sampling parameter.

The agent receives the public rules and serialized observation. It returns exactly one primitive action:

```json
{"action": 4}
```

Use provider structured outputs where supported and always validate locally. Require a JSON object containing only `action`; require `type(action) is int` and `0 <= action < 8`. This deliberately rejects booleans, numeric strings, floats, extra fields, markdown fences, and unknown operations. Do not execute code, filesystem commands, URLs, or tools proposed in generated text.

An invalid response consumes one game tick through the simulator's invalid-action path and incurs the same penalty as an invalid in-game action. It must not silently become a valid `wait`. Do not ask for a corrective model response in the primary benchmark. Log parse failures separately from valid-but-inapplicable game actions.

## Credentials and configuration

Create keys in each provider's own console, enable any required billing, and select a model available to that account. You do not need to share keys in chat. The optional OpenAI Developers plugin can help with deeper OpenAI implementation questions, but the project can use the SDK directly.

Keep model identifiers configurable instead of assuming a particular model remains available. Commit a placeholder-only `.env.example` with:

```dotenv
OPENAI_API_KEY=
OPENAI_MODEL=
ANTHROPIC_API_KEY=
ANTHROPIC_MODEL=
GEMINI_API_KEY=
GEMINI_MODEL=
COMPATIBLE_BASE_URL=http://localhost:11434/v1
COMPATIBLE_API_KEY=ollama
COMPATIBLE_MODEL=
```

Use a local ignored `.env` or a secret manager for real values. A `.env` file is not loaded automatically: explicitly call `load_dotenv()` from `python-dotenv` in the entry point or inject variables through the launching process. Provider adapters read from environment variables; run manifests record the variable names and model IDs, never their secret values. Load only the provider chosen for that run.

Suggested Git ignore entries:

```gitignore
.env
.env.*
!.env.example
runs/
.venv/
__pycache__/
```

Install SDKs into the project's virtual environment when implementation starts:

```powershell
python -m pip install openai anthropic google-genai python-dotenv
```

Choose only the required provider packages, then pin tested versions. Keep keys in the Python process, never in a web viewer, public repository, observation, prompt, replay, or uploaded checkpoint. Use different variables for LLM and storage credentials.

## Hosted OpenAI

Follow the [official developer quickstart](https://developers.openai.com/api/docs/quickstart). The sketch below uses configurable credentials/model IDs and returns text for the shared action validator:

```python
import os
from openai import OpenAI

def request_openai(rules: str, observation_json: str) -> str:
    client = OpenAI(
        api_key=os.environ["OPENAI_API_KEY"],
        timeout=30.0,
        max_retries=0,
    )
    response = client.responses.create(
        model=os.environ["OPENAI_MODEL"],
        instructions=rules + '\nReturn only JSON: {"action": integer from 0 to 7}.',
        input=observation_json,
        max_output_tokens=256,
    )
    return response.output_text
```

This is a request sketch, not a complete benchmark adapter. Add usage/error accounting and the shared validator. Tune the output limit on validation scenarios; models that spend output budget on reasoning may need a different limit. Record that limit as part of the condition. Only send sampling parameters supported by the selected model.

## Local open models and compatible hosted providers

For a local start, install Ollama, download a model that fits available RAM/VRAM, and use its local server. See [Ollama's compatibility documentation](https://docs.ollama.com/api/openai-compatibility). Local Ollama requires an SDK key placeholder but ignores it; hosted endpoints generally require real credentials.

```python
import os
from openai import OpenAI

def request_compatible(rules: str, observation_json: str) -> str:
    client = OpenAI(
        base_url=os.environ["COMPATIBLE_BASE_URL"],
        api_key=os.environ["COMPATIBLE_API_KEY"],
        timeout=30.0,
        max_retries=0,
    )
    response = client.chat.completions.create(
        model=os.environ["COMPATIBLE_MODEL"],
        messages=[
            {"role": "system", "content": rules},
            {"role": "user", "content": observation_json},
        ],
        max_tokens=256,
    )
    return response.choices[0].message.content or ""
```

Set the base URL to `http://localhost:11434/v1` and the key to the non-secret placeholder `ollama` for local Ollama. Use the actual downloaded model tag. For a compatible hosted service, replace the URL, model ID, and key with its documented values; test endpoint features before running the benchmark.

For a GPU server later, [vLLM online serving](https://docs.vllm.ai/en/latest/serving/online_serving/) offers another route. Record model revision, quantization, tokenizer, chat template, context limit, and server version. An open-weight model may have license or gated-download conditions. Local inference avoids per-request API billing but still uses local compute.

## Anthropic and Gemini

| Provider | Setup reference | Project integration |
| --- | --- | --- |
| Anthropic | [Official API overview](https://platform.claude.com/docs/en/api/overview) | Use the `anthropic` SDK and Messages API. Read `ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL`; pass rules as system instructions and the observation as user content. Extract text blocks and usage into the common result type. |
| Gemini | [Official getting-started guide](https://ai.google.dev/gemini-api/docs/quickstart) | Use the `google-genai` SDK with `GEMINI_API_KEY` and `GEMINI_MODEL`; map system instructions, text output, usage, and provider errors into the same interface. |

Do not simply change the base URL for a native API with a different request format. Provider-specific parameters remain adapter responsibilities. The local action validator and game rules are shared across all adapters.

## Runtime policy and fair comparison

Start with stateless calls: rules plus current observation, one response per game decision, no external tools. A later memory condition may retain a bounded history or summary, but its context budget and reset behavior must be documented. RL recurrent policies belong in a corresponding memory comparison.

For a primary benchmark, propose a 30-second request timeout, at most two transport retries for transient errors with bounded backoff, and no retries for authentication errors, invalid output, or game mistakes. Disable SDK-internal retries so all attempts are counted. A request timeout can still be billable; preserve usage when known and mark unknown cost as unknown. Retry behavior must not grant an extra game decision.

If transport retries are exhausted, end the episode as an infrastructure failure and report it separately; do not assign the model a fabricated task failure or silently remove it from availability statistics. Include a sensitivity report if infrastructure failures materially affect the result.

Enforce maximum calls, tokens, elapsed inference time, and estimated spend per run. Reserve a conservative amount for the next request before issuing it, and stop scheduling calls when the remaining budget cannot cover it. Provider pricing can change; store the rate table and retrieval date, distinguish cached-token rates where relevant, and show unpriced usage explicitly.

Measure game performance in logical steps and inference performance in wall-clock latency. Record invalid-output rate, inapplicable-action rate, call count, input/output tokens, cost estimates, and context strategy. Hosted model aliases and low temperature do not guarantee deterministic replay; save actual actions and responses needed for diagnosis without exposing credentials.

## Connection checklist

1. Select one provider and model; configure only its environment variables.
2. Send a small manually inspected observation and validate the response.
3. Run one short fixture with a strict budget and inspect request/usage logs.
4. Confirm a missing key and malformed response produce explicit errors without leaking secrets.
5. Evaluate frozen prompts on the shared held-out suite; do not tune on final test results.
