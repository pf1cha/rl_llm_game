from typing import ClassVar

import gymnasium as gym
import numpy as np

from ..core.engine import KINDS, OfficeGame, schedule
from ..core.office import BLOCKED, OFFICE
from .tabular import tabular_key, tutorial_game

__all__ = [
    "OBSERVATION_VERSION",
    "OFFICE",
    "RobotInternEnv",
    "encode_observation",
    "tabular_key",
    "tutorial_game",
]

OBSERVATION_VERSION = "office-vector-v3-301"


def encode_observation(game):
    values = [float((x, y) in BLOCKED) for y in range(10) for x in range(10)]
    values += [
        game.position[0] / 9,
        game.position[1] / 9,
        game.battery / 100,
        game.tick / game.horizon,
        (game.inventory + 1) / 16 if game.inventory is not None else 0,
        float(game.intake_closed),
    ]
    visible = {j.id: j for j in game.jobs if j.release <= game.tick}
    for index in range(15):
        job = visible.get(index)
        if job is None:
            values += [0.0] * 13
        else:
            values += [float(job.kind == kind) for kind in KINDS]
            values += [
                job.source[0] / 9,
                job.source[1] / 9,
                job.destination[0] / 9,
                job.destination[1] / 9,
                job.deadline / game.horizon,
                {"collect": 0, "work": 0.5, "done": 1}[job.stage],
                job.progress / 3,
                {"pending": 0, "in_progress": 1 / 3, "completed": 2 / 3, "failed": 1}[
                    job.status
                ],
                1.0,
            ]
    return np.asarray(values, dtype=np.float32)


class RobotInternEnv(gym.Env):
    metadata: ClassVar[dict] = {"render_modes": ["ansi"]}

    def __init__(self, task_count=4, horizon=600, arrival_rate=0.08, render_mode=None):
        self.task_count, self.horizon, self.arrival_rate = (
            task_count,
            horizon,
            arrival_rate,
        )
        self.render_mode = render_mode
        self.action_space = gym.spaces.Discrete(8)
        self.observation_space = gym.spaces.Box(0, 1, shape=(301,), dtype=np.float32)
        self.game = None

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        episode_seed = int(self.np_random.integers(0, 2**31 - 1))
        jobs = schedule(episode_seed, self.task_count, self.arrival_rate, self.horizon)
        self.game = OfficeGame(jobs, self.horizon, seed=episode_seed)
        return encode_observation(self.game), {"episode_seed": episode_seed}

    def step(self, action):
        reward = self.game.step(int(action))
        return (
            encode_observation(self.game),
            reward,
            self.game.terminated,
            self.game.truncated,
            {"score": self.game.score, "reason": self.game.reason},
        )

    def render(self):
        if self.game is None:
            return "Reset the environment first."
        cells = [
            ["#" if (x, y) in BLOCKED else "." for x in range(10)] for y in range(10)
        ]
        x, y = self.game.position
        cells[y][x] = "T"
        return "\n".join(" ".join(row) for row in cells)
