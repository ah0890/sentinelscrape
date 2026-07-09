"""FastAPI endpoint tests against an isolated SQLite DB — no live network calls.

`trigger_spider_run` is monkeypatched so `POST /api/spiders/{id}/run` never
actually shells out to `scrapy crawl` during tests.
"""

from __future__ import annotations

import datetime

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def seeded_db(test_sessionmaker):
    from api.models import Item, QuarantineItem, Spider, SpiderRun

    session = test_sessionmaker()
    try:
        active_spider = Spider(
            name="books_spider", target_url="https://books.toscrape.com/", is_active=True
        )
        inactive_spider = Spider(
            name="retired_spider", target_url="https://example.invalid/", is_active=False
        )
        session.add_all([active_spider, inactive_spider])
        session.commit()
        session.refresh(active_spider)
        session.refresh(inactive_spider)

        now = datetime.datetime.now(datetime.UTC)
        run1 = SpiderRun(
            spider_id=active_spider.id,
            status="success",
            items_scraped=10,
            items_invalid=1,
            fallback_selector_used_count=0,
            started_at=now,
            finished_at=now,
        )
        run2 = SpiderRun(
            spider_id=active_spider.id,
            status="partial",
            items_scraped=5,
            items_invalid=0,
            fallback_selector_used_count=2,  # 40% > 10% -> drift warning
            started_at=now,
            finished_at=now,
        )
        session.add_all([run1, run2])
        session.commit()
        session.refresh(run1)
        session.refresh(run2)

        for i in range(3):
            session.add(
                Item(
                    spider_id=active_spider.id,
                    run_id=run1.id,
                    source_url=f"https://books.toscrape.com/book-{i}",
                    name=f"Test Book {i}",
                    price=9.99 + i,
                    currency="GBP",
                    availability="In stock",
                    rating=4.0,
                    raw_data={},
                    content_hash=f"book-hash-{i}",
                )
            )
        session.add(
            QuarantineItem(
                spider_id=active_spider.id,
                run_id=run1.id,
                raw_data={"name": "Bad Book"},
                validation_errors=["price must be numeric and > 0, got -1"],
            )
        )
        session.commit()

        return {
            "active_spider_id": active_spider.id,
            "inactive_spider_id": inactive_spider.id,
            "run1_id": run1.id,
            "run2_id": run2.id,
        }
    finally:
        session.close()


@pytest.fixture
def client(test_sessionmaker, seeded_db, monkeypatch):
    import api.routers.spiders as spiders_router
    from api.database import get_db
    from api.main import app

    monkeypatch.setattr(spiders_router, "trigger_spider_run", lambda name: None)

    def override_get_db():
        session = test_sessionmaker()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        test_client.seeded = seeded_db
        yield test_client
    app.dependency_overrides.clear()


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_spiders(client):
    response = client.get("/api/spiders")
    assert response.status_code == 200
    names = {s["name"] for s in response.json()}
    assert names == {"books_spider", "retired_spider"}


def test_get_spider(client):
    spider_id = client.seeded["active_spider_id"]
    response = client.get(f"/api/spiders/{spider_id}")
    assert response.status_code == 200
    assert response.json()["name"] == "books_spider"


def test_get_spider_404(client):
    response = client.get("/api/spiders/999999")
    assert response.status_code == 404


def test_run_active_spider_returns_202(client):
    spider_id = client.seeded["active_spider_id"]
    response = client.post(f"/api/spiders/{spider_id}/run")
    assert response.status_code == 202
    assert response.json()["spider_name"] == "books_spider"


def test_run_inactive_spider_returns_400(client):
    spider_id = client.seeded["inactive_spider_id"]
    response = client.post(f"/api/spiders/{spider_id}/run")
    assert response.status_code == 400


def test_run_missing_spider_returns_404(client):
    response = client.post("/api/spiders/999999/run")
    assert response.status_code == 404


def test_list_spider_runs_paginated(client):
    spider_id = client.seeded["active_spider_id"]
    response = client.get(f"/api/spiders/{spider_id}/runs?page=1&page_size=1")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert body["page"] == 1
    assert body["page_size"] == 1
    assert len(body["items"]) == 1


def test_spider_run_drift_warning_computed(client):
    run_id = client.seeded["run2_id"]
    response = client.get(f"/api/runs/{run_id}")
    assert response.status_code == 200
    assert response.json()["drift_warning"] is True


def test_get_run_404(client):
    response = client.get("/api/runs/999999")
    assert response.status_code == 404


def test_list_items(client):
    response = client.get("/api/items")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert len(body["items"]) == 3


def test_list_items_filtered_by_spider(client):
    inactive_id = client.seeded["inactive_spider_id"]
    response = client.get(f"/api/items?spider_id={inactive_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 0
    assert body["items"] == []


def test_list_items_search(client):
    response = client.get("/api/items?search=Test Book 1")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["name"] == "Test Book 1"


def test_list_quarantine(client):
    response = client.get("/api/quarantine")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert "price" in body["items"][0]["validation_errors"][0]


def test_stats_overview(client):
    response = client.get("/api/stats/overview")
    assert response.status_code == 200
    body = response.json()
    assert body["total_items"] == 3
    assert body["active_spider_count"] == 1
    assert body["drift_warning_count"] == 1
