"""Dashboard summary/overview endpoint."""

from __future__ import annotations

import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from api.database import get_db
from api.models import Item, Spider, SpiderRun
from api.schemas import DRIFT_WARNING_THRESHOLD, StatsOverviewOut

router = APIRouter(tags=["stats"])


@router.get(
    "/stats/overview",
    response_model=StatsOverviewOut,
    summary="Dashboard summary stats",
    description=(
        "Aggregate counts for the Overview page: total items, active spiders, "
        "7-day run success rate, and how many runs are flagged with a selector-drift "
        "warning (fallback selectors used on more than 10% of a run's items)."
    ),
)
def stats_overview(db: Session = Depends(get_db)) -> StatsOverviewOut:
    total_items = db.query(func.count(Item.id)).scalar() or 0
    active_spider_count = (
        db.query(func.count(Spider.id)).filter(Spider.is_active.is_(True)).scalar() or 0
    )

    week_ago = datetime.datetime.now(datetime.UTC) - datetime.timedelta(days=7)
    recent_runs = db.query(SpiderRun).filter(SpiderRun.started_at >= week_ago).all()
    if recent_runs:
        success_count = sum(1 for r in recent_runs if r.status == "success")
        success_rate_7d = round(success_count / len(recent_runs) * 100, 1)
    else:
        success_rate_7d = 0.0

    all_runs = db.query(SpiderRun).filter(SpiderRun.items_scraped > 0).all()
    drift_warning_count = sum(
        1
        for r in all_runs
        if (r.fallback_selector_used_count / r.items_scraped) > DRIFT_WARNING_THRESHOLD
    )

    return StatsOverviewOut(
        total_items=total_items,
        active_spider_count=active_spider_count,
        success_rate_7d=success_rate_7d,
        drift_warning_count=drift_warning_count,
    )
