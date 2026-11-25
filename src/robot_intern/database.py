import os
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


class Base(DeclarativeBase):
    pass


class RunRecord(Base):
    __tablename__ = "runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    mode: Mapped[str] = mapped_column(String(20), index=True)
    status: Mapped[str] = mapped_column(String(24), index=True)
    config: Mapped[dict] = mapped_column(JSON)
    snapshot: Mapped[dict] = mapped_column(JSON)
    replay: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class SavedReplay(Base):
    __tablename__ = "saved_replays"
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), primary_key=True)
    saved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )


class ResultRecord(Base):
    __tablename__ = "results"
    __table_args__ = (UniqueConstraint("run_id", "seat", name="uq_result_seat"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), index=True)
    seat: Mapped[int] = mapped_column(Integer)
    model_id: Mapped[str] = mapped_column(String(40), index=True)
    model_name: Mapped[str] = mapped_column(String(160))
    fingerprint: Mapped[str] = mapped_column(String(100), index=True)
    score: Mapped[float] = mapped_column(Float)
    ticks: Mapped[int] = mapped_column(Integer)
    completed: Mapped[int] = mapped_column(Integer)
    total: Mapped[int] = mapped_column(Integer)
    success: Mapped[int] = mapped_column(Integer)
    metrics: Mapped[dict] = mapped_column(JSON)


def setup_database(url=None):
    url = url or os.getenv("DATABASE_URL", "sqlite:///./runs/arena.db")
    if url.startswith("sqlite") and ":memory:" not in url:
        Path("runs").mkdir(exist_ok=True)
    options = (
        {"connect_args": {"check_same_thread": False}}
        if url.startswith("sqlite")
        else {"pool_pre_ping": True}
    )
    engine = create_engine(url, **options)
    Base.metadata.create_all(engine)
    return engine, sessionmaker(engine, expire_on_commit=False)
