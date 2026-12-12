import hashlib
import json
import random
from copy import deepcopy
from dataclasses import asdict, dataclass

from .office import MOVES, OFFICE, distance, walkable

VERSION = "office-tasks-v3"
MAX_TASKS = 15
KINDS = ("delivery", "clean", "repair", "coffee")
TITLES = {
    "delivery": "Paper trail",
    "clean": "Oops, a spill",
    "repair": "Printer therapy",
    "coffee": "Espresso delivery",
}
ITEMS = {
    "delivery": "envelope",
    "clean": "mop",
    "repair": "cartridge",
    "coffee": "coffee",
}


@dataclass
class Job:
    id: int
    kind: str
    source: list
    destination: list
    release: int
    deadline: int
    stage: str = "collect"
    progress: int = 0
    status: str = "pending"
    completed_at: int | None = None

    @property
    def work(self):
        return {"delivery": 1, "clean": 2, "repair": 3, "coffee": 1}[self.kind]

    def public(self):
        return {
            **asdict(self),
            "title": TITLES[self.kind],
            "item": ITEMS[self.kind],
            "work": self.work,
        }


def make_job(kind, job_id, release, rng, deadline=None, destination_index=None):
    if kind not in KINDS:
        raise ValueError("Unknown task kind")
    services = OFFICE["services"]
    source = services[
        {
            "delivery": "documents",
            "clean": "supplies",
            "repair": "supplies",
            "coffee": "coffee",
        }[kind]
    ]
    if kind in ("delivery", "coffee"):
        destination = OFFICE["desks"][
            rng.randrange(4) if destination_index is None else destination_index
        ]
    else:
        destination = (
            rng.choice(OFFICE["spill_sites"])
            if kind == "clean"
            else services["printer"]
        )
    return Job(
        job_id,
        kind,
        list(source),
        list(destination),
        release,
        deadline or release + 160,
    )


def schedule(seed, count=8, rate=0.08, horizon=600):
    rng = random.Random(seed)
    jobs, release = [], 0
    for index in range(count):
        if index:
            release += max(1, round(rng.expovariate(rate)))
        release = min(release, max(0, horizon - 40))
        kind = rng.choices(KINDS, weights=[OFFICE["task_weights"][k] for k in KINDS])[0]
        jobs.append(make_job(kind, index, release, rng, min(horizon, release + 160)))
    return jobs


