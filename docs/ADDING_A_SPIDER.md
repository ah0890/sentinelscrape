# Adding a Spider

A runbook for adding a fourth spider to SentinelScrape, using the existing three
(`books_spider`, `quotes_spider`, `mock_ecommerce_spider`) as reference implementations.

## 1. Confirm the target is in scope

SentinelScrape only scrapes sandbox/practice sites and infrastructure you control — see
`BUILD_PLAN.md` Section 1. Don't add a real, non-sandbox site without separately confirming
that's an intentional scope change; the existing three targets
(books.toscrape.com, quotes.toscrape.com, the local mock shop) were chosen specifically because
they're built for scraping practice or are ours to run.

## 2. Write the spider

Create `scraper/sentinelscrape_spiders/spiders/<name>_spider.py`. Look at `books_spider.py` for
the simplest shape: a `name`, `allowed_domains`, `start_urls`, and a `parse()` method that yields
`ScrapedItem`s and follows pagination via `response.follow(...)`.

Every field on `sentinelscrape_spiders/items.py::ScrapedItem` is available but not all are
required — `price`/`currency`/`rating`/`availability` can be `None` if the source doesn't have
them (see `quotes_spider.py`, which scrapes quotes, not products). What's required by
`ValidationPipeline`: `name`, `source_url`, `spider_name`, `content_hash`.

Build `content_hash` with the shared helper:

```python
from sentinelscrape_spiders.utils import content_hash, utcnow_iso

item["content_hash"] = content_hash(item["name"], item["price"], item["source_url"])
item["scraped_at"] = utcnow_iso()
```

**If the target's markup might change under you** (like the mock shop's `?variant=alt`), follow
`mock_ecommerce_spider.py`'s pattern: define `PRIMARY_SELECTORS` / `FALLBACK_SELECTORS` dicts
(see `scraper/sentinelscrape_spiders/selectors/fallback_config.py`), try the primary selector,
fall back and log + `self.crawler.stats.inc_value("fallback_used_count")` on a miss. This is what
powers the dashboard's drift-warning indicator — skipping it means a redesign will silently zero
out your item count instead of raising a flag.

## 3. Register the spider config row

Add an entry to `SPIDER_CONFIGS` in `api/seed.py` so the seed script creates a `spiders` row for
it (name, target_url, description). This isn't strictly required — `StatsReportingExtension`
auto-registers any spider by name on its first real run — but seeding it means the dashboard shows
it (with a real description) before you've ever run it.

## 4. Add a fixture and a test

Capture a real HTML page from the target and save it to `tests/fixtures/<name>.html` (a one-time
`curl` is fine — see `tests/fixtures/` for the existing ones). Then add a test to
`tests/test_spiders.py` following the pattern of `TestBooksSpider`:

```python
class TestYourSpider:
    def test_parses_listing_page(self, fixture_response):
        response = fixture_response("your_fixture.html", "https://example.com/page")
        spider = make_spider(YourSpider)
        items = only_items(spider.parse(response))

        assert len(items) == <expected count>
        first = items[0]
        assert first["name"]
        assert first["source_url"]
        # ... assert whatever fields this source actually has
```

If the spider has fallback-selector logic, add a second test that feeds it the "redesigned"
fixture and asserts both correct extraction **and** that
`spider.crawler.stats.get_value("fallback_used_count")` incremented — see
`test_alt_variant_extracts_all_fields_via_fallback_selectors` for the exact pattern.

## 5. Run it for real

```bash
cd scraper
scrapy crawl <name>_spider
```

Check the log for unexpected `DropItem`s or fallback warnings, then confirm the data landed:

```bash
curl "http://localhost:8000/api/items?spider_id=<id>"
```

## 6. Run the test suite

```bash
pytest
```

Should still be zero live network calls — your new test replays the fixture, it doesn't hit the
target site.
