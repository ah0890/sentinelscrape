"""Scrapy project settings.

DB and throttle knobs are read from the environment (via python-dotenv) so
the same settings module works unchanged in local dev, CI, and Docker.
"""

from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()

BOT_NAME = "sentinelscrape_spiders"

SPIDER_MODULES = ["sentinelscrape_spiders.spiders"]
NEWSPIDER_MODULE = "sentinelscrape_spiders.spiders"

ROBOTSTXT_OBEY = True

LOG_LEVEL = os.getenv("SCRAPY_LOG_LEVEL", "INFO")

# --- Concurrency / throttling ---
CONCURRENT_REQUESTS = int(os.getenv("SCRAPY_CONCURRENT_REQUESTS", "8"))
CONCURRENT_REQUESTS_PER_DOMAIN = 4
DOWNLOAD_DELAY = float(os.getenv("SCRAPY_DOWNLOAD_DELAY", "0.5"))

AUTOTHROTTLE_ENABLED = os.getenv("SCRAPY_AUTOTHROTTLE_ENABLED", "true").lower() == "true"
AUTOTHROTTLE_START_DELAY = 0.5
AUTOTHROTTLE_MAX_DELAY = 10
AUTOTHROTTLE_TARGET_CONCURRENCY = 2.0

RANDOM_DELAY_MIN = 0.1
RANDOM_DELAY_MAX = 0.5

# --- Retry ---
RETRY_ENABLED = True
RETRY_TIMES = 2
RETRY_HTTP_CODES = [500, 502, 503, 504, 522, 524, 408, 429]
BACKOFF_BASE_DELAY = 1.0
BACKOFF_MAX_RETRIES = 3

# --- Middlewares ---
DOWNLOADER_MIDDLEWARES = {
    "sentinelscrape_spiders.middlewares.RotateUserAgentMiddleware": 400,
    "sentinelscrape_spiders.middlewares.RandomDelayMiddleware": 410,
    "sentinelscrape_spiders.middlewares.ExponentialBackoffRetryMiddleware": 550,
    "scrapy.downloadermiddlewares.retry.RetryMiddleware": 560,
}

# --- Extensions ---
EXTENSIONS = {
    "sentinelscrape_spiders.extensions.StatsReportingExtension": 500,
}

# --- Pipelines (order = execution order, low to high) ---
ITEM_PIPELINES = {
    "sentinelscrape_spiders.pipelines.ValidationPipeline": 100,
    "sentinelscrape_spiders.pipelines.DeduplicationPipeline": 200,
    "sentinelscrape_spiders.pipelines.PostgresPipeline": 300,
}

REQUEST_FINGERPRINTER_IMPLEMENTATION = "2.7"
TWISTED_REACTOR = "twisted.internet.asyncioreactor.AsyncioSelectorReactor"
FEED_EXPORT_ENCODING = "utf-8"
