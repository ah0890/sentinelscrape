"""Shared pytest fixtures.

Puts both `api/` and `scraper/sentinelscrape_spiders/` on sys.path so tests
can import application code the same way the running processes do, and
provides an isolated SQLite DB per test — nothing here talks to a real
Postgres or the network.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from scrapy.http import HtmlResponse
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRAPER_DIR = REPO_ROOT / "scraper"
for path in (REPO_ROOT, SCRAPER_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def _load_fixture_response(filename: str, url: str) -> HtmlResponse:
    body = (FIXTURES_DIR / filename).read_bytes()
    return HtmlResponse(url=url, body=body, encoding="utf-8")


@pytest.fixture
def fixture_response():
    """Returns a loader: fixture_response(filename, url) -> HtmlResponse."""
    return _load_fixture_response


@pytest.fixture
def test_engine(tmp_path):
    from api import models  # noqa: F401  (registers tables on Base.metadata)
    from api.database import Base

    engine = create_engine(f"sqlite:///{tmp_path}/test.db")
    Base.metadata.create_all(engine)
    return engine


@pytest.fixture
def test_sessionmaker(test_engine):
    return sessionmaker(bind=test_engine, autoflush=False, autocommit=False, future=True)


@pytest.fixture
def seeded_spider_run(test_sessionmaker):
    """Inserts one Spider + one SpiderRun row; returns (spider_id, run_id)."""
    from api.models import Spider, SpiderRun

    session = test_sessionmaker()
    try:
        spider = Spider(name="test_spider", target_url="https://example.invalid/", is_active=True)
        session.add(spider)
        session.commit()
        session.refresh(spider)

        run = SpiderRun(spider_id=spider.id, status="running")
        session.add(run)
        session.commit()
        session.refresh(run)

        return spider.id, run.id
    finally:
        session.close()
