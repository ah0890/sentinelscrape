"""Spider for quotes.toscrape.com — a full pagination crawl.

Quotes don't have a natural price/rating/availability, so those fields are
left `None`. The item schema stays shared across spiders rather than
forking a separate `QuoteItem`, since the pipelines and `items` table are
generic over "a thing a spider found."
"""

from __future__ import annotations

from typing import Any

import scrapy

from sentinelscrape_spiders.items import ScrapedItem
from sentinelscrape_spiders.utils import content_hash, utcnow_iso


class QuotesSpider(scrapy.Spider):
    name = "quotes_spider"
    allowed_domains = ["quotes.toscrape.com"]
    start_urls = ["https://quotes.toscrape.com/page/1/"]

    def parse(self, response: scrapy.http.Response, **kwargs: Any):
        for quote in response.css("div.quote"):
            yield self.parse_quote(quote, response)

        next_page = response.css("li.next a::attr(href)").get()
        if next_page:
            yield response.follow(next_page, callback=self.parse)

    def parse_quote(self, quote: scrapy.Selector, response: scrapy.http.Response) -> ScrapedItem:
        text = quote.css("span.text::text").get(default="").strip()
        author = quote.css("small.author::text").get(default="").strip()

        item = ScrapedItem()
        item["name"] = text
        item["price"] = None
        item["currency"] = None
        item["availability"] = None
        item["rating"] = None
        item["source_url"] = response.url
        item["category"] = author or None
        item["spider_name"] = self.name
        item["content_hash"] = content_hash(text, None, response.url)
        item["scraped_at"] = utcnow_iso()
        return item
