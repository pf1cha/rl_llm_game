import argparse
import json
import statistics
import time
from pathlib import Path

from ..core.office import route
from ..rl.tabular import TRACK, load_checkpoint, tabular_key, tutorial_game


def evaluate(agent, episodes=1, seed=1000):
    records = []
    for episode in range(episodes):
        game = tutorial_game(seed + episode)
        unknown = 0
        decision_ms = 0.0
        while not game.done:
            state = tabular_key(game)
            unknown += state not in agent.table
            started = time.perf_counter()
            action = agent.action(state)
            decision_ms += (time.perf_counter() - started) * 1000
            game.step(action)
        records.append(
            {
                "seed": seed + episode,
                "return": game.score,
                "steps": game.tick,
                "success": game.reason == "success",
                "reason": game.reason,
                "invalid_actions": game.invalid_actions,
                "unseen_state_decisions": unknown,
                "decision_ms": decision_ms,
                "actions": [t["action"] for t in game.trajectory],
            }
        )
    game = tutorial_game()
    optimal_steps = (
        len(route(game.position, game.jobs[0].source))
        + len(route(game.jobs[0].source, game.jobs[0].destination))
        + 2
    )
    return {
        "track": TRACK,
        "evaluation_policy": "greedy; lowest-index ties; no learning",
        "fixed_scenario": True,
        "shortest_possible_steps": optimal_steps,
        "best_possible_undiscounted_return": 10 - 0.05 * optimal_steps,
        "episodes": records,
        "mean_return": statistics.mean(r["return"] for r in records),
        "mean_steps": statistics.mean(r["steps"] for r in records),
        "success_rate": sum(r["success"] for r in records) / len(records),
    }


def main():
    parser = argparse.ArgumentParser(
        description="Evaluate a frozen Q-table on the fixed tutorial, without API or DB access."
    )
    parser.add_argument("--checkpoint", default="models/qlearning.json")
    parser.add_argument("--episodes", type=int, default=1)
    parser.add_argument("--seed", type=int, default=1000)
    parser.add_argument("--output", default="runs/evaluation-qlearning.json")
    args = parser.parse_args()
    if args.episodes < 1:
        parser.error("episodes must be positive")
    try:
        agent, checkpoint = load_checkpoint(args.checkpoint)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    result = {
        "algorithm": checkpoint["algorithm"],
        "training_seed": checkpoint["seed"],
        "environment_signature": checkpoint["environment_signature"],
        **evaluate(agent, args.episodes, args.seed),
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(
        f"Success: {result['success_rate']:.0%}; mean steps: "
        f"{result['mean_steps']:.1f}; mean return: {result['mean_return']:.3f}"
    )
    print(
        f"Shortest possible route: {result['shortest_possible_steps']} steps. Saved {output}"
    )


if __name__ == "__main__":
    main()
