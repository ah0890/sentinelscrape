"""Scrapy Item definition shared by all three spiders.

A single broad schema is used across spiders (rather than one Item subclass
per site) so the pipelines and the `items` table stay uniform. Fields that
don't apply to a given source (e.g. `price` for a quote) are simply left
`None`.
"""

from __future__ import annotations

import scrapy


class ScrapedItem(scrapy.Item):
    name = scrapy.Field()
    price = scrapy.Field()
    currency = scrapy.Field()
    availability = scrapy.Field()
    rating = scrapy.Field()
    source_url = scrapy.Field()
    category = scrapy.Field()
    spider_name = scrapy.Field()
    content_hash = scrapy.Field()
    scraped_at = scrapy.Field()
