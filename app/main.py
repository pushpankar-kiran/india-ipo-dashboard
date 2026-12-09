"""FastAPI application entrypoint.

Serves the JSON API under /api and the static dashboard at /.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import router as api_router
from app.config import settings
from app.db import init_db

logger = logging.getLogger("app")

app = FastAPI(title="India IPO Performance Dashboard", version="0.4.0")

# Phase 1 is a local single-origin app. Keep CORS restrictive rather than "*".
app.add_middleware(
    CORSMiddleware,
    allow_origins=[f"http://{settings.host}:{settings.port}", "http://localhost:8000"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

@app.middleware("http")
async def _no_cache(request, call_next):
    # Local tool whose data changes on refresh/re-seed — never let the browser
    # serve a stale cached page or API response.
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    return response


app.include_router(api_router)


def _refresh_stale_prices() -> None:
    """Best-effort: refresh any rows whose cached prices are stale, off-thread."""
    try:
        from app.data.refresh import refresh_prices

        refreshed, total = refresh_prices(force=False)
        if refreshed:
            logger.info("Startup refresh: updated %d/%d stale rows", refreshed, total)
    except Exception as exc:  # never let a refresh failure affect serving
        logger.warning("Startup price refresh skipped: %s", exc)


@app.on_event("startup")
def _startup() -> None:
    init_db()
    # Keep "current price" fresh without blocking startup or a manual re-seed.
    threading.Thread(target=_refresh_stale_prices, daemon=True).start()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


_STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
app.mount("/", StaticFiles(directory=_STATIC_DIR, html=True), name="static")
