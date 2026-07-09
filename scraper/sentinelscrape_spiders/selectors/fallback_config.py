"""Primary/fallback CSS selector maps for the mock e-commerce spider.

`PRIMARY_SELECTORS` matches the site's current markup. `FALLBACK_SELECTORS`
matches the `?variant=alt` markup, which stands in for a future redesign.
Keeping both maps here (rather than inline in the spider) makes it obvious
where to add a third generation of selectors if the mock shop's markup
changes again.
"""

CONTAINER_SELECTOR = ".product-card"

PRIMARY_SELECTORS: dict[str, str] = {
    "name": ".product-name",
    "price": ".product-price",
    "rating": ".product-rating",
    "availability": ".product-availability",
}

FALLBACK_SELECTORS: dict[str, str] = {
    "name": ".item-title",
    "price": ".item-cost",
    "rating": ".item-stars",
    "availability": ".item-stock",
}
