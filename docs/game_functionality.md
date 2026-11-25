# Robot Intern: game functionality

Implemented rules for `office-tasks-v3`, updated 2026-11-16. These supersede the initial four-task draft. Version 3 adds rectangular furniture footprints: the printer occupies `[9,5]`/`[9,6]`, and the shelf `[0,1]`/`[1,1]`. Both cells block movement. Scores from earlier layout versions remain archived in separate cohorts. See [startup](additional/running_and_database.md) and [implementation status](implementation_status.md).

## World and episode

The standard office is a fixed 10 by 10 grid with blue furniture, desks, plants, chairs, seated coworkers, document shelf, coffee machine, supply cabinet, printer, charger and spills. Tango occupies one traversable tile and has one inventory slot. Furniture cells are blocked. Interaction happens on a marked service tile beside a fixture or desk; the charger is itself traversable. Coordinates come from `configs/office.json`.

An episode contains at most 15 jobs total. Generated mode samples a fixed seeded schedule using weighted types and exponential interarrival gaps; jobs become visible only when released. Manual mode turns the generator off and accepts jobs through Add task, with a lifetime cap of 15. An empty manual queue freezes logical ticks until more work is added or intake is sealed. Battle mode deep-copies the same schedule into two independent offices.

The default horizon is 600 ticks (configurable from 100 to 2000). Generated deadlines are release+160, capped at the horizon. Manual deadlines can be chosen within the remaining horizon. All service positions are checked for reachability, but the generator does not guarantee every sampled multi-task workload is jointly feasible before all deadlines.

The simulator uses logical ticks. Waiting for an API response never advances game time. Decision latency is measured separately.

## Discrete actions

Use `Discrete(8)` with this permanent mapping:

| ID | Action | Effect |
| --- | --- | --- |
| 0 | north | Move one tile up |
| 1 | east | Move one tile right |
| 2 | south | Move one tile down |
| 3 | west | Move one tile left |
| 4 | interact | Perform the next applicable task operation at the current tile |
| 5 | charge | Restore battery when standing on the charger |
| 6 | wait | Consume one tick without doing work |
| 7 | return_item | Return the carried item at its original supply fixture |

Every attempted action consumes one tick, including invalid actions. An invalid action does not change position, inventory, or work progress and receives the invalid-action penalty. A wall collision is one invalid action, without a second collision penalty.

For `interact`, choose an unfinished job at the current tile for which the next prerequisite is satisfied. If several qualify, choose earliest deadline, then lowest stable job ID. This priority is public and identical for all agents. Progress is per job and survives leaving a tile. Returning an item clears progress that explicitly depends on continuing to carry that item; completed predecessor stages remain complete. The simulator must never silently select an unrelated operation.

## Battery

Start with 100 units. A valid move uses 1 unit; a valid interaction uses 2; wait, return_item, and invalid attempts use 1. Charge restores 10 units per tick, capped at 100, and costs no battery. Charging is valid only on the charger below full capacity. An action requiring more battery than remains cannot execute: consume the remaining battery, make no work or movement change, and terminate with battery failure. If an executed action leaves exactly zero units, evaluate task completion first: completing the final job is success; otherwise it is battery failure. These tie rules must be tested.

The tutorial track disables battery; the standard track includes it. Standard observation exposes exact battery and capacity.

## Jobs and dependencies

