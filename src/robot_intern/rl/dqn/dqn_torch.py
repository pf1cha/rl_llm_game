from __future__ import annotations

import json
import os
import random
import time
from pathlib import Path

import numpy as np
import torch
from torch import nn

from ..rl_env import OBSERVATION_VERSION, RobotInternEnv, encode_observation

MODEL_ID = "dqn_custom"
N_OBS, N_ACT = 301, 8

def checkpoint_path() -> Path:
    return Path(os.environ.get("DQN_CUSTOM_MODEL_PATH", "models/dqn-custom.pt"))


class QNet(nn.Module):
    def __init__(self, n_obs=N_OBS, n_act=N_ACT, hidden=256):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(n_obs, hidden), nn.ReLU(),
            nn.Linear(hidden, hidden), nn.ReLU(),
            nn.Linear(hidden, n_act),
        )

    def forward(self, x):
        return self.net(x)


class ReplayBuffer:
    """Fixed-size ring buffer. Stores `terminated`, never `terminated or truncated`."""

    def __init__(self, capacity, n_obs=N_OBS):
        self.cap, self.n, self.i = capacity, 0, 0
        self.obs = np.zeros((capacity, n_obs), np.float32)
        self.nxt = np.zeros((capacity, n_obs), np.float32)
        self.act = np.zeros(capacity, np.int64)
        self.rew = np.zeros(capacity, np.float32)
        self.term = np.zeros(capacity, np.float32)

    def add(self, o, a, r, n, terminated):
        i = self.i
        self.obs[i], self.act[i], self.rew[i], self.nxt[i], self.term[i] = o, a, r, n, terminated
        self.i = (i + 1) % self.cap
        self.n = min(self.n + 1, self.cap)

    def sample(self, batch, rng: np.random.Generator):
        idx = rng.integers(0, self.n, size=batch)
        t = torch.as_tensor
        return (t(self.obs[idx]), t(self.act[idx]), t(self.rew[idx]),
                t(self.nxt[idx]), t(self.term[idx]))


def td_target(q, target, reward, next_obs, terminated, gamma, double=True):
    """y = r + gamma * (1 - terminated) * Q_target(s', a*).
    a* = argmax Q_online (Double DQN) or argmax Q_target (vanilla DQN)."""
    with torch.no_grad():
        if double:
            best = q(next_obs).argmax(1, keepdim=True)
            future = target(next_obs).gather(1, best).squeeze(1)
        else:
            future = target(next_obs).max(1).values
        return reward + gamma * (1.0 - terminated) * future


def train(args):
    torch.manual_seed(args.seed)
    rng, nprng = random.Random(args.seed), np.random.default_rng(args.seed)
    env = RobotInternEnv(task_count=args.tasks)
    q, target = QNet(), QNet()
    target.load_state_dict(q.state_dict())
    opt = torch.optim.Adam(q.parameters(), lr=args.lr)
    buf = ReplayBuffer(args.buffer_size)

    obs, _ = env.reset(seed=args.seed)
    ep_return, returns, started = 0.0, [], time.time()
    for step in range(1, args.steps + 1):
        eps = max(args.eps_final, 1.0 - step / (args.eps_fraction * args.steps))
        if rng.random() < eps:
            action = rng.randrange(N_ACT)
        else:
            with torch.no_grad():
                action = int(q(torch.as_tensor(obs, dtype=torch.float32)).argmax())

        nxt, reward, terminated, truncated, _ = env.step(action)
        buf.add(obs, action, reward, nxt, float(terminated))   # truncation still bootstraps
        ep_return += reward
        obs = nxt
        if terminated or truncated:
            returns.append(ep_return)
            ep_return = 0.0
            obs, _ = env.reset()

        if buf.n >= args.learning_starts and step % args.train_every == 0:
            o, a, r, n, t = buf.sample(args.batch_size, nprng)
            y = td_target(q, target, r, n, t, args.gamma, double=not args.vanilla)
            pred = q(o).gather(1, a.unsqueeze(1)).squeeze(1)
            loss = nn.functional.smooth_l1_loss(pred, y)
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(q.parameters(), 10.0)
            opt.step()

        if step % args.target_update == 0:
            target.load_state_dict(q.state_dict())
        if step % 10_000 == 0 and returns:
            print(f"step {step} eps {eps:.2f} mean return (last 20) {np.mean(returns[-20:]):.2f}")

    out = Path(args.output or checkpoint_path())
    out.parent.mkdir(parents=True, exist_ok=True)
    torch.save({
        "state_dict": q.state_dict(),
        "observation_version": OBSERVATION_VERSION,
        "algorithm": "dqn-custom",
        "double": not args.vanilla,
        "seed": args.seed, "steps": args.steps, "tasks": args.tasks,
        "gamma": args.gamma, "lr": args.lr,
    }, out)
    out.with_suffix(".training.json").write_text(json.dumps({
        "episodes": len(returns), "returns": returns,
        "seconds": round(time.time() - started, 1),
    }))


class Agent:
    def __init__(self, path):
        data = torch.load(path, map_location="cpu", weights_only=True)
        if data.get("observation_version") != OBSERVATION_VERSION:
            raise ValueError("Checkpoint was trained on a different observation/office version")
        self.q = QNet()
        self.q.load_state_dict(data["state_dict"])
        self.q.eval()

    def act(self, game) -> int:
        obs = torch.as_tensor(encode_observation(game), dtype=torch.float32)
        with torch.no_grad():
            return int(self.q(obs).argmax())

    def metrics(self):
        return {}