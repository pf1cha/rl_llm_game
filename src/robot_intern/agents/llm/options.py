from ...rl.full_q import ACTION_NAMES, Option, legal_options
from .observation import (
    BATTERY_RESERVE,
    IDLE_TOP_UP_BELOW,
    observation,
    work_plans,
)
from ...core.office import OFFICE, distance

VERSION = "office-options-v2"

RULES = """You schedule work for an office robot. Your score comes from COMPLETED
JOBS: 10 points each (repair 15) plus a speed bonus up to 2. An expired job costs
5, an empty battery costs 10 and ends the shift, each tick costs .05. Recharging
never earns points; it only buys battery for jobs you could not otherwise finish.

Return exactly one JSON object {"option":"NAME"}, replacing NAME with one key
from available_options. Each choice runs until the job is resolved or picked-up
inventory changes, charging reaches 100%, or one tick passes for wait. The shared
controller walks around furniture and performs the required interactions.
You receive the updated game state at the next choice.

recharge is only offered when it can help: when battery is too low for a job
that can still be finished before its deadline, or when there is no work and
the battery is low. It is hidden while every finishable job is affordable.

Choose in this order:
1. If you carry an item (task_progress.carrying_item), choose that job's option
   when its enough_battery is true; otherwise choose recharge (you keep the item).
2. Among work options with can_finish_before_deadline true and enough_battery
   true, choose the one with the smallest ticks_until_deadline. If two are close,
   prefer the one with fewer ticks_needed or the higher reward (repair).
3. If finishable jobs exist but none has enough_battery, choose recharge.
4. If no listed job can finish before its deadline, still choose the work option
   with the most ticks_until_deadline left, unless recharge is required to
   survive. Otherwise choose recharge if offered, else wait.

Budgets (battery_needed) already include the walk back to the charger, or only
the rest of the shift if it ends sooner, plus a small reserve. Near the end of
the shift you do NOT need to save battery for later: keep working until
time_plan.ticks_remaining_in_shift reaches 0. A work option refers to the job_id
shown; at a shared source the engine may hand over a different earlier-deadline
job. A null budget means another job at the same source has pickup priority.
"""


def _recharge_useful(game, available):
    if not game.battery_enabled or game.battery >= 100:
        return False
    charger = OFFICE["charger"]
    ticks_remaining = max(0, game.horizon - game.tick)
    steps_home = distance(game.position, charger)
    if game.battery <= min(steps_home, ticks_remaining) + BATTERY_RESERVE:
        return True
    work = [option for option in available.values() if option.job_id is not None]
    if not work:
        return game.battery <= IDLE_TOP_UP_BELOW and ticks_remaining > steps_home
    active = game.active()
    held = next((job for job in active if job.id == game.inventory), None)
    plans = work_plans(game, active, held, charger)
    finishable = [
        plans[str(option.job_id)]
        for option in work
        if str(option.job_id) in plans
        and plans[str(option.job_id)]["can_finish_before_deadline"]
    ]
    return any(not plan["enough_battery"] for plan in finishable)


def choices(game):
    available = {
        ACTION_NAMES[index]: Option(game, index) for index in legal_options(game)
    }
    if "recharge" in available and len(available) > 1:
        if not _recharge_useful(game, available):
            del available["recharge"]
    return available


def option_observation(game, available):
    payload = observation(game)
    payload["observation_version"] = VERSION
    budgets = payload["battery_plan"]["minimum_battery_by_job"]
    plans = payload["time_plan"]["jobs"]
    options = {}
    for name, option in available.items():
        plan = plans.get(str(option.job_id), {})
        options[name] = {
            "job_id": option.job_id,
            "battery_needed_with_return": budgets.get(str(option.job_id)),
            "ticks_needed": plan.get("ticks_needed"),
            "ticks_until_deadline": plan.get("ticks_until_deadline"),
            "can_finish_before_deadline": plan.get("can_finish_before_deadline"),
            "enough_battery": plan.get("enough_battery"),
        }
    return {"available_options": options, **payload}
