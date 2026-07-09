"""Downloader middlewares for anti-bot resilience.

- `RotateUserAgentMiddleware`: real sites fingerprint and rate-limit a
  single, static User-Agent much more aggressively than a rotating pool.
- `RandomDelayMiddleware`: adds jitter on top of AutoThrottle so requests
  aren't spaced at suspiciously regular intervals.
- `ExponentialBackoffRetryMiddleware`: 429/503 usually mean "back off", not
  "retry immediately" — Scrapy's default RetryMiddleware retries on a fixed
  schedule, so this adds an increasing delay specifically for those codes.
"""

from __future__ import annotations

import random
import time

from scrapy import Request
from scrapy.crawler import Crawler
from scrapy.http import Response

USER_AGENTS: list[str] = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "Version/17.5 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:127.0) Gecko/20100101 Firefox/127.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "Version/17.5 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/125.0.0.0 Safari/537.36 Edg/125.0.0.0",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:127.0) Gecko/20100101 Firefox/127.0",
    "Mozilla/5.0 (Android 14; Mobile; rv:127.0) Gecko/127.0 Firefox/127.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36 OPR/111.0.0.0",
]


class RotateUserAgentMiddleware:
    """Assigns a random User-Agent header to each outgoing request."""

    def process_request(self, request: Request) -> None:
        request.headers["User-Agent"] = random.choice(USER_AGENTS)


class RandomDelayMiddleware:
    """Sleeps a random amount before each request, on top of AutoThrottle.

    AutoThrottle adapts delay to server response time; this middleware adds
    independent jitter so consecutive requests don't land at a perfectly
    predictable cadence even when the server responds quickly and
    consistently.
    """

    def __init__(self, min_delay: float, max_delay: float) -> None:
        self.min_delay = min_delay
        self.max_delay = max_delay

    @classmethod
    def from_crawler(cls, crawler: Crawler) -> RandomDelayMiddleware:
        settings = crawler.settings
        return cls(
            min_delay=settings.getfloat("RANDOM_DELAY_MIN", 0.1),
            max_delay=settings.getfloat("RANDOM_DELAY_MAX", 0.5),
        )

    def process_request(self, request: Request) -> None:
        time.sleep(random.uniform(self.min_delay, self.max_delay))


class ExponentialBackoffRetryMiddleware:
    """Adds exponential backoff specifically for 429/503 responses.

    Placed before Scrapy's built-in RetryMiddleware in the downloader
    middleware chain: it intercepts 429/503 responses, sleeps
    `base * 2^(attempt-1)` seconds, and re-queues the request itself; all
    other retryable codes/exceptions still fall through to the default
    RetryMiddleware.
    """

    BACKOFF_CODES = {429, 503}

    def __init__(self, crawler: Crawler, base_delay: float, max_retries: int) -> None:
        self.crawler = crawler
        self.base_delay = base_delay
        self.max_retries = max_retries

    @classmethod
    def from_crawler(cls, crawler: Crawler) -> ExponentialBackoffRetryMiddleware:
        settings = crawler.settings
        return cls(
            crawler,
            base_delay=settings.getfloat("BACKOFF_BASE_DELAY", 1.0),
            max_retries=settings.getint("BACKOFF_MAX_RETRIES", 3),
        )

    def process_response(self, request: Request, response: Response) -> Request | Response:
        if response.status not in self.BACKOFF_CODES:
            return response

        attempt = request.meta.get("backoff_attempt", 0) + 1
        if attempt > self.max_retries:
            return response

        delay = self.base_delay * (2 ** (attempt - 1))
        self.crawler.spider.logger.warning(
            "Got %s from %s, backing off %.1fs (attempt %d/%d)",
            response.status,
            request.url,
            delay,
            attempt,
            self.max_retries,
        )
        time.sleep(delay)

        retry_request = request.copy()
        retry_request.meta["backoff_attempt"] = attempt
        retry_request.dont_filter = True
        return retry_request
