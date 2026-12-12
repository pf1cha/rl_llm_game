import hashlib
import json
import math
import random
import time
from functools import lru_cache
from pathlib import Path

from ..core.engine import KINDS, VERSION, OfficeGame, schedule
from ..core.office import OFFICE, route

TRACK = "full-office-options-v1"
ACTION_NAMES = [*KINDS, "recharge", "wait"]


@lru_cache(maxsize=10000)
def path(start, end):
    return tuple(route(start, end) or ())


def signature():
    return hashlib.sha256(
        json.dumps(
            {"track": TRACK, "engine": VERSION, "office": OFFICE}, sort_keys=True
        ).encode()
    ).hexdigest()


def legal_options(game):
    held = next((j for j in game.active() if j.id == game.inventory), None)
    kinds = {held.kind} if held else {j.kind for j in game.active()}
    options = [i for i, kind in enumerate(KINDS) if kind in kinds]
    if game.battery < 100:
        options.append(4)
    if not kinds:
        options.append(5)
    return options or [5]


def state_key(game, coarse=False):
    active = game.active()
    held = next((j for j in active if j.id == game.inventory), None)
    presence = sum(
        1 << i for i, kind in enumerate(KINDS) if any(j.kind == kind for j in active)
    )
    battery = min(10, game.battery // 10)
    inventory = KINDS.index(held.kind) + 1 if held else 0
    if coarse:
        return f"{battery},{inventory},{presence}"
    urgent = sum(
        1 << i
        for i, kind in enumerate(KINDS)
        if any(j.kind == kind and j.deadline - game.tick < 40 for j in active)
    )
    job_count = min(3, len(active))
    time_bucket = min(2, (game.horizon - game.tick) // 100)
    return f"{battery},{inventory},{presence},{urgent},{job_count},{time_bucket}"


class Option:
    def __init__(self, game, action):
        self.action = action
        self.started = game.tick
        self.job_id = None
        if action < 4:
            jobs = [j for j in game.active() if j.kind == KINDS[action]]
            held = next((j for j in jobs if j.id == game.inventory), None)
            self.job_id = (held or min(jobs, key=lambda j: (j.deadline, j.id))).id

    def done(self, game):
        if game.done or game.tick - self.started >= 100:
            return True
        if self.action == 4:
            return game.battery >= 100
        if self.action == 5:
            return game.tick > self.started
        if game.inventory is not None and game.inventory != self.job_id:
            return True
        return not any(j.id == self.job_id for j in game.active())

    def primitive(self, game):
        if self.action == 5:
            return 6
        if self.action == 4:
            target = OFFICE["charger"]
            at_target = 5
        else:
            job = next(j for j in game.active() if j.id == self.job_id)
            target = job.destination if game.inventory == job.id else job.source
            at_target = 4
        moves = path(tuple(game.position), tuple(target))
        return moves[0] if moves else at_target


class FullQ:
    def __init__(self, table=None, coarse=None):
        self.table = table or {}
        self.coarse = coarse or {}
        self.option = None
        self.unseen_decisions = 0
        self.decisions = 0

    def choose(self, game, rng=None, epsilon=0):
        legal = legal_options(game)
        key = state_key(game)
        self.decisions += 1
        if key not in self.table:
            self.unseen_decisions += 1
        row = self.table.get(key, self.coarse.get(state_key(game, True), [0.0] * 6))
        if rng and rng.random() < epsilon:
            return rng.choice(legal)
        best = max(row[a] for a in legal)
        tied = [a for a in legal if row[a] == best]
        return rng.choice(tied) if rng else tied[0]

    def act(self, game):
        if self.option is None or self.option.done(game):
            self.option = Option(game, self.choose(game))
        return self.option.primitive(game)

    def update(self, key, coarse_key, action, reward, steps, game, alpha, gamma):
        for table, old_key, next_key in (
            (self.table, key, state_key(game)),
            (self.coarse, coarse_key, state_key(game, True)),
        ):
            row = table.setdefault(old_key, [0.0] * 6)
            nxt = table.get(next_key, [0.0] * 6)
            future = 0 if game.terminated else max(nxt[a] for a in legal_options(game))
            row[action] += alpha * (reward + gamma**steps * future - row[action])


def checkpoint_path():
    import os

    from ..core.office import ROOT

    value = os.getenv("QLEARNING_MODEL_PATH")
    return Path(value) if value else ROOT / "models/qlearning-full.json"


def load(pathname):
    data = json.loads(Path(pathname).read_text(encoding="utf-8"))
    if data.get("track") != TRACK or data.get("environment_signature") != signature():
        raise ValueError(
            "Q-learning checkpoint has incompatible rules/office; train the full track"
        )
    for name, dimensions in (("table", 6), ("coarse", 3)):
        table = data.get(name)
        if not isinstance(table, dict) or not table:
            raise ValueError("Missing Q-table")
        for key, row in table.items():
            parts = key.split(",")
            limits = [10, 4, 15, 15, 3, 2][:dimensions]
            if len(parts) != dimensions or not all(
                p.isdigit() and 0 <= int(p) <= limit for p, limit in zip(parts, limits)
            ):
                raise ValueError("Invalid Q-learning state key")
            if (
                not isinstance(row, list)
                or len(row) != 6
                or not all(type(x) in (int, float) and math.isfinite(x) for x in row)
            ):
                raise ValueError("Invalid Q-learning values")
    return FullQ(data["table"], data["coarse"]), data


def train(args):
    rng = random.Random(args.seed)
    learner = FullQ()
    records = []
    started = time.perf_counter()
    from .tabular import epsilon_at

    for episode in range(args.episodes):
        seed = rng.randrange(2**31)
        count = rng.randint(1, args.tasks)
        rate = rng.choice([0.02, 0.05, 0.08, 0.15])
        game = OfficeGame(
            schedule(seed, count, rate, args.horizon), horizon=args.horizon, seed=seed
        )
        epsilon = epsilon_at(
            episode,
            args.episodes,
            args.epsilon_start,
            args.epsilon_end,
            args.epsilon_decay,
        )
        while not game.done:
            key, coarse_key = state_key(game), state_key(game, True)
            action = learner.choose(game, rng, epsilon)
            option = Option(game, action)
            reward, steps = 0.0, 0
            while not option.done(game):
                reward += args.gamma**steps * game.step(option.primitive(game))
                steps += 1
            learner.update(
                key, coarse_key, action, reward, steps, game, args.alpha, args.gamma
            )
        records.append(
            {
                "episode": episode + 1,
                "seed": seed,
                "tasks": count,
                "epsilon": epsilon,
                "return": game.score,
                "steps": game.tick,
                "completed": sum(j.status == "completed" for j in game.jobs),
                "success": game.reason == "success",
            }
        )
        if (episode + 1) % 1000 == 0:
            recent = records[-1000:]
            mean_return = sum(r["return"] for r in recent) / len(recent)
            completion = sum(r["completed"] for r in recent) / sum(
                r["tasks"] for r in recent
            )
            print(
                f"Episode {episode + 1}: return {mean_return:.2f}; "
                f"task completion {completion:.1%}",
                flush=True,
            )
    output = Path(args.output or "models/qlearning-full.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "algorithm": "hierarchical-tabular-qlearning",
        "track": TRACK,
        "environment_signature": signature(),
        "seed": args.seed,
        "episodes": args.episodes,
        "max_tasks": args.tasks,
        "horizon": args.horizon,
        "alpha": args.alpha,
        "gamma": args.gamma,
        "epsilon_start": args.epsilon_start,
        "epsilon_end": args.epsilon_end,
        "epsilon_decay": args.epsilon_decay,
        "training_seconds": time.perf_counter() - started,
        "environment_steps": sum(r["steps"] for r in records),
        "options": ACTION_NAMES,
    }
    output.write_text(
        json.dumps({**data, "table": learner.table, "coarse": learner.coarse}),
        encoding="utf-8",
    )
    output.with_suffix(".training.json").write_text(
        json.dumps({**data, "records": records}), encoding="utf-8"
    )
    print(
        f"Saved {output}; {len(learner.table)} states. Available in the website as "
        "Q-learning Intern."
    )
