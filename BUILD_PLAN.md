# SentinelScrape — Claude Code Build Plan

> **How to use this file:** Open an empty folder named `sentinelscrape` in VS Code, place this
> file at the project root, start Claude Code in the integrated terminal, and say:
> `Read BUILD_PLAN.md and execute it phase by phase. Stop after each phase and show me what
> was built before continuing to the next.`
>
> Building in phases (rather than one giant generation) keeps output quality high and lets you
> review/course-correct as you go — which also mirrors how a real project gets built, useful for
> interview talking points about your workflow.

---

## 0. Project Identity

- **Project name:** SentinelScrape
- **One-line pitch:** A resilient, anti-bot-aware web scraping platform with fallback-selector
  resilience, data validation/quarantine pipelines, and a monitoring dashboard.
- **GitHub repo name:** `sentinelscrape`
- **GitHub description:** Resilient, anti-bot-aware web scraping platform built with Scrapy,
  FastAPI, and React. Features fallback-selector resilience, data validation/quarantine
  pipelines, spider drift detection, and a production-style monitoring dashboard.

---

## 1. Non-Negotiable Constraints (read first)

1. **Legal/ethical scope:** Only scrape `books.toscrape.com`, `quotes.toscrape.com` (both
   explicitly built for scraping practice), and a **local mock e-commerce site** that you also
   build. Never add real, non-sandbox target sites.
2. **No live network calls in tests or CI.** All spider tests run against saved HTML fixtures.
3. **No hardcoded secrets.** Everything configurable via `.env` / `.env.example`.
4. **Must run end-to-end via `docker compose up` plus one seed command**, in under 10 minutes,
   on a machine that has never seen this repo before.
5. **Code must look interview-defensible:** type hints, docstrings explaining *why* (not just
   what), consistent formatting, no bare `except`, no silent failures except the intentional
   quarantine pattern.

---

## 2. Execution Phases

Work through these phases **in order**. After each phase, run a quick self-check (listed under
each phase) before moving on. If a decision requires my input, stop and ask rather than guessing.

### Phase 1 — Scaffolding & Repo Setup
- Create the full folder structure (see Section 3 below) with placeholder files.
- Initialize git, add a sensible `.gitignore` (Python, Node, Docker, .env, __pycache__, etc).
- Create `.env.example` with every environment variable the project will need
  (DB connection string, API port, dashboard API base URL, etc).
- Create `requirements.txt` (Python) and `dashboard/package.json` (Node/React/Vite/Tailwind).
- **Self-check:** folder tree matches Section 3; `.env.example` has no real secrets.

### Phase 2 — Mock E-Commerce Site (scrape target)
- Build `mock_shop/` as a small Flask (or FastAPI) app.
- Seed ~50 products (electronics: headphones, monitors, keyboards, laptops, webcams, etc.)
  into a local JSON or SQLite file with realistic names, USD prices, ratings 1–5, and
  availability status.
- Build a listing page + product detail pages using CSS classes: `.product-name`,
  `.product-price`, `.product-rating`, `.product-availability`.
- Add a `?variant=alt` query param that renders **identical data** with **different class
  names** (`.item-title`, `.item-cost`, `.item-stars`, `.item-stock`) to simulate a site
  redesign — this is the fixture the fallback-selector logic will be tested against.
- **Self-check:** visiting `/` and `/?variant=alt` shows the same data with different markup.

### Phase 3 — Scrapy Scraping Engine
- Create the Scrapy project `sentinelscrape_spiders/` inside `scraper/`.
- Build `items.py` with fields: name, price, currency, availability, rating, source_url,
  category/tags, spider_name, content_hash, scraped_at.
- Build three spiders:
  1. `books_spider.py` — full pagination crawl of books.toscrape.com.
  2. `quotes_spider.py` — full pagination crawl of quotes.toscrape.com.
  3. `mock_ecommerce_spider.py` — scrapes the local mock shop with **primary + fallback
     selector logic**: try `.product-name` first; if absent, try `.item-title`; log a warning
     via `self.logger.warning(...)` whenever a fallback is used; increment a
     `fallback_used_count` custom stat via `self.crawler.stats.inc_value(...)`.
- Build `middlewares.py`:
  - `RotateUserAgentMiddleware` (rotate ~10 realistic UA strings)
  - `RandomDelayMiddleware` (randomized delay, works alongside AutoThrottle)
  - Retry config with exponential backoff for 429/503
  - Docstring on each explaining *why* it exists.
