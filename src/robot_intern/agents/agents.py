import hashlib
import json
import os
import random
import time
from pathlib import Path

from .llm import options as llm_options
from ..core.engine import scripted_action
from .llm.observation import (
    VERSION as LLM_OBSERVATION_VERSION,
)
from .llm.observation import (
    observation as llm_observation,
)
from .llm.providers import InferenceError, infer, legacy_profile, profiles

RULES = """You control Tango, an office robot on a 10x10 grid, origin top-left.
Return ONLY a JSON object {"action": n}. Actions: 0 north, 1 east, 2 south,
3 west, 4 interact, 5 charge, 6 wait, 7 return_item at the original source.
Coordinates are [x,y]. North=(x,y-1), east=(x+1,y), south=(x,y+1),
west=(x-1,y). The text grid has y=0 at the top and x=0 at the left.

YOUR GOAL IS COMPLETED TASKS. A task earns 10 (repair 15) plus a speed bonus up
to 2. An expired task costs 5. An empty battery costs 10 and ends your shift.
Each tick costs .05 and an invalid action costs .5. Charging never earns points:
it only buys enough battery to finish more tasks. A robot that sits on the
charger while released tasks expire is doing a bad job.

DECIDE EVERY TURN IN THIS ORDER (stop at the first rule that applies):
1. battery_plan.should_charge_here is true -> action 5. You keep a carried item
   while charging. Stop charging as soon as should_charge_here becomes false.
2. battery_plan.recharge_before_work is true and you are not on the charger
   (steps_to_charger > 0) -> walk to the charger: pick the
   walkable move with the smallest steps_to_charger. Do not work, wait or drop
   the item on the way.
3. carrying_item is true -> finish that job. If interact_available_here is true,
   action 4. Otherwise pick the walkable move with the smallest
   steps_to_held_item_destination.
4. Pick ONE target job and keep it until it is collected: among
   time_plan.jobs_finishable_before_deadline that are also in
   battery_plan.jobs_with_enough_battery, take the smallest ticks_until_deadline.
   If interact_available_here is true for it, action 4. Otherwise pick the
   walkable move with the smallest steps_to_job_source[target id].
5. battery_plan.idle_top_up is true -> walk to the charger as in rule 2.
6. Otherwise action 6 (wait).

NEVER charge (action 5) when should_charge_here is false: charging at 100 is an
invalid action, and topping up while work is available wastes ticks that the
tasks need. Battery budgets already plan for the end of the shift: when the shift
is about to end you do not need to return to the charger, so keep working until
time_plan.ticks_remaining_in_shift reaches 0.

Movement: only choose moves with walkable true; furniture (#) is blocked and a
blocked move wastes a tick. Distances in movement_actions are true walking
distances around furniture, so the smallest value is always a correct next step,
even if it seems to lead sideways or backwards. Review recent_transitions and
movement_loop_detected: do not alternate between the same two cells.

Rules of the office: stand on a job's source and interact to collect, then stand
on its destination and interact to finish. Coffee pickup needs 2 interactions;
cleaning needs 2 destination interactions and repair needs 3. One inventory slot.
Job ID 0 is a real job. At a shared source the engine hands over the earliest
deadline job first. Moves, waits and invalid actions cost 1 battery, interactions
2; charging adds 10 per tick on the charger.
"""


def catalog():
    entries = [
        {
            "id": "scripted-edf",
            "name": "Deadline Dynamo",
            "family": "Scripted",
            "description": "Earliest deadline + shortest paths",
            "available": True,
        },
        {
            "id": "scripted-nearest",
            "name": "Shortcut Scout",
            "family": "Scripted",
            "description": "Nearest job + shortest paths",
            "available": True,
        },
        {
            "id": "random",
            "name": "Chaos Intern",
            "family": "Baseline",
            "description": "Seeded random primitive actions",
            "available": True,
        },
    ]
    from ..rl.full_q import checkpoint_path

    ready = checkpoint_path().is_file()
    entries.append(
        {
            "id": "qlearning",
            "name": "Q-learning Intern",
            "family": "RL",
            "available": ready,
            "description": "Learned task selection + navigation skills"
            if ready
            else "Train with --algorithm qlearning --track full",
        }
    )
    for algo in ("ppo", "dqn", "a2c"):
        value = os.getenv(f"{algo.upper()}_MODEL_PATH", "")
        available = bool(value and Path(value).is_file())
        entries.append(
            {
                "id": algo,
                "name": algo.upper() + " Intern",
                "family": "RL",
                "available": available,
                "description": "Local trained checkpoint"
                if available
                else f"Train a checkpoint and set {algo.upper()}_MODEL_PATH",
            }
        )
    for provider in ("openai", "compatible"):
        model = os.getenv(f"{provider.upper()}_MODEL", "")
        profile = legacy_profile(provider)
        ready = bool(profile and profile.ready())
        entries.append(
            {
                "id": provider,
                "name": model
                or ("OpenAI" if provider == "openai" else "Local / compatible LLM"),
                "family": "LLM",
                "available": ready,
                "description": "Server-side inference"
                if ready
                else f"Configure {provider.upper()} credentials/model in .env",
            }
        )
    for profile in profiles().values():
        description = (
            "Task options with shared navigation"
            if profile.control_mode == "options"
            else "Configured inference endpoint"
        )
        entries.append(
            {
                "id": profile.id,
                "name": profile.name,
                "family": "LLM",
                "available": profile.ready(),
                "description": description
                if profile.ready()
                else "Set the API key on the backend",
            }
        )
    return entries


