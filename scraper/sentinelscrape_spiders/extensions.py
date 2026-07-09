"""Scrapy extension that writes a `spider_runs` row per crawl.

Kept separate from the item pipelines because it tracks the run as a whole
(start/finish/status/aggregate counts), not per-item concerns like
validation or dedup. It opens the run row when the spider starts and stamps
`spider.current_run_id` so the pipelines can attach items/quarantine rows to
the right run.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime
from pathlib import Path

from scrapy import signals
from scrapy.crawler import Crawler
from scrapy.spiders import Spider

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from api.database import SessionLocal  # noqa: E402
from api.models import Spider as SpiderModel  # noqa: E402
from api.models import SpiderRun  # noqa: E402


class StatsReportingExtension:
    def __init__(self) -> None:
        self.run_id: int | None = None

    @classmethod
    def from_crawler(cls, crawler: Crawler) -> StatsReportingExtension:
        ext = cls()
        crawler.signals.connect(ext.spider_opened, signal=signals.spider_opened)
        crawler.signals.connect(ext.spider_closed, signal=signals.spider_closed)
        return ext

    def spider_opened(self, spider: Spider) -> None:
        db = SessionLocal()
        try:
            spider_row = db.query(SpiderModel).filter_by(name=spider.name).first()
            if spider_row is None:
                start_urls = getattr(spider, "start_urls", None) or [""]
                spider_row = SpiderModel(
                    name=spider.name,
                    target_url=start_urls[0],
                    description=f"Auto-registered on first run of {spider.name}",
                )
                db.add(spider_row)
                db.commit()
                db.refresh(spider_row)

            run = SpiderRun(spider_id=spider_row.id, status="running")
            db.add(run)
            db.commit()
            db.refresh(run)

            self.run_id = run.id
            spider.current_run_id = run.id
            spider.current_spider_id = spider_row.id
        finally:
            db.close()

    #: Reasons that mean the spider was deliberately cut short (a CLOSESPIDER_*
    #: limit, or a graceful Ctrl-C) rather than failing — still worth flagging
    #: as incomplete, but not an error.
    PARTIAL_REASONS = frozenset(
        {
            "closespider_timeout",
            "closespider_itemcount",
            "closespider_pagecount",
            "closespider_errorcount",
            "shutdown",
        }
    )
    #: Reasons that mean the crawl was aborted, not just stopped early.
    FAILURE_REASONS = frozenset({"cancelled"})

    def spider_closed(self, spider: Spider, reason: str) -> None:
        if self.run_id is None:
            return

        stats = spider.crawler.stats.get_stats()
        items_scraped = stats.get("item_scraped_count", 0)
        items_invalid = stats.get("items_invalid_count", 0)
        fallback_used_count = stats.get("fallback_used_count", 0)

        if reason in self.FAILURE_REASONS:
            status = "failed"
        elif reason in self.PARTIAL_REASONS or items_invalid > 0:
            status = "partial"
        elif reason == "finished":
            status = "success"
        else:
            # Unrecognized reason (e.g. an unhandled spider exception) —
            # treat conservatively as a failure rather than assume success.
            status = "failed"

        db = SessionLocal()
        try:
            run = db.get(SpiderRun, self.run_id)
            if run is not None:
                run.finished_at = datetime.now(UTC)
                run.status = status
                run.items_scraped = items_scraped
                run.items_invalid = items_invalid
                run.fallback_selector_used_count = fallback_used_count
                if status == "failed":
                    run.error_message = f"Spider closed with reason: {reason}"
                db.commit()
        finally:
            db.close()
