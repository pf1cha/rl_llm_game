import logging
import threading
import uuid
from contextlib import asynccontextmanager
from copy import deepcopy
from dataclasses import asdict
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, update

from ..agents.agents import Policy, catalog
from ..storage.database import ResultRecord, RunRecord, SavedReplay, setup_database
from ..core.engine import VERSION, OfficeGame, schedule, schedule_hash
from ..core.office import OFFICE, ROOT
from ..agents.llm.providers import failure, profiles
from ..storage.replays import ReplayFile, timeline

load_dotenv(ROOT / ".env")


class CreateRun(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["automatic", "manual", "battle"] = "automatic"
    models: list[str] = Field(
        default_factory=lambda: ["scripted-edf"], min_length=1, max_length=2
    )
    seed: int = Field(default=42, ge=0, le=2**31 - 1)
    task_count: int = Field(default=8, ge=1, le=15)
    horizon: int = Field(default=600, ge=100, le=2000)
    arrival_rate: float = Field(default=0.08, ge=0.01, le=1)


class StepRequest(BaseModel):
    count: int = Field(default=1, ge=1, le=20)
    single_step: bool = False
    human_action: int | None = Field(default=None, ge=0, le=7, strict=True)
    expected_tick: int | None = Field(default=None, ge=0, strict=True)


class TaskRequest(BaseModel):
    kind: Literal["delivery", "clean", "repair", "coffee"]
    deadline: int | None = Field(default=None, ge=1, le=2000)
    destination_index: int | None = Field(default=None, ge=0, le=3)


class ControlRequest(BaseModel):
    action: Literal["pause", "resume", "stop", "close_intake"]


class HumanSeat:
    id = "human"
    name = "Human player"

    def metrics(self):
        return {"calls": 0, "tokens": 0, "decision_ms": 0}


FINAL = ("completed", "stopped", "error")


class LiveRun:
    def __init__(self, config):
        self.id = str(uuid.uuid4())
        self.config = config.model_dump()
        tasks = (
            []
            if config.mode == "manual"
            else schedule(
                config.seed, config.task_count, config.arrival_rate, config.horizon
            )
        )
        self.schedule_hash = schedule_hash(tasks)
        self.games = [
            OfficeGame(tasks, config.horizon, config.mode == "manual", config.seed)
            for _ in config.models
        ]
        self.policies = [
            HumanSeat() if model_id == "human" else Policy(model_id, config.seed + i)
            for i, model_id in enumerate(config.models)
        ]
        self.status, self.error = "running", None
        self.error_code = None
        self.lock = threading.RLock()
        self.saved_results = False
        self.replay_saved = False

    def snapshot(self):
        return {
            "id": self.id,
            "config": self.config,
            "status": self.status,
            "error": self.error,
            "error_code": self.error_code,
            "replay_available": self.status in FINAL,
            "replay_saved": self.replay_saved,
            "schedule_hash": self.schedule_hash,
            "players": [
                {
                    "name": p.name,
                    "model_id": p.id,
                    "robot_name": "Tango" if i == 0 else "Mango",
                    "state": g.public(),
                    "usage": p.metrics(),
                }
                for i, (p, g) in enumerate(zip(self.policies, self.games))
            ],
        }

    def replay(self):
        return {
            "version": VERSION,
            "office_version": OFFICE["version"],
            "config": self.config,
            "schedule_hash": self.schedule_hash,
            "players": [
                {
                    "model": p.name,
                    "reason": g.reason,
                    "jobs": [
                        {
                            **asdict(j),
                            "stage": "collect",
                            "progress": 0,
                            "status": "pending",
                            "completed_at": None,
                        }
                        for j in g.jobs
                    ],
                    "final_jobs": [asdict(j) for j in g.jobs],
                    "trajectory": g.trajectory,
                }
                for p, g in zip(self.policies, self.games)
            ],
        }


def comparison_group(mode, task_count, horizon, arrival_rate):
    return f"{VERSION}:{mode}:{task_count}:{horizon}:{arrival_rate}"


def create_app(database_url=None):
    profiles()
    engine, Session = setup_database(database_url)
    active = {}
    registry_lock = threading.Lock()
    with Session.begin() as db:
        db.execute(
            update(RunRecord)
            .where(RunRecord.status.in_(["running", "paused"]))
            .values(status="interrupted")
        )

    @asynccontextmanager
    async def lifespan(app):
        yield
        engine.dispose()

    app = FastAPI(title="Robot Intern Arena", version="0.2.0", lifespan=lifespan)
    app.state.active_runs = active

    def get_live(run_id):
        run = active.get(run_id)
        if not run:
            raise HTTPException(
                409,
                "This run is archived or was interrupted by a server restart. Start a new run.",
            )
        return run

    def persist(run):
        snap = run.snapshot()
        with Session.begin() as db:
            record = db.get(RunRecord, run.id)
            record.status, record.snapshot = run.status, snap
            if run.status == "completed" and not run.saved_results:
                cfg = run.config
                fingerprint = comparison_group(
                    cfg["mode"], cfg["task_count"], cfg["horizon"], cfg["arrival_rate"]
                )
                for seat, (policy, game) in enumerate(zip(run.policies, run.games)):
                    db.add(
                        ResultRecord(
                            run_id=run.id,
                            seat=seat,
                            model_id=policy.id,
                            model_name=policy.name,
                            fingerprint=fingerprint,
                            score=game.score,
                            ticks=game.tick,
                            completed=sum(j.status == "completed" for j in game.jobs),
                            total=len(game.jobs),
                            success=int(game.reason == "success"),
                            metrics={
                                **policy.metrics(),
                                "reason": game.reason,
                                "invalid_actions": game.invalid_actions,
                            },
                        )
                    )
        if run.status == "completed":
            run.saved_results = True
        return snap

    @app.get("/api/health")
    def health():
        with Session() as db:
            db.execute(select(1))
        return {
            "ok": True,
            "version": VERSION,
            "storage": "postgresql"
            if engine.dialect.name == "postgresql"
            else "sqlite",
        }

    @app.get("/api/office")
    def office():
        return OFFICE

    @app.get("/api/models")
    def models():
        return catalog()

    @app.post("/api/runs", status_code=201)
    def create(config: CreateRun):
        if len(config.models) != (2 if config.mode == "battle" else 1):
            raise HTTPException(
                422, "Battle requires two models; other modes require one"
            )
        if "human" in config.models and (
            config.mode != "battle"
            or config.models[0] != "human"
            or config.models[1] == "human"
        ):
            raise HTTPException(
                422, "Choose a human as Tango and an agent as Mango in battle."
            )
        with registry_lock:
            finished = [key for key, run in active.items() if run.status in FINAL]
            for key in finished[:-10]:
                del active[key]
            if sum(run.status not in FINAL for run in active.values()) >= 50:
                raise HTTPException(
                    429, "Too many live runs. Stop an existing run first."
                )
            try:
                run = LiveRun(config)
            except (ValueError, ImportError, OSError) as exc:
                raise HTTPException(
                    422,
                    "Model unavailable. Check configuration and optional RL dependencies.",
                ) from exc
            with Session.begin() as db:
                db.add(
                    RunRecord(
                        id=run.id,
                        mode=config.mode,
                        status=run.status,
                        config=run.config,
                        snapshot=run.snapshot(),
                    )
                )
            active[run.id] = run
        return run.snapshot()

    @app.get("/api/runs")
    def history(limit: int = Query(30, ge=1, le=100)):
        with Session() as db:
            records = db.scalars(
                select(RunRecord).order_by(RunRecord.created_at.desc()).limit(limit)
            ).all()
            return [
                {
                    "id": r.id,
                    "created_at": r.created_at.isoformat(),
                    "mode": r.mode,
                    "status": r.status,
                    "config": r.config,
                    "players": r.snapshot["players"],
                }
                for r in records
            ]

    @app.get("/api/runs/{run_id}")
    def read_run(run_id: str):
        run = active.get(run_id)
        if run:
            with run.lock:
                return run.snapshot()
        with Session() as db:
            record = db.get(RunRecord, run_id)
            if record is None:
                raise HTTPException(404, "Run not found")
            snap = deepcopy(record.snapshot)
            snap["status"] = record.status
            snap["replay_available"] = record.replay is not None
            snap["replay_saved"] = db.get(SavedReplay, run_id) is not None
            return snap

    @app.post("/api/runs/{run_id}/step")
    def step(run_id: str, request: StepRequest):
        run = get_live(run_id)
        with run.lock:
            if run.status not in ("running", "paused"):
                return run.snapshot()
            if run.status == "paused" and not request.single_step:
                raise HTTPException(409, "Run is paused")
            if request.single_step and request.count != 1:
                raise HTTPException(422, "Single step advances exactly one tick")
            human_turn = run.policies[0].id == "human" and not run.games[0].done
            if human_turn:
                if request.human_action is None or request.count != 1:
                    raise HTTPException(
                        422, "A human turn needs one action and one tick."
                    )
                if request.expected_tick != run.games[0].tick:
                    raise HTTPException(409, "This turn has changed. Refresh the run.")
            elif request.human_action is not None:
                raise HTTPException(409, "This seat is not waiting for a human action.")
            for _ in range(request.count):
                if (
                    run.config["mode"] == "manual"
                    and not run.games[0].active()
                    and not run.games[0].intake_closed
                ):
                    break
                try:
                    turns = [
                        (
                            game,
                            request.human_action
                            if policy.id == "human"
                            else policy.act(game),
                        )
                        for policy, game in zip(run.policies, run.games)
                        if not game.done
                    ]
                    for game, action in turns:
                        game.step(action)
                except httpx_error_types() as exc:
                    run.status = "error"
                    run.error_code, run.error = failure(exc)
                    logging.getLogger(__name__).warning(
                        "Inference failed: code=%s", run.error_code
                    )
                    break
                if all(g.done for g in run.games):
                    run.status = "completed"
                    break
            return persist(run)

    @app.post("/api/runs/{run_id}/tasks")
    def add_task(run_id: str, request: TaskRequest):
        run = get_live(run_id)
        with run.lock:
            if run.status not in ("running", "paused"):
                raise HTTPException(409, "Run has ended")
            try:
                run.games[0].add_job(
                    request.kind, request.deadline, request.destination_index
                )
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
            return persist(run)

    @app.post("/api/runs/{run_id}/control")
    def control(run_id: str, request: ControlRequest):
        run = get_live(run_id)
        with run.lock:
            if run.status not in ("running", "paused"):
                raise HTTPException(409, "Run has ended")
            if request.action == "pause":
                run.status = "paused"
            elif request.action == "resume":
                run.status = "running"
            elif request.action == "stop":
                run.status = "stopped"
            elif request.action == "close_intake":
                if run.config["mode"] != "manual":
                    raise HTTPException(422, "Only manual runs have user task intake")
                if not run.games[0].jobs:
                    raise HTTPException(
                        422, "Add at least one task before closing intake"
                    )
                run.games[0].close_intake()
                if run.games[0].done:
                    run.status = "completed"
            return persist(run)

    @app.get("/api/runs/{run_id}/replay")
    def replay(run_id: str):
        run = active.get(run_id)
        if run:
            with run.lock:
                if run.status in FINAL:
                    return run.replay()
        with Session() as db:
            record = db.get(RunRecord, run_id)
            if not record:
                raise HTTPException(404, "Run not found")
            if record.replay is None:
                raise HTTPException(
                    409, "No finished recording is available for this run."
                )
            return record.replay

    @app.post("/api/runs/{run_id}/replay")
    def save_replay(run_id: str):
        recording = replay(run_id)
        with registry_lock, Session.begin() as db:
            if db.get(SavedReplay, run_id) is None:
                db.get(RunRecord, run_id).replay = recording
                db.add(SavedReplay(run_id=run_id))
        run = active.get(run_id)
        if run:
            with run.lock:
                run.replay_saved = True
        return {"id": run_id}

    @app.get("/api/replays")
    def saved_replays():
        query = (
            select(
                RunRecord.id, RunRecord.config, RunRecord.snapshot, SavedReplay.saved_at
            )
            .join(SavedReplay, RunRecord.id == SavedReplay.run_id)
            .order_by(SavedReplay.saved_at.desc())
        )
        with Session() as db:
            return [
                {
                    "id": row.id,
                    "mode": row.config["mode"],
                    "seed": row.config["seed"],
                    "players": [p["name"] for p in row.snapshot["players"]],
                    "saved_at": row.saved_at.isoformat(),
                }
                for row in db.execute(query)
            ]

    @app.post("/api/replays/preview")
    def preview(recording: ReplayFile):
        try:
            return timeline(recording)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/api/leaderboard")
    def leaderboard(
        mode: Literal["automatic", "manual", "battle"] = "automatic",
        task_count: int = Query(8, ge=1, le=15),
        horizon: int = Query(600, ge=100, le=2000),
        arrival_rate: float = Query(0.08, ge=0.01, le=1),
    ):
        fingerprint = comparison_group(mode, task_count, horizon, arrival_rate)
        with Session() as db:
            rows = db.execute(
                select(
                    ResultRecord.model_id,
                    ResultRecord.model_name,
                    func.count(ResultRecord.id),
                    func.avg(ResultRecord.score),
                    func.max(ResultRecord.score),
                    func.avg(ResultRecord.success),
                    func.avg(ResultRecord.completed),
                    func.avg(ResultRecord.ticks),
                )
                .where(ResultRecord.fingerprint == fingerprint)
                .group_by(ResultRecord.model_id, ResultRecord.model_name)
                .order_by(func.avg(ResultRecord.score).desc())
            ).all()
            return [
                {
                    "model_id": r[0],
                    "name": r[1],
                    "runs": r[2],
                    "average": round(r[3], 2),
                    "best": round(r[4], 2),
                    "success_rate": round(r[5] * 100, 1),
                    "completed": round(r[6], 1),
                    "ticks": round(r[7], 1),
                }
                for r in rows
            ]

    @app.get("/api/models/{model_id}/results")
    def model_results(model_id: str):
        with Session() as db:
            rows = db.execute(
                select(ResultRecord, RunRecord)
                .join(RunRecord, ResultRecord.run_id == RunRecord.id)
                .where(ResultRecord.model_id == model_id)
                .order_by(RunRecord.created_at.desc())
                .limit(50)
            ).all()
            return [
                {
                    "run_id": r.run_id,
                    "seat": r.seat,
                    "score": round(r.score, 3),
                    "ticks": r.ticks,
                    "completed": r.completed,
                    "total": r.total,
                    "mode": run.mode,
                    "seed": run.config["seed"],
                    "created_at": run.created_at.isoformat(),
                    "metrics": r.metrics,
                }
                for r, run in rows
            ]

    app.mount("/assets", StaticFiles(directory=ROOT / "frontend"), name="assets")

    @app.get("/")
    def index():
        return FileResponse(ROOT / "frontend" / "index.html")

    return app


def httpx_error_types():
    import httpx

    return (httpx.HTTPError, RuntimeError, ValueError, KeyError, IndexError, TypeError)
