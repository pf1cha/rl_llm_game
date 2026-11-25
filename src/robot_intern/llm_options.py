from .full_q import ACTION_NAMES, Option, legal_options
from .llm_observation import observation

VERSION = "office-options-v1"

RULES = """You schedule work for an office robot. Maximize completed jobs and score
before their deadlines while keeping the battery alive.

Return exactly one JSON object {"option":"NAME"}, replacing NAME with one key
from available_options. Each choice runs until the job is resolved or picked-up
inventory changes, charging reaches 100%, or one tick passes for wait. The shared
controller walks around furniture and performs the required interactions.
You receive the updated game state at the next choice.

Select a work option when it has enough energy to finish and return to the
charger. Prefer a feasible job that is about to expire, then one with good
reward for the effort. A work option represents the specific job_id shown;
at a shared source the engine may hand over a different earlier-deadline job.

Use recharge before taking work that would leave you stranded. When carrying
an item, finish it if you have enough battery for the remaining work and return.
Recharging takes time and does not complete tasks. If enough battery and time
remain for useful work, do that work instead of topping up. A full battery
removes recharge from the choices. If no work is available, use idle time to
recharge when battery is low enough to benefit. Otherwise choose wait if offered.

battery_plan.minimum_battery_by_job includes a return trip and a reserve. An
option may show a null budget if another job at the same source currently has
pickup priority. Use the remaining time and job deadlines from the state.
"""


def choices(game):
    return {ACTION_NAMES[index]: Option(game, index) for index in legal_options(game)}


def option_observation(game, available):
    payload = observation(game)
    payload["observation_version"] = VERSION
    budgets = payload["battery_plan"]["minimum_battery_by_job"]
    options = {
        name: {
            "job_id": option.job_id,
            "battery_needed_with_return": budgets.get(str(option.job_id)),
        }
        for name, option in available.items()
    }
    return {"available_options": options, **payload}