- Build `pipelines.py`:
  1. `ValidationPipeline` — required fields present, price numeric > 0, rating in 1–5 if
     present; invalid items are written to `quarantine_items` **before** raising `DropItem`.
  2. `DeduplicationPipeline` — content hash of (name + price + source_url); skip existing.
  3. `PostgresPipeline` — persist valid items to `items` table.
  - Add a stats-reporting extension that writes a `spider_runs` row on spider close
    (status, items_scraped, items_invalid, fallback_selector_used_count, started_at,
    finished_at, error_message).
- Configure `settings.py`: AutoThrottle on, concurrency limits, retry settings, pipeline
  ordering, DB config from environment variables via `python-dotenv`.
- **Self-check:** run all three spiders locally with `scrapy crawl <name>` and confirm items
  print to console/log without errors.

### Phase 4 — Database Layer
- Define SQLAlchemy models exactly matching the schema in Section 4 below.
- Set up Alembic; generate and apply the initial migration.
- Write `seed.py`:
  - Insert the 3 spider config rows.
  - Generate ~150 realistic items across the 3 spiders using `Faker`, timestamps spread over
    the last 14 days.
  - Generate ~15 `spider_runs` rows with a mix of success/failed/partial statuses; make 2–3
    of them show elevated `fallback_selector_used_count` (>10% of items_scraped) so the
    "drift warning" feature has real-looking data to display.
  - Generate ~8 `quarantine_items` rows with realistic validation error messages.
- Wire seeding into `make seed` and/or a docker-compose init step.
- **Self-check:** after seeding, querying each table returns realistic, non-trivial data.

### Phase 5 — FastAPI Backend
- Implement exactly these endpoints (see Section 5 for full API spec):
  `GET /api/spiders`, `GET /api/spiders/{id}`, `POST /api/spiders/{id}/run`,
  `GET /api/spiders/{id}/runs`, `GET /api/runs/{run_id}`, `GET /api/items`,
  `GET /api/quarantine`, `GET /api/stats/overview`, `GET /api/health`.
- Use Pydantic schemas for validation, correct HTTP status codes, pagination metadata
  (`total`, `page`, `page_size`) on list endpoints.
- `POST /api/spiders/{id}/run` triggers the spider via subprocess (`scrapy crawl <name>`)
  — acceptable for portfolio scope; note in code comments that Celery would replace this
  at production scale.
- Enable CORS for the dashboard origin.
- Fill in OpenAPI route summaries/descriptions — interviewers may open `/docs` directly.
- **Self-check:** `/docs` loads; every endpoint returns correct data against seeded DB.

### Phase 6 — React Dashboard
- Scaffold with React + Vite + Tailwind.
- Build 5 pages (see Section 6 for detailed UI spec):
  1. Overview — summary cards + recent runs table
  2. Spiders — table with status badges + "Run Now" button
  3. Spider detail — run history chart (recharts) + expandable run errors
  4. Items browser — searchable/filterable/paginated table + CSV export
  5. Quarantine — table of invalid items with validation errors highlighted
- Aesthetic: dark-mode-capable, Grafana/Linear-style dashboard — intentional limited color
  palette, subtle borders over heavy shadows, monospace for logs/errors, clean sans-serif for
  UI labels. Fully responsive to tablet width.
- **Self-check:** `npm run dev` renders all 5 pages correctly against the running API.

### Phase 7 — Testing
- Save real HTML fixtures into `tests/fixtures/` from: books.toscrape.com, quotes.toscrape.com,
  mock shop default view, mock shop `?variant=alt` view.
- Spider tests: load fixtures via `scrapy.http.HtmlResponse`, assert correct extraction.
- **Explicit fallback test:** feed the `variant=alt` fixture into `mock_ecommerce_spider`,
  assert correct data extraction AND that `fallback_used_count` incremented.
- Pipeline tests: validation rejects bad items into quarantine; dedup skips repeats.
- API tests: `TestClient` against a test DB, covering happy paths, pagination, empty results,
  404s.
- **Self-check:** `pytest` passes fully with zero live network calls.

### Phase 8 — Docker & CI
- `docker-compose.yml`: `postgres`, `api`, `mock_shop`, and an on-demand `scraper` service
  (`docker compose run scraper scrapy crawl books_spider`).
- Separate `Dockerfile.api` and `Dockerfile.scraper`.
- `.github/workflows/ci.yml`: install deps → lint (ruff) → pytest → build Docker images.
  No live network calls during CI.
- **Self-check:** `docker compose up` brings up postgres + api + mock_shop cleanly from a
  fresh clone.

### Phase 9 — Documentation
- `README.md`: overview, ASCII architecture diagram, setup instructions, tech stack, and a
  **"Design Decisions"** section explaining *why* fallback selectors, the quarantine table,
  and fixture-based testing were chosen (this is the section interviewers actually read).
