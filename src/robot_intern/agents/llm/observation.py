from ...core.engine import ITEMS
from ...core.office import BLOCKED, MOVES, OFFICE, distance, walkable

VERSION = "office-text-v5"
BATTERY_RESERVE = 3
IDLE_TOP_UP_BELOW = 90


def _after_work_need(game, finish_tick, destination, charger):
    """Battery to keep after finishing: walk back to the charger, or simply
    last until the shift ends, whichever is cheaper. Waiting costs 1/tick."""
    return min(distance(destination, charger), max(0, game.horizon - finish_tick))


def work_plans(game, active_jobs, held_job, charger):
    """Time and energy needed to finish each job the robot can work on next.

    Only one job per pickup tile is listed: the engine hands over the
    earliest-deadline job at a shared source.
    """
    if held_job is not None:
        candidates = [held_job]
    else:
        candidates, pickup_tiles = [], set()
        for job in sorted(active_jobs, key=lambda job: (job.deadline, job.id)):
            if tuple(job.source) not in pickup_tiles:
                pickup_tiles.add(tuple(job.source))
                candidates.append(job)

    plans = {}
    for job in candidates:
        if job is held_job:
            travel = distance(game.position, job.destination)
            interactions = job.work - job.progress
        else:
            travel = distance(game.position, job.source) + distance(
                job.source, job.destination
            )
            pickups = (2 if job.kind == "coffee" else 1) - job.progress
            interactions = pickups + job.work
        ticks = travel + interactions
        finish = game.tick + ticks
        energy = (
            travel
            + 2 * interactions
            + _after_work_need(game, finish, job.destination, charger)
            + BATTERY_RESERVE
        )
        plans[str(job.id)] = {
            "kind": job.kind,
            "ticks_needed": ticks,
            "ticks_until_deadline": job.deadline - game.tick,
            "can_finish_before_deadline": finish <= job.deadline,
            "battery_needed": energy,
            "enough_battery": game.battery >= energy or not game.battery_enabled,
        }
    return plans


def work_energy_budgets(game, active_jobs, held_job, charger):
    return {
        job_id: plan["battery_needed"]
        for job_id, plan in work_plans(game, active_jobs, held_job, charger).items()
    }


