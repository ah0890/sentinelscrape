"""Spider and spider-run endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from api.database import get_db
from api.models import Spider, SpiderRun
from api.schemas import PaginatedResponse, RunTriggerResponse, SpiderOut, SpiderRunOut
from api.services.scheduler import trigger_spider_run

router = APIRouter(tags=["spiders"])


@router.get("/spiders", response_model=list[SpiderOut], summary="List all spiders")
def list_spiders(db: Session = Depends(get_db)) -> list[Spider]:
    return db.query(Spider).order_by(Spider.name).all()


@router.get("/spiders/{spider_id}", response_model=SpiderOut, summary="Get a spider by ID")
def get_spider(spider_id: int, db: Session = Depends(get_db)) -> Spider:
    spider = db.get(Spider, spider_id)
    if spider is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Spider {spider_id} not found")
    return spider


@router.post(
    "/spiders/{spider_id}/run",
    response_model=RunTriggerResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Trigger a spider run",
    description=(
        "Launches `scrapy crawl <spider_name>` as a detached subprocess and returns "
        "immediately. The resulting spider_runs row appears once the crawl's "
        "StatsReportingExtension opens it — poll GET /api/spiders/{id}/runs to watch it."
    ),
)
def run_spider(spider_id: int, db: Session = Depends(get_db)) -> RunTriggerResponse:
    spider = db.get(Spider, spider_id)
    if spider is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Spider {spider_id} not found")
    if not spider.is_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Spider '{spider.name}' is inactive")

    try:
        trigger_spider_run(spider.name)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc

    return RunTriggerResponse(message="Spider run triggered", spider_name=spider.name)


@router.get(
    "/spiders/{spider_id}/runs",
    response_model=PaginatedResponse[SpiderRunOut],
    summary="List runs for a spider",
)
def list_spider_runs(
    spider_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SpiderRunOut]:
    spider = db.get(Spider, spider_id)
    if spider is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Spider {spider_id} not found")

    query = db.query(SpiderRun).filter_by(spider_id=spider_id).order_by(SpiderRun.started_at.desc())
    total = query.with_entities(func.count(SpiderRun.id)).scalar()
    runs = query.offset((page - 1) * page_size).limit(page_size).all()

    return PaginatedResponse(
        items=[SpiderRunOut.model_validate(r) for r in runs],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/runs/{run_id}", response_model=SpiderRunOut, summary="Get a single spider run")
def get_run(run_id: int, db: Session = Depends(get_db)) -> SpiderRun:
    run = db.get(SpiderRun, run_id)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Run {run_id} not found")
    return run
