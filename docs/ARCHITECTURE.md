# Architecture

## Components

**`mock_shop/`** — A small Flask app that serves as a controlled, local scrape target. It's a
50-product catalog rendered two ways: the default markup (`.product-name`, `.product-price`,
`.product-rating`, `.product-availability`) and, behind `?variant=alt`, the exact same underlying
data under a different class-naming scheme (`.item-title`, `.item-cost`, `.item-stars`,
`.item-stock`). The `alt` variant exists to simulate a front-end redesign — the same event that,
in production, would break a scraper that only knows one set of selectors.

**`scraper/`** — A Scrapy project with three spiders (`books_spider`, `quotes_spider`,
`mock_ecommerce_spider`), shared middlewares (UA rotation, randomized delay, exponential backoff
on 429/503), and a three-stage item pipeline. `mock_ecommerce_spider` is the one with
fallback-selector logic: for each field, it tries the primary selector, and if that comes back
empty, tries the fallback and logs + counts the substitution.

**`api/`** — FastAPI backend. `api/models.py` and `api/database.py` are the single source of
truth for the schema — both the API process and the Scrapy pipelines import from here (the
pipelines add the repo root to `sys.path` at import time to reach them), so there's exactly one
place that defines what a `Spider`, `SpiderRun`, `Item`, or `QuarantineItem` looks like.

**`dashboard/`** — React + Vite + Tailwind. Talks to the API over plain `fetch` (see
`dashboard/src/api.js`); no server-side rendering, no separate backend-for-frontend.

## Data flow: one spider run, end to end

1. Something triggers a crawl: `scrapy crawl mock_ecommerce_spider` directly, or a `POST
   /api/spiders/{id}/run` which shells out to that same command via `subprocess.Popen`
   (`api/services/scheduler.py`).
2. Scrapy fires the `spider_opened` signal. `StatsReportingExtension`
   (`scraper/sentinelscrape_spiders/extensions.py`) catches it, gets-or-creates the `Spider` row
   by name, inserts a `SpiderRun` row with `status="running"`, and stamps
   `spider.current_spider_id` / `spider.current_run_id` so the pipelines know which run they're
   attached to.
3. The spider's `parse()` method yields `ScrapedItem`s. For `mock_ecommerce_spider`, each field
   extraction tries `PRIMARY_SELECTORS` first, falls back to `FALLBACK_SELECTORS` on a miss, and
   increments the `fallback_used_count` Scrapy stat when it does.
4. Each item flows through three pipelines in order (see `ITEM_PIPELINES` in `settings.py`):
   - **`ValidationPipeline`** (priority 100) — checks required fields, numeric price > 0, rating
     in [1, 5]. On failure, writes a `QuarantineItem` row with the raw data and the specific
     validation errors, then raises `DropItem`.
   - **`DeduplicationPipeline`** (priority 200) — checks the item's content hash
     (`sha256(name|price|source_url)`) against hashes already seen for this spider (loaded lazily
     from the DB on the first item, not in `open_spider` — see the docstring there for why).
     Drops repeats.
   - **`PostgresPipeline`** (priority 300) — persists what's left to the `items` table.
5. When the spider closes, `StatsReportingExtension.spider_closed` reads the final Scrapy stats
   (`item_scraped_count`, `items_invalid_count`, `fallback_used_count`), decides a status
   (`success` / `partial` / `failed` — see the extension's docstring for the exact reason-code
   mapping), and finalizes the `SpiderRun` row.
6. The dashboard polls the FastAPI endpoints, which just query that same schema. The
   `drift_warning` flag on a run (`fallback_selector_used_count / items_scraped > 10%`) is
   computed on read, in `api/schemas.py`, not stored — so the threshold can change without a
   migration.

## Why a subprocess trigger instead of a task queue

`POST /api/spiders/{id}/run` launches `scrapy crawl` as a detached `subprocess.Popen` and returns
immediately (202 Accepted). That's enough for a single-instance portfolio deployment, but it has
real limitations: a run doesn't survive an API restart, there's no retry/backoff at the
orchestration level, and there's no way to rate-limit concurrent crawls. A production deployment
would swap this for a Celery task (or similar) — the API would enqueue a task instead of shelling
out directly, and a worker pool would run crawls independently of the request/response cycle. The
`spider_runs` schema doesn't change either way; only who calls `scrapy crawl` does.

## Why the scraper and API share one `requirements.txt`

The API's run-trigger subprocess (`api/services/scheduler.py`) calls `scrapy crawl` from inside
the API process's own environment — it doesn't dispatch to a separate scraper container. That
only works if Scrapy and its dependencies are installed wherever the API runs, which is why
`requirements.txt` is one file for the whole project rather than split per-service. In Docker,
`Dockerfile.api` and `Dockerfile.scraper` both install the same `requirements.txt` and copy the
whole repo in — see the comments at the top of each Dockerfile.
