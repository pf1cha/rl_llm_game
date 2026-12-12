import hashlib
import json
import math
from pathlib import Path

from ..core.engine import VERSION, Job, OfficeGame
from ..core.office import OFFICE

TRACK = "tutorial-fixed-delivery"


def tutorial_game(seed=0):
    job = Job(
        0,
        "delivery",
        list(OFFICE["services"]["documents"]),
        list(OFFICE["desks"][0]),
        0,
        10**9,
    )
    return OfficeGame(
        [job], horizon=120, seed=seed, battery_enabled=False, speed_bonus=False
    )


def tabular_key(game):
    stage = (
        2
        if game.jobs[0].status == "completed"
        else 1
        if game.inventory is not None
        else 0
    )
    return f"{game.position[0]},{game.position[1]},{stage}"


def environment_signature():
    raw = json.dumps(
        {"office": OFFICE, "engine": VERSION, "track": TRACK, "horizon": 120},
        sort_keys=True,
    )
    return hashlib.sha256(raw.encode()).hexdigest()


def epsilon_at(episode, episodes, start=1.0, end=0.05, decay_fraction=0.8):
    return start + (end - start) * min(1.0, episode / max(1, episodes * decay_fraction))


class TabularAgent:
    def __init__(self, table=None):
        self.table = table if table is not None else {}

    def row(self, state):
        return self.table.setdefault(state, [0.0] * 8)

    def action(self, state, rng=None, epsilon=0.0):
        if rng is not None and rng.random() < epsilon:
            return rng.randrange(8)
        values = self.table.get(state, [0.0] * 8)
        best = [i for i, value in enumerate(values) if value == max(values)]
        return rng.choice(best) if rng is not None else best[0]

    def update(
        self,
        state,
        action,
        reward,
        next_state,
        terminated,
        alpha,
        gamma,
        next_action=None,
    ):
        future = 0.0
        if not terminated:
            next_values = self.row(next_state)
            future = (
                max(next_values) if next_action is None else next_values[next_action]
            )
        old = self.row(state)[action]
        self.row(state)[action] = old + alpha * (reward + gamma * future - old)


def load_checkpoint(path):
    checkpoint = json.loads(Path(path).read_text(encoding="utf-8"))
    if checkpoint.get("format_version") != 1 or checkpoint.get("track") != TRACK:
        raise ValueError(
            "Unsupported tabular checkpoint. Retrain using the current trainer."
        )
    if checkpoint.get("environment_signature") != environment_signature():
        raise ValueError(
            "Office/rules differ from this checkpoint. Retrain before evaluating."
        )
    if checkpoint.get("algorithm") not in ("qlearning", "sarsa"):
        raise ValueError("Unsupported tabular algorithm")
    table = checkpoint.get("table")
    if not isinstance(table, dict) or not table:
        raise ValueError("Checkpoint must contain a nonempty Q-table")
    for key, values in table.items():
        parts = key.split(",")
        if (
            len(parts) != 3
            or not all(part.isdigit() for part in parts)
            or not (
                0 <= int(parts[0]) < 10
                and 0 <= int(parts[1]) < 10
                and 0 <= int(parts[2]) < 3
            )
        ):
            raise ValueError("Invalid Q-table state")
        if (
            not isinstance(values, list)
            or len(values) != 8
            or not all(type(v) in (int, float) and math.isfinite(v) for v in values)
        ):
            raise ValueError("Q-table rows must contain eight finite numbers")
    return TabularAgent(table), checkpoint
