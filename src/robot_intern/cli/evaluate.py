import argparse
import json
import statistics
from pathlib import Path

from dotenv import load_dotenv

from ..agents.agents import Policy
from ..core.engine import OfficeGame, schedule
from ..core.office import ROOT


def main():
    parser = argparse.ArgumentParser(
        description="Evaluate frozen policies on held-out seeds without UI/database writes."
    )
    parser.add_argument(
        "--model",
        default="scripted-edf",
        choices=[
            "scripted-edf",
            "scripted-nearest",
            "random",
            "qlearning",
            "ppo",
            "dqn",
            "a2c",
        ],
    )
    parser.add_argument("--episodes", type=int, default=20)
    parser.add_argument("--tasks", type=int, default=8, choices=range(1, 16))
    parser.add_argument("--seed", type=int, default=1000)
    args = parser.parse_args()
    if args.episodes < 1:
        parser.error("episodes must be positive")
    load_dotenv(ROOT / ".env")
    records = []
    for seed in range(args.seed, args.seed + args.episodes):
        policy = Policy(args.model, seed)
        game = OfficeGame(schedule(seed, args.tasks), seed=seed)
        while not game.done:
            game.step(policy.act(game))
        records.append(
            {
                "seed": seed,
                "return": game.score,
                "reason": game.reason,
                "completed": sum(j.status == "completed" for j in game.jobs),
                "invalid": game.invalid_actions,
                "by_kind": {
                    kind: {
                        "total": sum(j.kind == kind for j in game.jobs),
                        "completed": sum(
                            j.kind == kind and j.status == "completed"
                            for j in game.jobs
                        ),
                    }
                    for kind in ("delivery", "coffee", "clean", "repair")
                },
                "usage": policy.metrics(),
            }
        )
    result = {
        "model": args.model,
        "tasks": args.tasks,
        "episodes": records,
        "mean_return": statistics.mean(r["return"] for r in records),
        "std_return": statistics.pstdev(r["return"] for r in records),
        "full_success_rate": sum(r["reason"] == "success" for r in records)
        / len(records),
    }
    output = Path(f"runs/evaluation-{args.model}-{args.seed}.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(
        f"Mean return: {result['mean_return']:.3f}; full success: "
        f"{result['full_success_rate']:.1%}; saved {output}"
    )


if __name__ == "__main__":
    main()
