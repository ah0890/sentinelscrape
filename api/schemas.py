"""Pydantic request/response schemas.

Kept separate from the SQLAlchemy models (models.py) so the API's public
contract can evolve independently of the storage schema — e.g. adding a
computed field like `drift_warning` here doesn't require a migration.
"""

from __future__ import annotations

import datetime
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, computed_field

T = TypeVar("T")

DRIFT_WARNING_THRESHOLD = 0.10


class SpiderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    target_url: str
    description: str | None
    is_active: bool
    created_at: datetime.datetime


class SpiderRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    spider_id: int
    started_at: datetime.datetime
    finished_at: datetime.datetime | None
    status: str
    items_scraped: int
    items_invalid: int
    fallback_selector_used_count: int
    error_message: str | None

    @computed_field
    @property
    def drift_warning(self) -> bool:
        """True when fallback selectors were used on more than 10% of items.

        A spike here usually means the target site changed its markup and
        the fallback selectors are propping up extraction — worth a human
        look even though the run technically "succeeded".
        """
        if self.items_scraped <= 0:
            return False
        return (self.fallback_selector_used_count / self.items_scraped) > DRIFT_WARNING_THRESHOLD


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    spider_id: int
    run_id: int
    source_url: str
    name: str
    price: float | None
    currency: str | None
    availability: str | None
    rating: float | None
    raw_data: dict[str, Any]
    scraped_at: datetime.datetime
    content_hash: str


class QuarantineItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    spider_id: int
    run_id: int
    raw_data: dict[str, Any]
    validation_errors: list[str]
    created_at: datetime.datetime


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class RunTriggerResponse(BaseModel):
    message: str
    spider_name: str


class StatsOverviewOut(BaseModel):
    total_items: int
    active_spider_count: int
    success_rate_7d: float
    drift_warning_count: int


class HealthOut(BaseModel):
    status: str
