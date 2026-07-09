"""Populates the database with realistic demo data.

Re-runnable: existing `spider_runs` / `items` / `quarantine_items` rows are
cleared first (in FK-safe order) so `make seed` and the docker-compose init
step can both call this freely without accumulating duplicates. `spiders`
rows are upserted by name instead of deleted, since real spider runs (via
`scrapy crawl`) may already reference them.
"""

from __future__ import annotations

import json
import random
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from faker import Faker

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from api.database import SessionLocal  # noqa: E402
from api.models import Item, QuarantineItem, Spider, SpiderRun  # noqa: E402

fake = Faker()
Faker.seed(42)
random.seed(42)

SPIDER_CONFIGS = [
    {
        "name": "books_spider",
        "target_url": "https://books.toscrape.com/",
        "description": "Full pagination crawl of books.toscrape.com, a public scraping sandbox.",
    },
    {
        "name": "quotes_spider",
        "target_url": "https://quotes.toscrape.com/",
        "description": "Full pagination crawl of quotes.toscrape.com, a public scraping sandbox.",
    },
    {
        "name": "mock_ecommerce_spider",
        "target_url": "http://localhost:5000/",
        "description": "Scrapes the local mock shop with primary/fallback selector resilience.",
    },
]

RUNS_PER_SPIDER = 5
LOOKBACK_DAYS = 14
QUARANTINE_TOTAL = 8

VALIDATION_ERROR_SAMPLES = [
    "missing required field 'name'",
    "missing required field 'source_url'",
    "price must be numeric and > 0, got -12.5",
    "price must be numeric and > 0, got 0",
    "rating must be between 1 and 5, got 7.0",
    "rating must be between 1 and 5, got 0.0",
    "missing required field 'content_hash'",
]


def content_hash(name: str, price: float | None, source_url: str) -> str:
    import hashlib

    raw = f"{name}|{price}|{source_url}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def upsert_spiders(db) -> dict[str, Spider]:
    spiders: dict[str, Spider] = {}
    for config in SPIDER_CONFIGS:
        spider = db.query(Spider).filter_by(name=config["name"]).first()
        if spider is None:
            spider = Spider(**config, is_active=True)
            db.add(spider)
        else:
            spider.target_url = config["target_url"]
            spider.description = config["description"]
            spider.is_active = True
        spiders[config["name"]] = spider
    db.commit()
    for spider in spiders.values():
        db.refresh(spider)
    return spiders


def clear_run_data(db) -> None:
    db.query(QuarantineItem).delete()
    db.query(Item).delete()
    db.query(SpiderRun).delete()
    db.commit()


def random_timestamp_in_lookback() -> datetime:
    offset = timedelta(
        days=random.uniform(0, LOOKBACK_DAYS),
        hours=random.uniform(0, 23),
        minutes=random.uniform(0, 59),
    )
    return datetime.now(UTC) - offset


def load_mock_products() -> list[dict]:
    path = REPO_ROOT / "mock_shop" / "data" / "products.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def make_book_item(spider_id: int, run_id: int, scraped_at: datetime) -> Item:
    title = fake.sentence(nb_words=4).rstrip(".")
    price = round(random.uniform(10, 60), 2)
    slug = fake.slug()
    source_url = f"https://books.toscrape.com/catalogue/{slug}/index.html"
    return Item(
        spider_id=spider_id,
        run_id=run_id,
        source_url=source_url,
        name=title,
        price=price,
        currency="GBP",
        availability=random.choice(["In stock", "Out of stock"]),
        rating=float(random.randint(1, 5)),
        raw_data={"name": title, "price": price, "source_url": source_url},
        scraped_at=scraped_at,
        content_hash=content_hash(title, price, source_url),
    )


def make_quote_item(spider_id: int, run_id: int, scraped_at: datetime) -> Item:
    text = fake.sentence(nb_words=random.randint(8, 18))
    author = fake.name()
    source_url = f"https://quotes.toscrape.com/page/{random.randint(1, 10)}/"
    return Item(
        spider_id=spider_id,
        run_id=run_id,
        source_url=source_url,
        name=text,
        price=None,
        currency=None,
        availability=None,
        rating=None,
        raw_data={"name": text, "category": author, "source_url": source_url},
        scraped_at=scraped_at,
        content_hash=content_hash(text, None, source_url),
    )


def make_mock_item(spider_id: int, run_id: int, scraped_at: datetime, product: dict) -> Item:
    source_url = f"http://localhost:5000/product/{product['id']}"
    price = product["price"] * random.uniform(0.97, 1.03)
    price = round(price, 2)
    return Item(
        spider_id=spider_id,
        run_id=run_id,
        source_url=source_url,
        name=product["name"],
        price=price,
        currency=product["currency"],
        availability=product["availability"],
        rating=product["rating"],
        raw_data={**product, "price": price, "source_url": source_url},
        scraped_at=scraped_at,
        content_hash=content_hash(product["name"], price, source_url),
    )


