"""Small helpers shared by all spiders."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime


def content_hash(name: str, price: float | None, source_url: str) -> str:
    """Fingerprint an item so the dedup pipeline can recognize repeats.

    Price is included because the same product name at a different price
    (e.g. after a re-scrape) should be treated as a distinct fact, not a
    duplicate to silently drop.
    """
    raw = f"{name}|{price}|{source_url}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def utcnow_iso() -> str:
    return datetime.now(UTC).isoformat()
