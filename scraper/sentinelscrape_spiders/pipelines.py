"""Item pipelines, run in this order (see settings.py ITEM_PIPELINES):

1. ValidationPipeline   — reject structurally bad items into quarantine.
2. DeduplicationPipeline — skip items already seen for this spider.
3. PostgresPipeline     — persist the surviving items.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from itemadapter import ItemAdapter
from scrapy.crawler import Crawler
from scrapy.exceptions import DropItem

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from api.database import SessionLocal  # noqa: E402
from api.models import Item, QuarantineItem  # noqa: E402

REQUIRED_FIELDS = ("name", "source_url", "spider_name", "content_hash")


class ValidationPipeline:
    """Validates required fields and numeric ranges; quarantines the rest.

    Invalid items are written to `quarantine_items` *before* the DropItem is
    raised, so nothing scraped is silently discarded — it's either a valid
    `items` row or a `quarantine_items` row with the reason attached.
    """

    def __init__(self, crawler: Crawler) -> None:
        self.crawler = crawler

    @classmethod
    def from_crawler(cls, crawler: Crawler) -> ValidationPipeline:
        return cls(crawler)

    def open_spider(self) -> None:
        self.db = SessionLocal()

    def close_spider(self) -> None:
        self.db.close()

    def process_item(self, item: Any) -> Any:
        spider = self.crawler.spider
        adapter = ItemAdapter(item)
        errors = self._validate(adapter)

        if errors:
            self._quarantine(adapter, errors, spider)
            self.crawler.stats.inc_value("items_invalid_count")
            raise DropItem(f"Validation failed for {adapter.get('source_url')}: {errors}")

        return item

    def _validate(self, adapter: ItemAdapter) -> list[str]:
        errors: list[str] = []

        for field in REQUIRED_FIELDS:
            if not adapter.get(field):
                errors.append(f"missing required field '{field}'")

        price = adapter.get("price")
        if price is not None:
            if not isinstance(price, (int, float)) or price <= 0:
                errors.append(f"price must be numeric and > 0, got {price!r}")

        rating = adapter.get("rating")
        if rating is not None:
            if not isinstance(rating, (int, float)) or not (1 <= rating <= 5):
                errors.append(f"rating must be between 1 and 5, got {rating!r}")

        return errors

    def _quarantine(self, adapter: ItemAdapter, errors: list[str], spider: Any) -> None:
        spider_id = getattr(spider, "current_spider_id", None)
        run_id = getattr(spider, "current_run_id", None)
        if spider_id is None or run_id is None:
            spider.logger.error("No spider/run id set; skipping quarantine write")
            return

        quarantine_row = QuarantineItem(
            spider_id=spider_id,
            run_id=run_id,
            raw_data=dict(adapter),
            validation_errors=errors,
        )
        self.db.add(quarantine_row)
        self.db.commit()


class DeduplicationPipeline:
    """Skips items whose content hash was already seen for this spider.

    A fresh in-memory set of hashes is seeded from the DB, lazily, on the
    first item processed — not in `open_spider`, since Scrapy calls
    pipelines' `open_spider` *before* firing the `spider_opened` signal that
    sets `spider.current_spider_id` (see extensions.py), so the ID isn't
    available yet at `open_spider` time.
    """

    def __init__(self, crawler: Crawler) -> None:
        self.crawler = crawler
        self.seen_hashes: set[str] | None = None

    @classmethod
    def from_crawler(cls, crawler: Crawler) -> DeduplicationPipeline:
        return cls(crawler)

    def open_spider(self) -> None:
        self.db = SessionLocal()

    def close_spider(self) -> None:
        self.db.close()

    def process_item(self, item: Any) -> Any:
        if self.seen_hashes is None:
            self.seen_hashes = self._load_seen_hashes()

        adapter = ItemAdapter(item)
        content_hash = adapter.get("content_hash")

        if content_hash in self.seen_hashes:
            raise DropItem(f"Duplicate item, content_hash={content_hash}")

        self.seen_hashes.add(content_hash)
        return item

    def _load_seen_hashes(self) -> set[str]:
        spider_id = getattr(self.crawler.spider, "current_spider_id", None)
        if spider_id is None:
            return set()
        existing = self.db.query(Item.content_hash).filter_by(spider_id=spider_id).all()
        return {row[0] for row in existing}


class PostgresPipeline:
    """Persists validated, deduplicated items to the `items` table."""

    def __init__(self, crawler: Crawler) -> None:
        self.crawler = crawler

    @classmethod
    def from_crawler(cls, crawler: Crawler) -> PostgresPipeline:
        return cls(crawler)

    def open_spider(self) -> None:
        self.db = SessionLocal()

    def close_spider(self) -> None:
        self.db.close()

    def process_item(self, item: Any) -> Any:
        spider = self.crawler.spider
        adapter = ItemAdapter(item)
        spider_id = getattr(spider, "current_spider_id", None)
        run_id = getattr(spider, "current_run_id", None)
        if spider_id is None or run_id is None:
            raise DropItem("No spider/run id set; cannot persist item")

        row = Item(
            spider_id=spider_id,
            run_id=run_id,
            source_url=adapter["source_url"],
            name=adapter["name"],
            price=adapter.get("price"),
            currency=adapter.get("currency"),
            availability=adapter.get("availability"),
            rating=adapter.get("rating"),
            raw_data=dict(adapter),
            content_hash=adapter["content_hash"],
        )
        self.db.add(row)
        self.db.commit()
        return item
