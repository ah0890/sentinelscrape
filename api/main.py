"""FastAPI application entrypoint.

Run locally with: `uvicorn api.main:app --reload` (from the repo root).
"""

from __future__ import annotations

import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routers import items, spiders, stats
from api.schemas import HealthOut

load_dotenv()

app = FastAPI(
    title="SentinelScrape API",
    description=(
        "Backend for SentinelScrape: a resilient, anti-bot-aware web scraping platform. "
        "Serves spider metadata, run history, scraped items, and quarantined "
        "(validation-failed) items to the monitoring dashboard."
    ),
    version="0.1.0",
)

cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(spiders.router, prefix="/api")
app.include_router(items.router, prefix="/api")
app.include_router(stats.router, prefix="/api")


@app.get("/api/health", response_model=HealthOut, tags=["health"], summary="Liveness check")
def health() -> HealthOut:
    return HealthOut(status="ok")
