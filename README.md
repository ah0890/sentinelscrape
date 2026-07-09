# SentinelScrape

A resilient, anti-bot-aware web scraping platform built with **Scrapy**, **FastAPI**, and
**React**. It scrapes three sandbox targets (two public practice sites plus a local mock shop),
validates and quarantines bad data instead of silently dropping it, detects when a site's markup
has drifted out from under its selectors, and surfaces all of it on a production-style monitoring
dashboard.

## Architecture

```text
                         ┌─────────────────────┐
                         │   React Dashboard    │
                         │  (Vite, port 5173)   │
                         └──────────┬───────────┘
                                    │ HTTP (fetch)
                                    ▼
┌───────────────┐         ┌─────────────────────┐         ┌────────────────┐
│  books.toscrape│◄───────┤                     │         │                │
│  quotes.toscrape◄───────┤   Scrapy spiders    │────────►│   PostgreSQL   │
│  mock_shop:5000◄───────┤ (on-demand, via      │  writes │ spiders        │
└───────────────┘         │  Validation/Dedup/  │         │ spider_runs    │
                          │  Postgres pipelines) │         │ items          │
                          └─────────────────────┘         │ quarantine_items│
                                    ▲                       └───────┬────────┘
                     subprocess.Popen                                │ reads
                                    │                                ▼
                          ┌─────────────────────┐         ┌────────────────┐
                          │    FastAPI (api)     │◄────────┤  api/routers   │
                          │     port 8000        │         │  api/schemas   │
                          └─────────────────────┘         └────────────────┘
```

**Data flow:** a spider run (triggered by `scrapy crawl <name>` or via the dashboard's "Run Now"
button, which shells out to the same command) scrapes a target, and each item passes through
three pipelines in order — `ValidationPipeline` → `DeduplicationPipeline` → `PostgresPipeline`.
A Scrapy extension (`StatsReportingExtension`) opens a `spider_runs` row when the crawl starts and
finalizes it (status, item counts, fallback-selector count) when it ends. The FastAPI backend
reads that same schema to serve the dashboard.

## Tech stack

| Layer             | Choice                                                              |
| ------------------ | -------------------------------------------------------------------- |
| Scraping          | Scrapy 2.17, with UA-rotation/backoff middlewares and AutoThrottle  |
| Mock target site  | Flask                                                               |
| API               | FastAPI + Pydantic v2                                               |
| Database          | PostgreSQL + SQLAlchemy 2.0 + Alembic                               |
| Dashboard         | React + Vite + Tailwind + Recharts                                  |
| Testing           | pytest, fixture-based (zero live network calls)                    |
| CI                | GitHub Actions: ruff → black --check → pytest → docker build        |

## Setup

### Prerequisites

- Docker + Docker Compose
- Python 3.12+ and Node 20+ (only needed if you want to run the dashboard or spiders outside
  Docker)

### Quickstart (Docker)

```bash
cp .env.example .env
docker compose -f docker/docker-compose.yml up --build
```

This brings up **postgres**, **api** (runs `alembic upgrade head` automatically on startup), and
**mock_shop**. Then, in a second terminal, seed some demo data:

```bash
docker compose -f docker/docker-compose.yml run --rm api python api/seed.py
```

- API: <http://localhost:8000/api/health>, docs at <http://localhost:8000/docs>
- Mock shop: <http://localhost:5000/> (and <http://localhost:5000/?variant=alt>)

Run a spider on demand:

```bash
docker compose -f docker/docker-compose.yml run --rm scraper scrapy crawl mock_ecommerce_spider
docker compose -f docker/docker-compose.yml run --rm scraper scrapy crawl books_spider
docker compose -f docker/docker-compose.yml run --rm scraper scrapy crawl quotes_spider
```

The dashboard isn't containerized (it's a dev-mode Vite app, not something you'd deploy as-is) —
run it separately:

```bash
cd dashboard
npm install
VITE_API_BASE_URL=http://localhost:8000/api npm run dev
```

Then open <http://localhost:5173>.

### Local (non-Docker) dev

```bash
python -m venv .venv && source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
cp .env.example .env  # point DATABASE_URL at a Postgres instance you have running
make migrate
make seed
uvicorn api.main:app --reload
```

Spiders run from `scraper/`:

```bash
cd scraper
scrapy crawl mock_ecommerce_spider   # needs mock_shop/app.py running locally first
scrapy crawl books_spider            # hits the live books.toscrape.com sandbox
scrapy crawl quotes_spider           # hits the live quotes.toscrape.com sandbox
```

### Tests

```bash
pytest
```

27 tests, zero live network calls — spider tests replay saved HTML fixtures
(`tests/fixtures/`), API tests run against an isolated SQLite DB.

## Design decisions

**Why fallback selectors instead of just fixing the spider when a site changes?**
Site redesigns are a when-not-if problem for any scraper running in production. Rather than
letting a markup change turn into silent zero-item runs (or a 2am page), the mock shop spider
tries a primary CSS selector first and falls back to a secondary one if the primary comes up
empty — logging a warning and incrementing a `fallback_used_count` stat every time it does. The
dashboard's "drift warning" flag (`fallback_selector_used_count` > 10% of items on a run) turns
that stat into something a human would actually notice, instead of it sitting quietly in a log
file. It's a stopgap, not a permanent fix — the point is buying time to update the selectors
before the spider goes fully dark.

**Why a quarantine table instead of just dropping invalid items?**
An item that fails validation (missing a required field, a negative price, an out-of-range
rating) is *evidence* that something's off — either with the scraper's extraction logic or with
the source data. Silently calling `DropItem` and moving on throws that evidence away. Instead,
`ValidationPipeline` writes the raw item plus its validation errors to `quarantine_items` *before*
raising `DropItem`, so nothing scraped is unaccounted for: it's either a valid `items` row or a
`quarantine_items` row with a reason attached, visible on the dashboard's Quarantine page.

**Why fixture-based testing instead of hitting live sites in tests?**
Tests that depend on a third-party site's uptime and current HTML are flaky by construction —
they fail when the network hiccups or when the site changes something unrelated to what you're
testing. Saved HTML fixtures (captured once from books.toscrape.com, quotes.toscrape.com, and
the mock shop's default/alt variants) make spider tests fast, deterministic, and runnable in CI
with zero network access. The mock shop's `?variant=alt` fixture is what makes the fallback-selector
test possible at all — it's a controlled way to prove the fallback logic actually engages, not just
that it *would* if it needed to.

## Project structure

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for a deeper walkthrough, and
[docs/ADDING_A_SPIDER.md](docs/ADDING_A_SPIDER.md) for a runbook on adding a new spider.

```text
sentinelscrape/
├── mock_shop/       # Flask app — the local scrape target
├── scraper/         # Scrapy project: spiders, middlewares, pipelines
├── api/             # FastAPI backend + SQLAlchemy models + Alembic migrations
├── dashboard/       # React + Vite + Tailwind monitoring UI
├── tests/           # pytest suite + HTML fixtures
├── docker/          # Dockerfiles + docker-compose.yml
└── docs/            # Architecture + runbooks
```

## API

Full interactive docs at `/docs` once the API is running. Summary:

```text
GET  /api/spiders
GET  /api/spiders/{id}
POST /api/spiders/{id}/run
GET  /api/spiders/{id}/runs
GET  /api/runs/{run_id}
GET  /api/items?spider_id=&search=&page=&page_size=
GET  /api/quarantine?spider_id=
GET  /api/stats/overview
GET  /api/health
```
