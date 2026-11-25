# Robot Intern: tasks and implementation roadmap

This checklist preserves the original learning roadmap. A working v0.2 game and UI now exist; see [implementation status](implementation_status.md) and [current training commands](theory/training_guide.md). Coffee tasks are implemented, and the cap is now 15. Some research features below remain future work.

## Office task catalog

All positions, dependencies, work counters, and deadlines are public in the fully observed track. Work counts below are starting defaults. Each operation uses `interact` on its service tile.

| Task | Stages | Work and dependencies | Capability tested |
| --- | --- | --- | --- |
| Document delivery | Collect envelope at shelf; deliver at specified desk | One interaction at each endpoint; requires empty slot for collection | Routing and task identity |
| Clean spill | Collect mop at cabinet; clean spill | One pickup, two cleaning interactions; mop consumed/returned automatically on completion | Tool prerequisites and persistent progress |
| Repair printer | Collect cartridge; repair printer | One pickup, three repair interactions; cartridge consumed on completion | Delayed reward and prioritization |
| Coffee delivery, milestone 4 | Brew/pick up at machine; deliver to desk | Two brewing interactions, then one delivery; empty inventory during brewing | Longer dependencies |

Coffee is an extension, not required for the first playable build. All three initial jobs use one inventory slot, encouraging agents to finish or return an item before switching. Returning a mop resets cleaning progress for its unfinished job, as it depends on continued tool possession. Document collection is restored when its envelope is returned. An expired job clears any corresponding carried item.

Possible later tasks: take out trash, collect a signature before delivery, refill the coffee machine, or escort a lost visitor. Add one mechanic at a time and version its rules. Keep natural-language flavor separate from authoritative structured task data.

Example humor: a printer announces "I am on a paper-based diet" when waiting for a cartridge; the employee who ordered coffee is labeled "Director of Urgent Beverages." These messages do not change observations or rewards unless explicitly part of a separate language benchmark.

## Milestone 0: establish the project

- [ ] Create the Python package, dependency groups, formatter/linter configuration, and local run directory.
- [ ] Keep provider SDKs, graphics, and S3 clients optional.
- [ ] Ignore real `.env` files, credentials, caches, checkpoints, and generated runs; commit `.env.example` with empty placeholders only.
- [ ] Introduce explicit environment, reward, and observation schema versions.

Acceptance: install the package in a fresh environment without model credentials, graphics, or cloud access.

## Milestone 1: build the simulator

- [ ] Implement fixed tutorial and standard maps, state, eight actions, inventory, battery, and tick order.
- [ ] Implement delivery, cleaning, repair, and exact-once completion/failure events.
- [ ] Implement Gymnasium reset/step and numeric observations.
- [ ] Add deterministic ASCII rendering and keyboard/manual action input.
- [ ] Reject unreachable or resource-infeasible generated scenarios; begin with validated hand-authored maps.

Acceptance: a known action sequence completes each fixture with the expected position, inventory, return, and terminal reason. The environment passes Gymnasium's environment checker. Tests cover wall collision, insufficient battery, final-action success, deadline ties, returning items, repeated rewards, and truncation versus termination.

## Milestone 2: make a trustworthy benchmark

- [ ] Add random and shortest-path/task-priority agents using only public state.
- [ ] Save episode JSONL: observation or state reference, action, reward components, job events, termination flags, and seed.
- [ ] Add frozen train/validation/test scenario manifests, including genuinely held-out maps.
- [ ] Implement aggregated metrics and a run manifest.
- [ ] Replay recorded actions against the simulator and verify state hashes.

Acceptance: scripted agents solve all intended-solvable fixtures, repeated seed/action runs match, and every reward can be traced to one event. Use the scripted agent as a baseline, not a claim of optimality; exhaustively solve tiny fixtures when an optimal reference is needed.

## Milestone 3: learn tabular RL

- [ ] Implement epsilon-greedy Q-learning and SARSA on the tutorial track.
- [ ] Log visitation counts, episode return, success, and exploration schedule.
- [ ] Verify TD updates on manually calculated transitions, including terminal targets.
- [ ] Inspect policies as action arrows and compare learned paths.

Acceptance: both methods improve over random across repeated training seeds; explain observed differences using the TD targets rather than assuming one must win.

## Milestone 4: deep RL and richer jobs

- [ ] Add standard observations and coffee jobs behind a scenario version.
- [ ] Implement educational DQN, then compare against an SB3 reference on the same environment.
- [ ] Implement A2C and PPO incrementally; compare against library baselines.
- [ ] Log real interaction counts, rollout lengths, optimization updates, and training throughput.
- [ ] Use a small prespecified validation tuning budget per algorithm.

Acceptance: neural agents learn on easy standard scenarios, checkpoints reload correctly, and learning curves include independent training runs. Match budgets by actual transitions, accounting for vectorized environments and rollout overshoot.

## Milestone 5: language-model agents

- [ ] Serialize the public observation to stable JSON and publish the action protocol.
- [ ] Add a local OpenAI-compatible server adapter and one hosted provider adapter.
- [ ] Validate JSON and action type/range locally; never execute model output as code.
- [ ] Implement call/time/token budgets, bounded retry policy, and usage logging.
- [ ] Evaluate stateless LLM agents first, then introduce bounded-memory agents as a separate condition.

Acceptance: the same local simulator runs all policies, invalid output has a fixed outcome, credentials never enter replays, and comparison includes cost and decision latency. Start with a tiny paid smoke test, then increase the explicit evaluation budget.

## Milestone 6: visualize and explain results

- [ ] Build an optional viewer and replay controls.
- [ ] Plot success versus training interactions and report per-job metrics.
- [ ] Compare generalization on held-out maps and reward-shaping ablations.
- [ ] Document failure examples and the limits of each comparison.
- [ ] Add optional IronShard archival after local run storage is reliable.

Acceptance: a report can identify the exact run, checkpoint, scenario suite, and reward version behind every result.

## Later research milestones

Implement continuous motion and SAC as a separate environment; TD3 can follow. Explore A3C after synchronous A2C, then recurrent policies for partial observability, dynamic job arrivals, or multiple robots. Each extension needs a new benchmark definition rather than silently changing existing results.

## Suggested experiment matrix

| Experiment | Agents | Main comparison |
| --- | --- | --- |
| Tutorial learning | Random, scripted, Q-learning, SARSA | Exploration and on/off-policy targets |
| Standard learning | DQN, A2C, PPO | Success per environment interaction |
| Frozen-policy standard test | Scripted, deep RL checkpoints, LLMs | Capability, latency, and inference cost |
| New layouts | Same frozen agents | Generalization |
| Continuous extension | SAC, later TD3 and PPO | Continuous-control learning |

## Known risks and decisions

- Tabular state grows combinatorially: keep its tutorial track small rather than discarding task state from the observation.
- Reward can be exploited: maintain exact-once event tests and independent success metrics.
- Text can accidentally reveal a solution: expose facts rather than generated route hints.
- LLM evaluation can be expensive: enforce budgets in the runner, not only in a provider dashboard.
- Random maps may be impossible: validate topology and resource constraints, and keep rejected-scenario counts.
- Windows multiprocessing requires guarded entry points (`if __name__ == "__main__":`) and picklable environment factories. Start with one environment before adding workers.
