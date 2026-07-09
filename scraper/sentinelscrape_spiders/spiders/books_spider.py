"""Spider for books.toscrape.com — a full pagination crawl of the catalogue.

All fields needed (title, price, rating, availability) are present directly
on the listing page, so the spider never follows into book detail pages —
that halves the request count versus scraping category + detail pages.
"""

from __future__ import annotations

from typing import Any

import scrapy

from sentinelscrape_spiders.items import ScrapedItem
from sentinelscrape_spiders.utils import content_hash, utcnow_iso

RATING_WORDS = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}


class BooksSpider(scrapy.Spider):
    name = "books_spider"
    allowed_domains = ["books.toscrape.com"]
    start_urls = ["https://books.toscrape.com/catalogue/page-1.html"]

    def parse(self, response: scrapy.http.Response, **kwargs: Any):
        for book in response.css("article.product_pod"):
            yield self.parse_book(book, response)

        next_page = response.css("li.next a::attr(href)").get()
        if next_page:
            yield response.follow(next_page, callback=self.parse)

    def parse_book(self, book: scrapy.Selector, response: scrapy.http.Response) -> ScrapedItem:
        name = book.css("h3 a::attr(title)").get(default="").strip()
        raw_price = book.css("p.price_color::text").get(default="")
        price = self._parse_price(raw_price)
        rating_class = book.css("p.star-rating::attr(class)").get(default="")
        rating = self._parse_rating(rating_class)
        availability = book.css("p.instock.availability::text").getall()
        availability_text = " ".join(a.strip() for a in availability if a.strip())
        relative_url = book.css("h3 a::attr(href)").get(default="")

        item = ScrapedItem()
        item["name"] = name
        item["price"] = price
        item["currency"] = "GBP" if price is not None else None
        item["availability"] = availability_text or None
        item["rating"] = rating
        item["source_url"] = response.urljoin(relative_url)
        item["category"] = None
        item["spider_name"] = self.name
        item["content_hash"] = content_hash(name, price, item["source_url"])
        item["scraped_at"] = utcnow_iso()
        return item

    @staticmethod
    def _parse_price(raw_price: str) -> float | None:
        digits = "".join(ch for ch in raw_price if ch.isdigit() or ch == ".")
        try:
            return float(digits) if digits else None
        except ValueError:
            return None

    @staticmethod
    def _parse_rating(rating_class: str) -> float | None:
        for word, value in RATING_WORDS.items():
            if word in rating_class.split():
                return float(value)
        return None