def observation(game):
    active_jobs = game.active()
    held_job = next((job for job in active_jobs if job.id == game.inventory), None)
    carrying = held_job is not None
    charger = OFFICE["charger"]
    steps_to_charger = distance(game.position, charger)
    ticks_remaining = max(0, game.horizon - game.tick)
    plans = work_plans(game, active_jobs, held_job, charger)
    budgets = (
        {job_id: plan["battery_needed"] for job_id, plan in plans.items()}
        if game.battery_enabled
        else {}
    )
    safe_jobs = [
        int(job_id) for job_id, minimum in budgets.items() if game.battery >= minimum
    ]
    on_time = [job_id for job_id, plan in plans.items() if plan["can_finish_before_deadline"]]
    recharge_needed = game.battery_enabled and (
        game.battery <= min(steps_to_charger, ticks_remaining) + BATTERY_RESERVE
        or (bool(on_time) and not any(int(j) in safe_jobs for j in on_time))
    )
    idle_top_up = (
        game.battery_enabled
        and not active_jobs
        and game.battery <= IDLE_TOP_UP_BELOW
        and ticks_remaining > steps_to_charger
    )
    charge_target = min(100, 2 * ticks_remaining + BATTERY_RESERVE)
    at_charger = game.position == charger
    should_charge_here = (
        game.battery_enabled
        and at_charger
        and game.battery < min(100, charge_target)
        and (recharge_needed or idle_top_up or game.last_action == 5)
    )
    recent = [
        {k: step[k] for k in ("tick", "action", "position", "reward", "battery")}
        for step in game.trajectory[-12:]
    ]
    movements = {}
    for action, (dx, dy) in enumerate(MOVES):
        position = [game.position[0] + dx, game.position[1] + dy]
        can_walk = walkable(position)
        move = {"destination": position, "walkable": can_walk}
        if can_walk and game.battery_enabled:
            move["steps_to_charger"] = distance(position, charger)
        if carrying and can_walk:
            move["steps_to_held_item_destination"] = distance(
                position, held_job.destination
            )
        if not carrying and can_walk and plans:
            move["steps_to_job_source"] = {
                str(job.id): distance(position, job.source)
                for job in active_jobs
                if str(job.id) in plans
            }
        movements[str(action)] = move
    markers = {}

    def mark(position, symbol):
        markers.setdefault(tuple(position), []).append(symbol)

    mark(charger, "C")
    for job in active_jobs:
        mark(job.source, "S")
        mark(job.destination, "D")
    mark(game.position, "R")
    grid = []
    for y in range(OFFICE["size"]):
        row = []
        for x in range(OFFICE["size"]):
            flags = markers.get((x, y), [])
            if "R" in flags:
                symbol = "R"
            elif (x, y) in BLOCKED:
                symbol = "#"
            elif len(set(flags)) > 1:
                symbol = "+"
            else:
                symbol = flags[0] if flags else "."
            row.append(symbol)
        grid.append("".join(row))
    tail = recent[-6:]
    looping = (
        len(tail) == 6
        and all(s["action"] in range(4) for s in tail)
        and len({tuple(s["position"]) for s in tail}) <= 2
    )
    job, operation = game._operation()
    previous = (
        game.trajectory[-2]["position"]
        if len(game.trajectory) >= 2
        else OFFICE["start"]
    )
    if carrying:
        at_destination = game.position == held_job.destination
        held_item = {
            "job_id": held_job.id,
            "item": ITEMS[held_job.kind],
            "use_at": held_job.destination,
            "at_use_location": at_destination,
            "work_interactions_remaining": held_job.work - held_job.progress,
        }
    else:
        held_item = None

    if job is not None:
        interaction_hint = f"Interact here to {operation} on job {job.id}."
    elif carrying:
        interaction_hint = (
            f"You already picked up job {held_job.id}. Action 4 is invalid here. "
            f"Move to {held_job.destination} to use the item."
        )
    else:
        interaction_hint = (
            "Action 4 is invalid here. Move to the source of a released job to "
            "collect it."
        )

    return {
        "observation_version": VERSION,
        "office": OFFICE,
        "state": game.public(),
        "battery_plan": {
            "enabled": game.battery_enabled,
            "charger": charger,
            "steps_to_charger": steps_to_charger,
            "can_reach_charger": game.battery_enabled
            and game.battery > steps_to_charger,
            "can_charge_here": game.battery_enabled
            and game.position == charger
            and 0 < game.battery < 100,
            "recharge_before_work": recharge_needed,
            "should_charge_here": should_charge_here,
            "charge_target": charge_target,
            "idle_top_up": idle_top_up,
            "minimum_battery_by_job": budgets,
            "jobs_with_enough_battery": safe_jobs,
            "budget_note": (
                "Budgets include the walk back to the charger, or only the "
                "remaining shift if it ends sooner."
            ),
        },
        "time_plan": {
            "ticks_remaining_in_shift": ticks_remaining,
            "jobs": plans,
            "jobs_finishable_before_deadline": [int(j) for j in on_time],
        },
        "task_progress": {
            "carrying_item": carrying,
            "held_item": held_item,
            "interact_available_here": job is not None,
            "interaction_hint": interaction_hint,
        },
        "navigation": {
            "coordinates": (
                "[x,y]: x increases east/right; y increases south/down. North "
                "DECREASES y."
            ),
            "grid_rows_y_0_through_9": grid,
            "legend": (
                "Each row is y, each character is x. # blocked; . floor; R robot; C "
                "charger; S active source; D active destination; + overlapping "
                "service markers. Consult job coordinates for exact identity."
            ),
            "blocked_cells": [list(cell) for cell in sorted(BLOCKED)],
            "movement_actions": movements,
        },
        "feedback": {
            "recent_transitions": recent,
            "last_move_changed_position": (game.position != list(previous))
            if game.last_action in (0, 1, 2, 3)
            else None,
            "interaction_here": {"job_id": job.id, "operation": operation}
            if job
            else None,
            "movement_loop_detected": looping,
            "loop_message": (
                "Repeated movement between the same cells is not task progress. "
                "Reconsider your route to a job source/destination; do not "
                "immediately undo another move without a task reason."
            )
            if looping
            else None,
        },
    }
