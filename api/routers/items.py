"""Scraped-item and quarantine-item endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from api.database import get_db
from api.models import Item, QuarantineItem
from api.schemas import ItemOut, PaginatedResponse, QuarantineItemOut

router = APIRouter(tags=["items"])


@router.get("/items", response_model=PaginatedResponse[ItemOut], summary="List scraped items")
def list_items(
    spider_id: int | None = None,
    search: str | None = Query(None, description="Case-insensitive substring match on item name"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ItemOut]:
    query = db.query(Item)
    if spider_id is not None:
        query = query.filter(Item.spider_id == spider_id)
    if search:
        query = query.filter(Item.name.ilike(f"%{search}%"))
    query = query.order_by(Item.scraped_at.desc())

    total = query.with_entities(func.count(Item.id)).scalar()
    rows = query.offset((page - 1) * page_size).limit(page_size).all()

    return PaginatedResponse(
        items=[ItemOut.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/quarantine",
    response_model=PaginatedResponse[QuarantineItemOut],
    summary="List quarantined (validation-failed) items",
)
def list_quarantine_items(
    spider_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse[QuarantineItemOut]:
    query = db.query(QuarantineItem)
    if spider_id is not None:
        query = query.filter(QuarantineItem.spider_id == spider_id)
    query = query.order_by(QuarantineItem.created_at.desc())

    total = query.with_entities(func.count(QuarantineItem.id)).scalar()
    rows = query.offset((page - 1) * page_size).limit(page_size).all()

    return PaginatedResponse(
        items=[QuarantineItemOut.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )
