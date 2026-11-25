import argparse
import json
import random
import time
from pathlib import Path


def train_tabular(args):
    from .tabular import (
        TRACK,
        TabularAgent,
        environment_signature,
        epsilon_at,
        tabular_key,
        tutorial_game,
    )

    rng = random.Random(args.seed)
    agent, records = TabularAgent(), []
    started = time.perf_counter()

    for episode in range(args.episodes):
        game = tutorial_game(args.seed + episode)
        epsilon = epsilon_at(
            episode,
            args.episodes,
            args.epsilon_start,
            args.epsilon_end,
            args.epsilon_decay,
        )
        key = tabular_key(game)
        action = agent.action(key, rng, epsilon)
        while not game.done:
            reward = game.step(action)
            nxt = tabular_key(game)
            next_action = agent.action(nxt, rng, epsilon)
            agent.update(
                key,
                action,
                reward,
                nxt,
                game.terminated,
                args.alpha,
                args.gamma,
                next_action if args.algorithm == "sarsa" else None,
            )
            key, action = nxt, next_action
        records.append(
            {
                "episode": episode + 1,
                "epsilon": epsilon,
                "return": game.score,
                "steps": game.tick,
                "success": game.reason == "success",
                "invalid_actions": game.invalid_actions,
            }
        )
        if (episode + 1) % 500 == 0:
            recent = records[-100:]
            mean_return = sum(r["return"] for r in recent) / len(recent)
            print(
                f"Episode {episode + 1}: mean return {mean_return:.2f}; "
                f"success {sum(r['success'] for r in recent) / len(recent):.0%}"
            )
    output = Path(args.output or f"models/{args.algorithm}.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    metadata = {
        "format_version": 1,
        "algorithm": args.algorithm,
        "track": TRACK,
        "environment_signature": environment_signature(),
        "seed": args.seed,
        "episodes": args.episodes,
        "alpha": args.alpha,
        "gamma": args.gamma,
        "epsilon_start": args.epsilon_start,
        "epsilon_end": args.epsilon_end,
        "epsilon_decay_fraction": args.epsilon_decay,
        "training_seconds": time.perf_counter() - started,
        "environment_steps": sum(r["steps"] for r in records),
    }
    output.write_text(
        json.dumps({**metadata, "table": agent.table}, indent=2), encoding="utf-8"
    )
    log_path = output.with_suffix(".training.json")
    log_path.write_text(
        json.dumps({**metadata, "episodes": records}, indent=2), encoding="utf-8"
    )
    print(
        f"Saved {output}. This tutorial policy is evaluated on its own track, not "
        "the standard UI arena."
    )
    print(f"Episode logs: {log_path}")


def train_deep(args):
    from stable_baselines3 import A2C, DQN, PPO
    from stable_baselines3.common.env_checker import check_env
    from stable_baselines3.common.monitor import Monitor

    from .rl_env import OBSERVATION_VERSION, RobotInternEnv

    env = RobotInternEnv(task_count=args.tasks)
    check_env(env)
    algorithm = {"ppo": PPO, "dqn": DQN, "a2c": A2C}[args.algorithm]
    model = algorithm(
        "MlpPolicy",
        Monitor(env),
        seed=args.seed,
        verbose=1,
        device=args.device,
        tensorboard_log="runs/tensorboard",
    )
    model.learn(total_timesteps=args.steps)
    output = Path(args.output or f"models/{args.algorithm}.zip")
    output.parent.mkdir(parents=True, exist_ok=True)
    model.save(output)
    output.with_suffix(".metadata.json").write_text(
        json.dumps(
            {
                "observation_version": OBSERVATION_VERSION,
                "seed": args.seed,
                "algorithm": args.algorithm,
                "task_count": args.tasks,
                "requested_steps": args.steps,
                "actual_steps": model.num_timesteps,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(
        f"Saved {output}. Set {args.algorithm.upper()}_MODEL_PATH and restart the "
        "backend to enable it in the UI."
    )


def main():
    parser = argparse.ArgumentParser(
        description="Run from the repository: python -m robot_intern.train --help."
    )
    parser.add_argument(
        "--algorithm",
        choices=["qlearning", "sarsa", "dqn", "a2c", "ppo"],
        default="ppo",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--steps", type=int, default=100_000)
    parser.add_argument("--episodes", type=int, default=5000)
    parser.add_argument("--tasks", type=int, choices=range(1, 16), default=4)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--output")
    parser.add_argument(
        "--track",
        choices=["tutorial", "full"],
        default="tutorial",
        help="Tabular training environment",
    )
    parser.add_argument("--horizon", type=int, default=600)
    parser.add_argument(
        "--alpha", type=float, default=0.15, help="Tabular learning rate, (0,1]"
    )
    parser.add_argument(
        "--gamma", type=float, default=0.99, help="Tabular discount, [0,1)"
    )
    parser.add_argument("--epsilon-start", type=float, default=1.0)
    parser.add_argument("--epsilon-end", type=float, default=0.05)
    parser.add_argument(
        "--epsilon-decay",
        type=float,
        default=0.8,
        help="Fraction of tabular episodes used for linear decay",
    )
    args = parser.parse_args()
    if args.algorithm in ("qlearning", "sarsa"):
        if (
            args.episodes < 1
            or not 0 < args.alpha <= 1
            or not 0 <= args.gamma < 1
            or not 0 <= args.epsilon_end <= args.epsilon_start <= 1
            or not 0 < args.epsilon_decay <= 1
        ):
            parser.error(
                "Use positive episodes, 0 < alpha <= 1, 0 <= gamma < 1, 0 <= "
                "epsilon-end <= epsilon-start <= 1, and 0 < epsilon-decay <= 1"
            )
        if args.track == "full":
            if args.algorithm != "qlearning" or not 100 <= args.horizon <= 2000:
                parser.error("Full track supports qlearning with horizon 100..2000")
            from .full_q import train

            train(args)
        else:
            train_tabular(args)
    else:
        train_deep(args)


if __name__ == "__main__":
    main()
