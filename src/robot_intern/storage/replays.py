from typing import Annotated, Literal

from pydantic import BaseModel, Field

from ..core.engine import VERSION, Job, OfficeGame
from ..core.office import OFFICE, walkable

Coordinate = Annotated[int, Field(ge=0, le=9, strict=True)]
Tile = tuple[Coordinate, Coordinate]


class RecordedJob(BaseModel):
    id: int = Field(ge=0, le=14)
    kind: Literal["delivery", "coffee", "clean", "repair"]
    source: Tile
    destination: Tile
    release: int = Field(ge=0, le=2000)
    deadline: int = Field(ge=1, le=2000)


class Transition(BaseModel):
    tick: int = Field(ge=0, lt=2000)
    action: int = Field(ge=-1, le=7, strict=True)
    position: Tile
    score: float = Field(allow_inf_nan=False)
    battery: int = Field(ge=0, le=100)


class ReplaySeat(BaseModel):
    model: str = Field(max_length=256)
    jobs: list[RecordedJob] = Field(max_length=15)
    trajectory: list[Transition] = Field(max_length=2000)


class ReplayConfig(BaseModel):
    mode: Literal["automatic", "manual", "battle"]
    horizon: int = Field(ge=1, le=2000)
    seed: int = Field(ge=0, le=2**31 - 1)


class ReplayFile(BaseModel):
    version: str
    office_version: str
    config: ReplayConfig
    players: list[ReplaySeat] = Field(min_length=1, max_length=2)


def seat_timeline(seat, config):
    jobs = []
    for job in seat.jobs:
        if not walkable(job.source) or not walkable(job.destination):
            raise ValueError("A replay task refers to a blocked tile.")
        if not job.release < job.deadline <= config.horizon:
            raise ValueError("A replay task falls outside the shift.")
        jobs.append(Job(**job.model_dump(mode="json")))
    if len({job.id for job in jobs}) != len(jobs):
        raise ValueError("A replay contains duplicate task IDs.")
    game = OfficeGame(jobs, config.horizon, manual=config.mode == "manual")
    frames = [
        {
            "position": game.position[:],
            "battery": 100,
            "score": 0,
            "inventory": None,
            "action": None,
            "events": [],
        }
    ]
    missed = set()
    for step in seat.trajectory:
        if game.done or step.tick != game.tick:
            raise ValueError("Replay ticks must be consecutive and within the shift.")
        previous_item, battery = game.inventory, game.battery
        game.step(step.action)
        if list(step.position) != game.position or step.battery != game.battery:
            raise ValueError("Recorded movements do not match this office.")
        events = []
        if previous_item is None and game.inventory is not None:
            events.append("pickup")
        if game.battery > battery:
            events.append("recharge")
        if any(j.completed_at == game.tick for j in game.jobs):
            events.append("completion")
        expired = {j.id for j in game.jobs if j.status == "failed"}
        if expired - missed:
            events.append("deadline")
        missed = expired
        frames.append(
            {
                "position": game.position[:],
                "battery": step.battery,
                "score": step.score,
                "action": step.action,
                "inventory": game.inventory,
                "events": events,
            }
        )
    return {
        "model": seat.model,
        "jobs": [job.public() for job in game.jobs],
        "frames": frames,
    }


def timeline(recording):
    if recording.version != VERSION or recording.office_version != OFFICE["version"]:
        raise ValueError("This replay uses a different office layout or game version.")
    expected = 2 if recording.config.mode == "battle" else 1
    if len(recording.players) != expected:
        raise ValueError("The replay mode and number of robots do not match.")
    return {
        "config": recording.config.model_dump(),
        "players": [
            seat_timeline(seat, recording.config) for seat in recording.players
        ],
    }
