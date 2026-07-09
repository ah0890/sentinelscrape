"""Spider extraction tests against saved HTML fixtures — zero live network calls.

The fixtures were captured once from the real sandbox sites (see
tests/fixtures/) and are replayed here via scrapy.http.HtmlResponse.
"""

from __future__ import annotations

from scrapy import Request
from scrapy.utils.test import get_crawler
from sentinelscrape_spiders.spiders.books_spider import BooksSpider
from sentinelscrape_spiders.spiders.mock_ecommerce_spider import MockEcommerceSpider
from sentinelscrape_spiders.spiders.quotes_spider import QuotesSpider


def make_spider(spider_cls):
    crawler = get_crawler(spider_cls)
    return spider_cls.from_crawler(crawler)


def only_items(results):
    return [r for r in results if not isinstance(r, Request)]


class TestBooksSpider:
    def test_parses_listing_page(self, fixture_response):
        response = fixture_response(
            "books_page1.html", "https://books.toscrape.com/catalogue/page-1.html"
        )
        spider = make_spider(BooksSpider)

        items = only_items(spider.parse(response))

        assert len(items) == 20
        first = items[0]
        assert first["name"]
        assert first["price"] > 0
        assert first["currency"] == "GBP"
        assert first["rating"] in (1.0, 2.0, 3.0, 4.0, 5.0)
        assert "stock" in first["availability"].lower()
        assert first["source_url"].startswith("https://books.toscrape.com/catalogue/")
        assert first["spider_name"] == "books_spider"
        assert first["content_hash"]


class TestQuotesSpider:
    def test_parses_listing_page(self, fixture_response):
        response = fixture_response("quotes_page1.html", "https://quotes.toscrape.com/page/1/")
        spider = make_spider(QuotesSpider)

        items = only_items(spider.parse(response))

        assert len(items) == 10
        first = items[0]
        assert first["name"]
        assert first["price"] is None
        assert first["currency"] is None
        assert first["category"]  # author
        assert first["spider_name"] == "quotes_spider"
        assert first["content_hash"]


class TestMockEcommerceSpider:
    def test_default_variant_extracts_all_fields_without_fallback(self, fixture_response):
        response = fixture_response("mock_shop_default.html", "http://localhost:5000/")
        spider = make_spider(MockEcommerceSpider)

        items = only_items(spider.parse(response))

        assert len(items) == 50
        for item in items:
            assert item["name"]
            assert item["price"] > 0
            assert item["currency"] == "USD"
            assert item["availability"] in ("in_stock", "limited_stock", "out_of_stock")
            assert 1 <= item["rating"] <= 5

        assert spider.crawler.stats.get_value("fallback_used_count") is None

    def test_alt_variant_extracts_all_fields_via_fallback_selectors(self, fixture_response):
        """The explicit fallback test: feed the redesigned markup and confirm

        extraction still succeeds AND fallback_used_count is incremented once
        per field per item (name, price, rating, availability = 4 fields).
        """
        response = fixture_response("mock_shop_alt.html", "http://localhost:5000/?variant=alt")
        spider = make_spider(MockEcommerceSpider)

        items = only_items(spider.parse(response))

        assert len(items) == 50
        for item in items:
            assert item["name"]
            assert item["price"] > 0
            assert item["currency"] == "USD"
            assert item["availability"] in ("in_stock", "limited_stock", "out_of_stock")
            assert 1 <= item["rating"] <= 5

        fallback_count = spider.crawler.stats.get_value("fallback_used_count")
        assert fallback_count == 50 * 4
