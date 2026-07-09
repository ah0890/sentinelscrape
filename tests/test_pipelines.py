"""Pipeline tests — validation quarantines bad items, dedup skips repeats.

Pipelines are exercised directly (not through the full Scrapy engine) against
an isolated SQLite DB, with a fake crawler/spider double standing in for the
real ones.
"""

from __future__ import annotations

import logging

import pytest
import sentinelscrape_spiders.pipelines as pipelines_module
from scrapy.exceptions import DropItem
from sentinelscrape_spiders.items import ScrapedItem
from sentinelscrape_spiders.pipelines import DeduplicationPipeline, ValidationPipeline


class FakeStats:
    def __init__(self):
        self.values: dict[str, int] = {}

    def inc_value(self, key, count=1):
        self.values[key] = self.values.get(key, 0) + count


class FakeSpider:
    def __init__(self, spider_id, run_id):
        self.current_spider_id = spider_id
        self.current_run_id = run_id
        self.logger = logging.getLogger("test_spider")


class FakeCrawler:
    def __init__(self, spider):
        self.spider = spider
        self.stats = FakeStats()


def make_item(**overrides) -> ScrapedItem:
    item = ScrapedItem()
    defaults = {
        "name": "Test Widget",
        "price": 19.99,
        "currency": "USD",
        "availability": "in_stock",
        "rating": 4.0,
        "source_url": "https://example.invalid/widget",
        "category": "Widgets",
        "spider_name": "test_spider",
        "content_hash": "hash-default",
        "scraped_at": "2026-01-01T00:00:00+00:00",
    }
    defaults.update(overrides)
    for key, value in defaults.items():
        item[key] = value
    return item


@pytest.fixture
def patched_db(test_sessionmaker, monkeypatch):
    monkeypatch.setattr(pipelines_module, "SessionLocal", test_sessionmaker)
    return test_sessionmaker


class TestValidationPipeline:
    def test_valid_item_passes_through(self, patched_db, seeded_spider_run):
        spider_id, run_id = seeded_spider_run
        crawler = FakeCrawler(FakeSpider(spider_id, run_id))
        pipeline = ValidationPipeline(crawler)
        pipeline.open_spider()

        item = make_item(content_hash="hash-1")
        result = pipeline.process_item(item)

        assert result is item
        pipeline.close_spider()

    def test_missing_required_field_is_quarantined_and_dropped(self, patched_db, seeded_spider_run):
        from api.models import QuarantineItem

        spider_id, run_id = seeded_spider_run
        crawler = FakeCrawler(FakeSpider(spider_id, run_id))
        pipeline = ValidationPipeline(crawler)
        pipeline.open_spider()

        item = make_item(name="", content_hash="hash-2")
        with pytest.raises(DropItem):
            pipeline.process_item(item)
        pipeline.close_spider()

        session = patched_db()
        try:
            rows = session.query(QuarantineItem).all()
            assert len(rows) == 1
            assert any("name" in err for err in rows[0].validation_errors)
        finally:
            session.close()

        assert crawler.stats.values.get("items_invalid_count") == 1

    def test_negative_price_is_quarantined(self, patched_db, seeded_spider_run):
        from api.models import QuarantineItem

        spider_id, run_id = seeded_spider_run
        crawler = FakeCrawler(FakeSpider(spider_id, run_id))
        pipeline = ValidationPipeline(crawler)
        pipeline.open_spider()

        item = make_item(price=-5.0, content_hash="hash-3")
        with pytest.raises(DropItem):
            pipeline.process_item(item)
        pipeline.close_spider()

        session = patched_db()
        try:
            rows = session.query(QuarantineItem).all()
            assert len(rows) == 1
            assert any("price" in err for err in rows[0].validation_errors)
        finally:
            session.close()

    def test_out_of_range_rating_is_quarantined(self, patched_db, seeded_spider_run):
        from api.models import QuarantineItem

        spider_id, run_id = seeded_spider_run
        crawler = FakeCrawler(FakeSpider(spider_id, run_id))
        pipeline = ValidationPipeline(crawler)
        pipeline.open_spider()

        item = make_item(rating=7.0, content_hash="hash-4")
        with pytest.raises(DropItem):
            pipeline.process_item(item)
        pipeline.close_spider()

        session = patched_db()
        try:
            rows = session.query(QuarantineItem).all()
            assert len(rows) == 1
            assert any("rating" in err for err in rows[0].validation_errors)
        finally:
            session.close()

    def test_missing_price_and_rating_is_valid_for_quotes_style_items(
        self, patched_db, seeded_spider_run
    ):
        spider_id, run_id = seeded_spider_run
        crawler = FakeCrawler(FakeSpider(spider_id, run_id))
        pipeline = ValidationPipeline(crawler)
        pipeline.open_spider()

        item = make_item(price=None, currency=None, rating=None, content_hash="hash-5")
        result = pipeline.process_item(item)

        assert result is item
        pipeline.close_spider()


class TestDeduplicationPipeline:
    def test_new_item_passes_and_is_remembered(self, patched_db, seeded_spider_run):
        spider_id, run_id = seeded_spider_run
        crawler = FakeCrawler(FakeSpider(spider_id, run_id))
        pipeline = DeduplicationPipeline(crawler)
        pipeline.open_spider()

        item = make_item(content_hash="unique-hash")
        result = pipeline.process_item(item)

        assert result is item
        pipeline.close_spider()

    def test_duplicate_from_earlier_run_is_dropped(
        self, patched_db, seeded_spider_run, test_sessionmaker
    ):
        from api.models import Item

        spider_id, run_id = seeded_spider_run
        session = test_sessionmaker()
        try:
            session.add(
                Item(
                    spider_id=spider_id,
                    run_id=run_id,
                    source_url="https://example.invalid/existing",
                    name="Existing Item",
                    raw_data={},
                    content_hash="already-seen",
                )
            )
            session.commit()
        finally:
            session.close()

        crawler = FakeCrawler(FakeSpider(spider_id, run_id))
        pipeline = DeduplicationPipeline(crawler)
        pipeline.open_spider()

        item = make_item(content_hash="already-seen")
        with pytest.raises(DropItem):
            pipeline.process_item(item)
        pipeline.close_spider()

    def test_duplicate_within_same_run_is_dropped(self, patched_db, seeded_spider_run):
        spider_id, run_id = seeded_spider_run
        crawler = FakeCrawler(FakeSpider(spider_id, run_id))
        pipeline = DeduplicationPipeline(crawler)
        pipeline.open_spider()

        first = make_item(content_hash="repeat-hash")
        second = make_item(content_hash="repeat-hash")

        assert pipeline.process_item(first) is first
        with pytest.raises(DropItem):
            pipeline.process_item(second)
        pipeline.close_spider()
