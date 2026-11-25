import hashlib
import json
import os
import random
import time
from pathlib import Path

from . import llm_options
from .engine import scripted_action
from .llm_observation import (
    VERSION as LLM_OBSERVATION_VERSION,
)
from .llm_observation import (
    observation as llm_observation,
)
from .providers import InferenceError, infer, legacy_profile, profiles

RULES = """You control Tango, an office robot on a 10x10 grid, origin top-left.
Return ONLY a JSON object {"action": n}. Actions: 0 north, 1 east, 2 south,
3 west, 4 interact, 5 charge, 6 wait, 7 return_item at the original source.
Coordinates are [x,y]. North=(x,y-1), east=(x+1,y), south=(x,y+1),
west=(x-1,y). The text grid has y=0 at the top and x=0 at the left.

BATTERY CHECK FIRST, every turn, even if you are carrying an item or at a job tile.
If battery_plan.enabled is true:
1. If can_charge_here is true, choose action 5. Repeat each turn until battery
   reaches 100. You keep the carried item while charging unless its deadline expires.
2. If recharge_before_work is true and you can reach the charger, go there now.
   Pick a walkable move with the smallest steps_to_charger. Keep following those
   distances until you arrive. Do not spend a turn working, waiting, or dropping
   the item on the way. You must arrive with at least 1 battery to stay operational.
3. When selecting a job, use jobs_with_enough_battery. Its energy budget includes
   walking, remaining interactions, and the trip back to the charger. Check again
   after every action. If there is no work and battery is 90 or less, use the idle
   time to get to the charger and refill if you can reach it.
If the charger is already out of reach, only attempt work you can still complete.

Check task_progress before choosing an action. The carrying_item boolean tells
you whether pickup is complete. Job ID 0 is a real job. If carrying_item is true,
the pickup is finished. Move to held_item.use_at and interact there to do the
remaining work. Do not try to collect again. If carrying_item is false, pick an
unfinished released job and move to its source to collect it. Choose action 4
only when interact_available_here is true. While carrying an item, use each move's
steps_to_held_item_destination to compare walkable moves. After each interaction,
check carrying_item and work_interactions_remaining before deciding to repeat it.
Keep moving toward the same service location until interaction makes progress,
unless battery or a deadline requires changing the plan. Review recent_transitions:
do not alternate opposing moves indefinitely. Backtracking after collecting an
item or to detour around furniture is allowed. Use walkable movement destinations
to avoid collisions; these are local legality information, not a planned route.
Furniture cells are blocked. Stand on a job's source and interact to collect;
then stand on its destination and interact to finish work. Coffee collection
requires two interactions; cleaning needs two destination interactions and
repair needs three. One inventory slot. At a shared source the engine selects
earliest deadline then lowest job ID. Charge on the charger. Moves cost 1 battery,
interactions 2; charging adds 10. Tasks reward 10 (repair 15), speed bonus up to 2,
each tick costs .05, invalid action costs .5, expired task costs 5, empty battery 10.
Finish tasks quickly before their deadlines and do not run out of battery.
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
    from .full_q import checkpoint_path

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
            from .full_q import checkpoint_path, load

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
                from .rl_env import encode_observation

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
