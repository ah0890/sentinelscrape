"""Triggers a spider run as a detached subprocess.

`POST /api/spiders/{id}/run` needs to return immediately rather than block
on a multi-second (or multi-minute) crawl, and the portfolio scope doesn't
warrant a task queue. A real production deployment would swap this for a
Celery task (or similar) so runs survive an API restart and can be retried,
rate-limited, and monitored independently of the request/response cycle.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRAPER_DIR = REPO_ROOT / "scraper"

VALID_SPIDER_NAMES = {"books_spider", "quotes_spider", "mock_ecommerce_spider"}


def trigger_spider_run(spider_name: str) -> None:
    """Launches `scrapy crawl <spider_name>` detached from the API process.

    Raises ValueError for unknown spider names so callers can 400 before
    ever shelling out.
    """
    if spider_name not in VALID_SPIDER_NAMES:
        raise ValueError(f"Unknown spider: {spider_name}")

    subprocess.Popen(  # noqa: S603 — fixed argv, no shell, name validated above
        [sys.executable, "-m", "scrapy", "crawl", spider_name],
        cwd=SCRAPER_DIR,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