See the [task catalog](tasks_and_roadmap.md#office-task-catalog). Each job has a stable ID, type, source and destination/service positions, required item, stage, remaining work, deadline, status, and base reward. Job states are `pending`, `in_progress`, `completed`, or `failed`.

Use typed items tied to a job, so a repair cartridge cannot complete a coffee order. A supply fixture dispenses the next required item only with an empty inventory. The item disappears on successful consumption/delivery. `return_item` returns it without reward and restores the corresponding acquisition stage, allowing recovery from a poor pickup choice. No dropping arbitrary objects or losing essential supplies in the first version.

## Tick order and endings

For a transition from time t to t+1:

1. Validate and execute the action using state at t; update work and battery.
2. Set time to t+1. A job completed on this tick is on time if t+1 is at most its deadline.
3. Emit each newly completed job's reward exactly once.
4. Mark still unfinished jobs failed when t+1 reaches their deadline; remove their items from inventory and make their fixtures inactive. Emit one failure penalty per newly failed job.
5. If all jobs completed, terminate with success. Otherwise terminate for battery depletion or when all jobs are completed/failed. An episode with any failed job is not full success.
6. If no terminal condition fired and the horizon is reached, truncate. Jobs still unfinished count as incomplete in metrics; they do not also receive a deadline penalty merely because of truncation.

An episode can therefore finish early with partial completion. Complete trajectories must record the final reason.

## Reward specification

Use this transparent starting scale, then evaluate its effects before freezing it:

| Event | Reward |
| --- | --- |
| Complete a delivery, cleaning, or coffee job | +10 |
| Complete printer repair | +15 |
| Speed bonus on completion | +2 * max(0, (deadline - completion_tick) / deadline) |
| Every tick, including successful final action | -0.05 |
| Invalid action | -0.5 in addition to tick cost |
| Newly missed deadline | -5 per job, once |
| Battery failure | -10, once |

Do not reward pickups, charging, or repeated interactions with a completed job. No separate all-jobs bonus initially. Charge/wait loops earn negative return. Deadlines and task rewards should make completing feasible work preferable to waiting for failure; verify this on small exact-planning fixtures. Report task success separately because shaped reward alone can hide undesirable behavior.

Sparse reward is the baseline above. Later experiments may add potential-based shaping `gamma * Phi(next_state) - Phi(state)` with correct terminal handling and the learner's discount. Treat that as a separate reward version and retain unshaped evaluation metrics.

## Observations

The fully observed standard track exposes the map, robot position, battery, inventory, absolute tick and remaining horizon, all job fields, fixture types, and completed/failed status. This includes all history-dependent progress needed for a Markov observation. Future random outcomes and PRNG state are excluded.

Numeric view: a float32 vector of length 301, comprising 100 blocked-cell flags, 6 robot/episode fields, and 15 padded job records with 13 features each. Each row includes one-hot type, source/destination, deadline, stage, progress, status and presence. See `encode_observation()` in `src/robot_intern/rl_env.py`. Future jobs are excluded. The full future schedule is latent to agents; the vector does not expose the generator's internal state.

Text view: stable JSON containing those same facts and a public rules description. Example fragment, not a complete observation:

```json
{
  "tick": 12,
  "robot": {"position": [2, 4], "battery": 84, "inventory": null},
  "jobs": [{"id": 0, "type": "delivery", "stage": "collect", "source": [3, 4], "destination": [8, 2], "deadline": 50}]
}
```

Coordinates are `[x, y]`, origin at top left. North decreases y. In the first benchmark do not mask invalid actions for any policy; every agent learns or reasons from the same rules. A later masked track must expose equivalent legality information and use compatible algorithms for every compared agent.

## Difficulty tracks

| Track | Configuration | Purpose |
| --- | --- | --- |
| Tutorial | Fixed 10 by 10 office, one delivery, no deadlines/battery, 120-step external limit | Small tabular state; learn TD control |
| Standard | 10 by 10, up to 15 jobs, battery, deadlines | DQN/A2C/PPO and LLM comparison |
| Generalization, later | Separate layouts or new task combinations | Transfer and planning |
| Partial observation, later | Local vision and observed-job memory | Recurrent policies and memory studies |
| Continuous, later | Separate motion environment with normalized velocity controls | SAC/TD3 experiments |

Tutorial state is robot position plus delivery stage (not collected, carried, complete); map and endpoints are fixed. Its time limit is external truncation, not a hidden task deadline. Tutorial delivery pays +10 with no speed bonus; tick and invalid-action costs remain the same, and battery/deadline penalties are disabled. Omit or set disabled counters to fixed constants in its observation. Do not compare its scores directly with the standard track.

## Player and debugging features

The website supports model selection, pause/resume, single-step, playback speed controls, task creation, keyboard-controlled human battles and optional replay saving. The replay page opens stored or downloaded single runs and duels on a shared timeline. The RL environment also supports ASCII rendering. [Human battles](material/human_battles.md) · [Replays](material/replay_viewer.md)