def schedule_hash(jobs):
    raw = json.dumps([asdict(job) for job in jobs], sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


class OfficeGame:
    def __init__(
        self,
        jobs=None,
        horizon=600,
        manual=False,
        seed=0,
        battery_enabled=True,
        speed_bonus=True,
    ):
        self.jobs = deepcopy(jobs or [])
        self.horizon = horizon
        self.manual = manual
        self.intake_closed = not manual
        self.battery_enabled = battery_enabled
        self.speed_bonus = speed_bonus
        self.seed = seed
        self.position = list(OFFICE["start"])
        self.battery = 100
        self.inventory = None
        self.tick = 0
        self.score = 0.0
        self.terminated = self.truncated = False
        self.reason = None
        self.last_action = None
        self.last_reward = 0.0
        self.invalid_actions = 0
        self.events = []
        self.trajectory = []

    @property
    def done(self):
        return self.terminated or self.truncated

    def active(self):
        return [
            j
            for j in self.jobs
            if j.release <= self.tick and j.status not in ("completed", "failed")
        ]

    def add_job(self, kind, deadline=None, destination_index=None):
        if not self.manual or self.intake_closed or self.done:
            raise ValueError("Task intake is closed")
        if len(self.jobs) >= MAX_TASKS:
            raise ValueError("A run can contain at most 15 tasks")
        due = deadline or min(self.horizon, self.tick + 160)
        if not self.tick < due <= self.horizon:
            raise ValueError(
                "Deadline must be after the current tick and within the horizon"
            )
        job = make_job(
            kind,
            len(self.jobs),
            self.tick,
            random.Random(self.seed + len(self.jobs)),
            due,
            destination_index,
        )
        self.jobs.append(job)
        self.event(f"New task: {TITLES[kind]}", "new")
        return job

    def event(self, message, kind="info", reward=0, at_tick=None):
        self.events.append(
            {
                "tick": self.tick if at_tick is None else at_tick,
                "message": message,
                "kind": kind,
                "reward": round(reward, 4),
            }
        )
        self.events = self.events[-100:]

    def public(self):
        return {
            "version": VERSION,
            "tick": self.tick,
            "horizon": self.horizon,
            "position": self.position[:],
            "battery": self.battery,
            "inventory": self.inventory,
            "jobs": [j.public() for j in self.jobs if j.release <= self.tick],
            "score": round(self.score, 4),
            "last_reward": round(self.last_reward, 4),
            "last_action": self.last_action,
            "invalid_actions": self.invalid_actions,
            "completed": sum(j.status == "completed" for j in self.jobs),
            "failed": sum(j.status == "failed" for j in self.jobs),
            "released": sum(j.release <= self.tick for j in self.jobs),
            "intake_closed": self.intake_closed,
            "done": self.done,
            "terminated": self.terminated,
            "truncated": self.truncated,
            "reason": self.reason,
            "events": self.events[-8:],
        }

    def _operation(self):
        candidates = sorted(self.active(), key=lambda j: (j.deadline, j.id))
        for job in candidates:
            if (
                self.inventory is None
                and job.stage == "collect"
                and self.position == job.source
            ):
                return job, "collect"
            if (
                self.inventory == job.id
                and job.stage == "work"
                and self.position == job.destination
            ):
                return job, "work"
        return None, None

    def _finish_check(self):
        all_resolved = all(j.status in ("completed", "failed") for j in self.jobs)
        if self.intake_closed and all_resolved:
            self.terminated = True
            self.reason = (
                "success"
                if all(j.status == "completed" for j in self.jobs)
                else "tasks_resolved"
            )
        elif self.battery <= 0:
            self.terminated = True
            self.reason = "battery_empty"
        elif self.tick >= self.horizon:
            self.truncated = True
            self.reason = "time_limit"

    def close_intake(self):
        self.intake_closed = True
        self._finish_check()

    def step(self, action):
        if self.done:
            raise ValueError("Episode has ended")
        before = self.tick
        valid = type(action) is int and 0 <= action < 8
        job = operation = None
        destination = None
        if valid and action < 4:
            dx, dy = MOVES[action]
            destination = [self.position[0] + dx, self.position[1] + dy]
            valid = walkable(destination)
        elif valid and action == 4:
            job, operation = self._operation()
            valid = job is not None
        elif valid and action == 5:
            valid = (
                self.position == OFFICE["charger"]
                and self.battery < 100
                and self.battery_enabled
            )
        elif valid and action == 7:
            held = next((j for j in self.jobs if j.id == self.inventory), None)
            valid = held is not None and self.position == held.source
            job = held

        cost = 0 if valid and action == 5 else 2 if valid and action == 4 else 1
        reward = -0.05
        insufficient = self.battery_enabled and self.battery < cost
        if insufficient:
            self.battery = 0
        else:
            if self.battery_enabled:
                self.battery -= cost
            if not valid:
                reward -= 0.5
                self.invalid_actions += 1
                self.event(
                    "That action needs a little more paperwork.", "invalid", -0.5
                )
            elif action < 4:
                self.position = destination
            elif action == 5:
                self.battery = min(100, self.battery + 10)
            elif action == 7:
                self.inventory = None
                job.stage, job.progress, job.status = "collect", 0, "pending"
            elif action == 4:
                job.status = "in_progress"
                job.progress += 1
                required = job.work
                if operation == "collect":
                    required = 2 if job.kind == "coffee" else 1
                if job.progress >= required:
                    job.progress = 0
                    if operation == "collect":
                        self.inventory, job.stage = job.id, "work"
                    else:
                        self.inventory = None
                        job.status, job.stage, job.completed_at = (
                            "completed",
                            "done",
                            self.tick + 1,
                        )
                        earned = 15 if job.kind == "repair" else 10
                        if self.speed_bonus:
                            remaining = job.deadline - job.completed_at
                            earned += 2 * max(0, remaining / max(1, job.deadline))
                        reward += earned
                        self.event(
                            f"{TITLES[job.kind]} complete. Employee of the millisecond!",
                            "complete",
                            earned,
                            at_tick=self.tick + 1,
                        )

        self.tick += 1
        for pending in self.jobs:
            if (
                pending.status not in ("completed", "failed")
                and pending.release <= self.tick
                and self.tick >= pending.deadline
            ):
                pending.status = "failed"
                if self.inventory == pending.id:
                    self.inventory = None
                reward -= 5
                self.event(f"Deadline missed: {TITLES[pending.kind]}", "failed", -5)
        self._finish_check()
        if self.battery_enabled and self.battery <= 0 and self.reason != "success":
            self.terminated, self.truncated, self.reason = True, False, "battery_empty"
            reward -= 10
            self.event("Tango needs a power nap.", "failed", -10)
        self.score += reward
        self.last_reward, self.last_action = reward, action
        self.trajectory.append(
            {
                "tick": before,
                "action": action,
                "reward": round(reward, 6),
                "position": self.position[:],
                "battery": self.battery,
                "score": round(self.score, 6),
                "terminated": self.terminated,
                "truncated": self.truncated,
            }
        )
        return reward


def scripted_action(game, strategy="deadline"):
    from .office import route

    charger = OFFICE["charger"]
    active = game.active()
    if game.position == charger and game.battery < 95 and game.battery_enabled:
        return 5
    if game.battery_enabled and game.battery <= distance(game.position, charger) + 12:
        path = route(game.position, charger)
        return path[0] if path else 5
    held = next((j for j in active if j.id == game.inventory), None)
    if held:
        target = held.destination
    elif active:
        key = (
            (
                lambda j: (
                    distance(game.position, j.source)
                    + distance(j.source, j.destination),
                    j.deadline,
                    j.id,
                )
            )
            if strategy == "nearest"
            else (lambda j: (j.deadline, j.id))
        )
        target = min(active, key=key).source
    else:
        if game.battery_enabled and game.battery < 95:
            path = route(game.position, charger)
            return path[0] if path else 5
        return 6
    path = route(game.position, target)
    return path[0] if path else 4