class Policy:
    def __init__(self, model_id, seed):
        self.id = model_id
        self.rng = random.Random(seed)
        self.calls = self.tokens = 0
        self.inference_stats = {"retries": 0, "rate_wait_ms": 0.0}
        self.latency_ms = 0.0
        self.model = None
        self.full_q = None
        self.option = None
        self.option_decisions = 0
        self.forced_options = 0
        metadata = next((m for m in catalog() if m["id"] == model_id), None)
        if not metadata or not metadata["available"]:
            raise ValueError("Selected model is not configured or available")
        self.name = metadata["name"]
        if model_id == "qlearning":
            from ..rl.full_q import checkpoint_path, load

            self.full_q, _ = load(checkpoint_path())
            self.name += (
                " · " + hashlib.sha256(checkpoint_path().read_bytes()).hexdigest()[:8]
            )
        self.profile = (
            profiles().get(model_id)
            if model_id.startswith("llm-")
            else legacy_profile(model_id)
        )
        self.api_key = (
            os.getenv(self.profile.api_key_env)
            if self.profile and self.profile.api_key_env
            else None
        )
        if self.profile:
            using_options = self.profile.control_mode == "options"
            self.rules = llm_options.RULES if using_options else RULES
            self.observation_version = (
                llm_options.VERSION if using_options else LLM_OBSERVATION_VERSION
            )
            self.prompt_signature = hashlib.sha256(
                (self.rules + self.observation_version).encode()
            ).hexdigest()[:8]
            self.name += " · " + self.profile.signature() + "-" + self.prompt_signature
        if model_id in ("ppo", "dqn", "a2c"):
            from stable_baselines3 import A2C, DQN, PPO

            algo = {"ppo": PPO, "dqn": DQN, "a2c": A2C}[model_id]
            self.model = algo.load(
                os.environ[f"{model_id.upper()}_MODEL_PATH"], device="cpu"
            )
            with Path(os.environ[f"{model_id.upper()}_MODEL_PATH"]).open(
                "rb"
            ) as checkpoint:
                checkpoint_hash = hashlib.file_digest(checkpoint, "sha256").hexdigest()[
                    :8
                ]
            self.name += " · " + checkpoint_hash

    def act(self, game):
        started = time.perf_counter()
        try:
            if self.id == "random":
                return self.rng.randrange(8)
            if self.id.startswith("scripted-"):
                return scripted_action(
                    game, "nearest" if self.id.endswith("nearest") else "deadline"
                )
            if self.full_q is not None:
                return self.full_q.act(game)
            if self.model is not None:
                from ..rl.rl_env import encode_observation

                action, _ = self.model.predict(
                    encode_observation(game), deterministic=True
                )
                return int(action)
            if self.profile.control_mode == "options":
                return self._act_option(game)
            reply = self._ask(llm_observation(game), "action")
            return reply if type(reply) is int and 0 <= reply < 8 else -1
        finally:
            self.latency_ms += (time.perf_counter() - started) * 1000

    def _act_option(self, game):
        if self.option is not None and not self.option.done(game):
            return self.option.primitive(game)

        available = llm_options.choices(game)
        if len(available) == 1:
            self.forced_options += 1
            option = next(iter(available.values()))
        else:
            self.option_decisions += 1
            reply = self._ask(llm_options.option_observation(game, available), "option")
            if not isinstance(reply, str) or reply not in available:
                return -1
            option = available[reply]
        self.option = option
        return option.primitive(game)

    def _check_budget(self):
        if self.calls >= self.profile.max_calls:
            raise InferenceError(
                "call_budget",
                "The configured LLM call budget has been reached. Increase "
                "max_calls for a new run.",
            )

    def _ask(self, observation, expected_key):
        def count_attempt():
            self._check_budget()
            self.calls += 1

        self._check_budget()
        text, tokens = infer(
            self.profile,
            self.api_key,
            self.rules,
            json.dumps(observation),
            self.inference_stats,
            count_attempt,
        )
        self.tokens += tokens
        try:
            reply = json.loads(text)
        except (ValueError, TypeError):
            return None
        return (
            reply[expected_key]
            if isinstance(reply, dict) and reply.keys() == {expected_key}
            else None
        )

    def metrics(self):
        result = {
            "calls": self.calls,
            "tokens": self.tokens,
            "decision_ms": round(self.latency_ms, 2),
        }
        if self.profile:
            result.update(
                inference_model=self.profile.model,
                inference_api=self.profile.api,
                configuration=self.profile.signature(),
            )
            result.update(
                retries=self.inference_stats["retries"],
                rate_wait_ms=round(self.inference_stats["rate_wait_ms"], 2),
            )
            result.update(
                observation_version=self.observation_version,
                prompt_signature=self.prompt_signature,
                control_mode=self.profile.control_mode,
            )
            if self.profile.control_mode == "options":
                result.update(
                    option_decisions=self.option_decisions,
                    forced_options=self.forced_options,
                )
        if self.full_q:
            result.update(
                algorithm="hierarchical-tabular-qlearning",
                option_decisions=self.full_q.decisions,
                unseen_option_states=self.full_q.unseen_decisions,
            )
        return result
