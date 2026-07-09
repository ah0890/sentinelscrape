"""Mock e-commerce site used as a local scrape target for SentinelScrape.

Serves a product listing page and per-product detail pages. Every template
renders in two "variants":

- default: uses `.product-name`, `.product-price`, `.product-rating`,
  `.product-availability` CSS classes.
- `?variant=alt`: renders the exact same underlying data but under
  `.item-title`, `.item-cost`, `.item-stars`, `.item-stock` classes instead.

The alt variant exists purely to simulate a front-end redesign that changes
markup without changing the underlying data, so the fallback-selector logic
in `mock_ecommerce_spider.py` has a realistic case to fall back on.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from flask import Flask, abort, render_template, request

DATA_PATH = Path(__file__).parent / "data" / "products.json"

app = Flask(__name__)

AVAILABILITY_LABELS = {
    "in_stock": "In Stock",
    "limited_stock": "Limited Stock",
    "out_of_stock": "Out of Stock",
}


@app.template_filter("availability_label")
def availability_label(value: str) -> str:
    return AVAILABILITY_LABELS.get(value, value)


def load_products() -> list[dict[str, Any]]:
    """Load the product catalog fresh on every request.

    The catalog is small and static for this project, so re-reading the file
    keeps the app stateless and lets the seed data be edited without a
    restart, at negligible cost.
    """
    with open(DATA_PATH, encoding="utf-8") as f:
        return json.load(f)


def get_variant() -> str:
    """Return 'alt' if the alt markup variant was requested, else 'default'."""
    return "alt" if request.args.get("variant") == "alt" else "default"


@app.route("/")
def index() -> str:
    products = load_products()
    variant = get_variant()
    template = "index_alt.html" if variant == "alt" else "index.html"
    return render_template(template, products=products, variant=variant)


@app.route("/product/<int:product_id>")
def product_detail(product_id: int) -> str:
    products = load_products()
    product = next((p for p in products if p["id"] == product_id), None)
    if product is None:
        abort(404)
    variant = get_variant()
    template = "detail_alt.html" if variant == "alt" else "detail.html"
    return render_template(template, product=product, variant=variant)


@app.route("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


if __name__ == "__main__":
    host = os.getenv("MOCK_SHOP_HOST", "0.0.0.0")
    port = int(os.getenv("MOCK_SHOP_PORT", "5000"))
    debug = os.getenv("ENVIRONMENT", "development") == "development"
    app.run(host=host, port=port, debug=debug)
