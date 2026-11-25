from .engine import ITEMS
from .office import BLOCKED, MOVES, OFFICE, distance, walkable

VERSION = "office-text-v4"
BATTERY_RESERVE = 3


def work_energy_budgets(game, active_jobs, held_job, charger):
    if held_job is not None:
        travel_and_work = distance(game.position, held_job.destination) + 2 * (
            held_job.work - held_job.progress
        )
        return {
            str(held_job.id): travel_and_work
            + distance(held_job.destination, charger)
            + BATTERY_RESERVE
        }

    budgets = {}
    pickup_tiles = set()
    for job in sorted(active_jobs, key=lambda job: (job.deadline, job.id)):
        source = tuple(job.source)
        if source in pickup_tiles:
            continue
        pickup_tiles.add(source)
        pickup_steps = (2 if job.kind == "coffee" else 1) - job.progress
        travel = (
            distance(game.position, source)
            + distance(source, job.destination)
            + distance(job.destination, charger)
        )
        budgets[str(job.id)] = travel + 2 * (pickup_steps + job.work) + BATTERY_RESERVE
    return budgets


def observation(game):
    active_jobs = game.active()
    held_job = next((job for job in active_jobs if job.id == game.inventory), None)
    carrying = held_job is not None
    charger = OFFICE["charger"]
    steps_to_charger = distance(game.position, charger)
    budgets = (
        work_energy_budgets(game, active_jobs, held_job, charger)
        if game.battery_enabled
        else {}
    )
    safe_jobs = [
        int(job_id) for job_id, minimum in budgets.items() if game.battery >= minimum
    ]
    recharge_needed = game.battery_enabled and (
        game.battery <= steps_to_charger + BATTERY_RESERVE
        or (bool(budgets) and not safe_jobs)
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
            "minimum_battery_by_job": budgets,
            "jobs_with_enough_battery": safe_jobs,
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
