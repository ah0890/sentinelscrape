"""SQLAlchemy ORM models matching the schema in BUILD_PLAN.md Section 4.

Shared by the FastAPI app and the Scrapy pipelines so both processes agree
on a single source of truth for the schema, migrated via Alembic (Phase 4).
"""

from __future__ import annotations

import datetime

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from api.database import Base

# JSONB on Postgres (indexable, binary-stored); plain JSON elsewhere (e.g.
# SQLite in tests), since JSONB is a Postgres-only extension.
JSONType = JSON().with_variant(JSONB(), "postgresql")


class Spider(Base):
    __tablename__ = "spiders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    target_url: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500))
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    runs: Mapped[list[SpiderRun]] = relationship(back_populates="spider")
    items: Mapped[list[Item]] = relationship(back_populates="spider")
    quarantine_items: Mapped[list[QuarantineItem]] = relationship(back_populates="spider")


class SpiderRun(Base):
    __tablename__ = "spider_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    spider_id: Mapped[int] = mapped_column(ForeignKey("spiders.id"), nullable=False)
    started_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finished_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="running")
    items_scraped: Mapped[int] = mapped_column(Integer, default=0)
    items_invalid: Mapped[int] = mapped_column(Integer, default=0)
    fallback_selector_used_count: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(String(2000))

    spider: Mapped[Spider] = relationship(back_populates="runs")
    items: Mapped[list[Item]] = relationship(back_populates="run")
    quarantine_items: Mapped[list[QuarantineItem]] = relationship(back_populates="run")


class Item(Base):
    __tablename__ = "items"
    __table_args__ = (UniqueConstraint("spider_id", "content_hash", name="uq_item_spider_hash"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    spider_id: Mapped[int] = mapped_column(ForeignKey("spiders.id"), nullable=False)
    run_id: Mapped[int] = mapped_column(ForeignKey("spider_runs.id"), nullable=False)
    source_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    price: Mapped[float | None] = mapped_column(Float)
    currency: Mapped[str | None] = mapped_column(String(10))
    availability: Mapped[str | None] = mapped_column(String(50))
    rating: Mapped[float | None] = mapped_column(Float)
    raw_data: Mapped[dict] = mapped_column(JSONType, default=dict)
    scraped_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    spider: Mapped[Spider] = relationship(back_populates="items")
    run: Mapped[SpiderRun] = relationship(back_populates="items")


class QuarantineItem(Base):
    __tablename__ = "quarantine_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    spider_id: Mapped[int] = mapped_column(ForeignKey("spiders.id"), nullable=False)
    run_id: Mapped[int] = mapped_column(ForeignKey("spider_runs.id"), nullable=False)
    raw_data: Mapped[dict] = mapped_column(JSONType, default=dict)
    validation_errors: Mapped[list] = mapped_column(JSONType, default=list)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    spider: Mapped[Spider] = relationship(back_populates="quarantine_items")
    run: Mapped[SpiderRun] = relationship(back_populates="quarantine_items")