def make_quarantine_item(spider_id: int, run_id: int, spider_name: str) -> QuarantineItem:
    num_errors = random.randint(1, 2)
    errors = random.sample(VALIDATION_ERROR_SAMPLES, num_errors)
    raw = {
        "name": fake.word() if "missing required field 'name'" in errors else fake.sentence(),
        "price": (
            random.choice([-5.0, 0])
            if any("price" in e for e in errors)
            else round(random.uniform(5, 50), 2)
        ),
        "source_url": f"https://example.invalid/{spider_name}/{fake.uuid4()}",
    }
    return QuarantineItem(
        spider_id=spider_id,
        run_id=run_id,
        raw_data=raw,
        validation_errors=errors,
        created_at=random_timestamp_in_lookback(),
    )


def seed_spider(db, spider: Spider, mock_products: list[dict]) -> None:
    """Creates RUNS_PER_SPIDER runs for one spider, each with its own items.

    Two of the mock_ecommerce_spider's runs are deliberately given a
    fallback_selector_used_count above 10% of items_scraped, so the
    dashboard's "drift warning" indicator has real data to flag.
    """
    is_mock = spider.name == "mock_ecommerce_spider"
    item_factory = {
        "books_spider": make_book_item,
        "quotes_spider": make_quote_item,
        "mock_ecommerce_spider": None,  # handled separately below
    }[spider.name]

    statuses = random.choices(
        ["success", "success", "success", "partial", "failed"],
        k=RUNS_PER_SPIDER,
    )
    drift_run_indices = set(random.sample(range(RUNS_PER_SPIDER), 2)) if is_mock else set()

    total_items = 0
    total_invalid = 0

    for i, status in enumerate(statuses):
        started_at = random_timestamp_in_lookback()
        duration = timedelta(seconds=random.uniform(5, 120))
        finished_at = started_at + duration

        items_scraped = 0 if status == "failed" else random.randint(6, 14)
        fallback_count = 0
        if is_mock and i in drift_run_indices and items_scraped > 0:
            # > 10% of items_scraped, e.g. 15-30%
            fallback_count = max(1, int(items_scraped * random.uniform(0.15, 0.3)))

        run = SpiderRun(
            spider_id=spider.id,
            started_at=started_at,
            finished_at=finished_at,
            status=status,
            items_scraped=items_scraped,
            items_invalid=0,
            fallback_selector_used_count=fallback_count,
            error_message="Connection timed out after 3 retries" if status == "failed" else None,
        )
        db.add(run)
        db.commit()
        db.refresh(run)

        for _ in range(items_scraped):
            item_scraped_at = started_at + timedelta(
                seconds=random.uniform(0, duration.total_seconds())
            )
            if is_mock:
                product = random.choice(mock_products)
                item = make_mock_item(spider.id, run.id, item_scraped_at, product)
            else:
                item = item_factory(spider.id, run.id, item_scraped_at)
            db.add(item)

        total_items += items_scraped
        total_invalid += 0

    db.commit()
    print(f"  {spider.name}: {RUNS_PER_SPIDER} runs, {total_items} items")


def seed_quarantine(db, spiders: dict[str, Spider]) -> None:
    # Only runs that actually processed items (success/partial) can have
    # quarantined rows — a "failed" run scraped nothing to quarantine.
    runs_by_spider = {
        name: db.query(SpiderRun)
        .filter(SpiderRun.spider_id == spider.id, SpiderRun.status.in_(["success", "partial"]))
        .all()
        for name, spider in spiders.items()
    }
    eligible_spiders = [name for name, runs in runs_by_spider.items() if runs]

    for _ in range(QUARANTINE_TOTAL):
        spider_name = random.choice(eligible_spiders)
        spider = spiders[spider_name]
        candidate_runs = runs_by_spider[spider_name]
        run = random.choice(candidate_runs)
        quarantine_row = make_quarantine_item(spider.id, run.id, spider_name)
        db.add(quarantine_row)
        run.items_invalid += 1
    db.commit()
    print(f"  quarantine_items: {QUARANTINE_TOTAL} rows")


def main() -> None:
    db = SessionLocal()
    try:
        print("Seeding SentinelScrape demo data...")
        spiders = upsert_spiders(db)
        print(f"  spiders: {len(spiders)} rows (upserted)")

        clear_run_data(db)
        mock_products = load_mock_products()

        for spider in spiders.values():
            seed_spider(db, spider, mock_products)

        seed_quarantine(db, spiders)

        print("Seeding complete.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