- `docs/ARCHITECTURE.md`: deeper architecture + data flow.
- `docs/ADDING_A_SPIDER.md`: step-by-step runbook for adding a new spider (mirrors the
  "train other teams" responsibility in the real job description).
- **Self-check:** a stranger cloning the repo could get it running using only the README.

---

## 3. Folder Structure

```
sentinelscrape/
├── mock_shop/
│   ├── app.py
│   ├── data/products.json
│   └── templates/
├── scraper/
│   ├── scrapy.cfg
│   └── sentinelscrape_spiders/
│       ├── spiders/
│       │   ├── books_spider.py
│       │   ├── quotes_spider.py
│       │   └── mock_ecommerce_spider.py
│       ├── items.py
│       ├── middlewares.py
│       ├── pipelines.py
│       ├── settings.py
│       └── selectors/fallback_config.py
├── api/
│   ├── main.py
│   ├── models.py
│   ├── schemas.py
│   ├── database.py
│   ├── seed.py
│   ├── routers/
│   │   ├── spiders.py
│   │   ├── items.py
│   │   └── stats.py
│   └── services/scheduler.py
├── dashboard/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   └── App.jsx
│   └── package.json
├── tests/
│   ├── fixtures/*.html
│   ├── test_spiders.py
│   ├── test_pipelines.py
│   └── test_api.py
├── docker/
│   ├── Dockerfile.scraper
│   ├── Dockerfile.api
│   └── docker-compose.yml
├── .github/workflows/ci.yml
├── docs/
│   ├── ARCHITECTURE.md
│   └── ADDING_A_SPIDER.md
├── requirements.txt
├── .env.example
├── BUILD_PLAN.md   (this file)
└── README.md
```

---

## 4. Database Schema

```sql
-- spiders
id (PK), name, target_url, description, is_active, created_at

-- spider_runs
id (PK), spider_id (FK -> spiders.id), started_at, finished_at,
status (running|success|failed|partial), items_scraped, items_invalid,
fallback_selector_used_count, error_message (nullable)

-- items
id (PK), spider_id (FK), run_id (FK), source_url, name, price, currency,
availability, rating, raw_data (JSONB), scraped_at,
content_hash (unique per spider_id)

-- quarantine_items
id (PK), spider_id (FK), run_id (FK), raw_data (JSONB),
validation_errors (JSONB), created_at
```

---

## 5. API Design

```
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

`stats/overview` should return: total items, active spider count, success rate over the last
7 days, and count of runs flagged as "drift warning" (`fallback_selector_used_count` > 10% of
`items_scraped`).

---

## 6. Dashboard Page Specs

1. **Overview** — cards: total items, active spiders, success rate %, drift warnings count;
   recent runs table below.
2. **Spiders** — table: name, status badge, last run time, "Run Now" button (calls
   `POST /api/spiders/{id}/run`, shows loading/success toast).
3. **Spider detail** — recharts line/bar chart of items scraped over time; expandable list of
   recent runs with error details.
4. **Items browser** — search box, spider filter dropdown, paginated table, "Export CSV"
   (client-side generation is fine).
5. **Quarantine** — table of invalid items with validation error reasons visually highlighted
   (e.g., red badge/tag per error type).

---

## 7. Code Quality Bar

- Type hints throughout Python.
- Docstrings explaining *why*, not just *what*, on non-trivial functions/classes.
- `black` + `ruff` config files included and enforced in CI.
- No hardcoded secrets — everything via `.env`/`.env.example`.
- No bare `except:`; no silent failures except the intentional quarantine pattern.
- Organize code as if built incrementally across multiple PRs, even though it's one generation.

---

## 8. Final Deliverable Checklist

- [ ] `docker compose up` brings up postgres + api + mock_shop successfully
- [ ] Seed script populates realistic, non-trivial data
- [ ] All 3 spiders run successfully (2 live sandbox sites + 1 local mock site)
- [ ] Fallback selector logic demonstrably works, proven by a test
- [ ] FastAPI `/docs` loads; all endpoints work against seeded data
- [ ] React dashboard runs and displays seeded data correctly across all 5 pages
- [ ] `pytest` passes with zero live network calls
- [ ] README is complete enough that a stranger could clone and run this in under 10 minutes

---

## 9. Kickoff Instruction (paste this to Claude Code as your first message)

```
Read BUILD_PLAN.md in full. Execute it phase by phase, in the exact order listed in Section 2.
After completing each phase, run its "Self-check" and show me a brief summary of what was built
and the self-check result before moving to the next phase. If any phase requires a decision I
haven't specified (e.g., a library choice not pinned in this doc), pick the most standard,
interview-defensible option, state your choice and reasoning in one sentence, and continue —
don't stop and ask unless it's a genuinely ambiguous business decision. Start with Phase 1 now.
```
