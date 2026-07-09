"""Spider for the local mock shop, demonstrating fallback-selector resilience.

For each of `name`, `price`, `rating`, `availability`, the spider tries the
current ("primary") CSS selector first. If a product card doesn't match it —
e.g. because the site was redesigned and now uses `?variant=alt` markup — it
falls back to the alternate selector instead of dropping the field. Every
fallback is logged and counted via a custom Scrapy stat
(`fallback_used_count`) so a spike in fallbacks after a deploy is visible in
`spider_runs.fallback_selector_used_count` without the spider crashing.
"""

from __future__ import annotations

import os
import re
from typing import Any

import scrapy

from sentinelscrape_spiders.items import ScrapedItem
from sentinelscrape_spiders.selectors.fallback_config import (
    CONTAINER_SELECTOR,
    FALLBACK_SELECTORS,
    PRIMARY_SELECTORS,
)
from sentinelscrape_spiders.utils import content_hash, utcnow_iso

BADGE_RE = re.compile(r"badge-([a-z_]+)")


class MockEcommerceSpider(scrapy.Spider):
    name = "mock_ecommerce_spider"

    async def start(self):
        base_url = os.getenv("MOCK_SHOP_BASE_URL", "http://localhost:5000")
        yield scrapy.Request(base_url, callback=self.parse)

    def parse(self, response: scrapy.http.Response, **kwargs: Any):
        for card in response.css(CONTAINER_SELECTOR):
            item = self.parse_card(card, response)
            if item is not None:
                yield item

    def parse_card(
        self, card: scrapy.Selector, response: scrapy.http.Response
    ) -> ScrapedItem | None:
        name, _ = self.extract_field(card, "name")
        if not name:
            self.logger.warning("Skipping product card with no name on %s", response.url)
            return None

        raw_price, _ = self.extract_field(card, "price")
        price = self._parse_price(raw_price)

        raw_rating, _ = self.extract_field(card, "rating")
        rating = self._parse_rating(raw_rating)

        availability = self._extract_availability(card)

        category = card.css(".product-category::text").get(default="").strip() or None
        relative_url = card.css("a::attr(href)").get(default="")
        source_url = response.urljoin(relative_url) if relative_url else response.url

        item = ScrapedItem()
        item["name"] = name.strip()
        item["price"] = price
        item["currency"] = "USD" if price is not None else None
        item["availability"] = availability
        item["rating"] = rating
        item["source_url"] = source_url
        item["category"] = category
        item["spider_name"] = self.name
        item["content_hash"] = content_hash(item["name"], price, source_url)
        item["scraped_at"] = utcnow_iso()
        return item

    def extract_field(self, card: scrapy.Selector, field: str) -> tuple[str | None, bool]:
        """Try the primary selector, then the fallback. Returns (value, used_fallback)."""
        primary = PRIMARY_SELECTORS[field]
        value = card.css(f"{primary}::text").get()
        if value is not None:
            return value, False

        fallback = FALLBACK_SELECTORS[field]
        value = card.css(f"{fallback}::text").get()
        if value is not None:
            self.logger.warning(
                "Fallback selector used for field '%s': '%s' not found, used '%s' instead",
                field,
                primary,
                fallback,
            )
            self.crawler.stats.inc_value("fallback_used_count")
            return value, True

        return None, False

    def _extract_availability(self, card: scrapy.Selector) -> str | None:
        primary = PRIMARY_SELECTORS["availability"]
        class_attr = card.css(f"{primary}::attr(class)").get()
        used_fallback = False
        if class_attr is None:
            fallback = FALLBACK_SELECTORS["availability"]
            class_attr = card.css(f"{fallback}::attr(class)").get()
            used_fallback = True

        if class_attr is None:
            return None

        if used_fallback:
            self.logger.warning(
                "Fallback selector used for field 'availability': '%s' not found, used '%s' instead",
                primary,
                FALLBACK_SELECTORS["availability"],
            )
            self.crawler.stats.inc_value("fallback_used_count")

        match = BADGE_RE.search(class_attr)
        return match.group(1) if match else None

    @staticmethod
    def _parse_price(raw_price: str | None) -> float | None:
        if not raw_price:
            return None
        digits = "".join(ch for ch in raw_price if ch.isdigit() or ch == ".")
        try:
            return float(digits) if digits else None
        except ValueError:
            return None

    @staticmethod
    def _parse_rating(raw_rating: str | None) -> float | None:
        if not raw_rating:
            return None
        match = re.search(r"[\d.]+", raw_rating)
        return float(match.group()) if match else None
