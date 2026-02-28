"""
Application entry-point – creates and configures the FastAPI app.

Run with:
    uvicorn app.main:app --reload
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.routes.api import router as api_router

# ── Logging ──────────────────────────────────────────────────────────────────

LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(LOG_DIR / "app.log", encoding="utf-8"),
    ],
)

logger = logging.getLogger(__name__)

# ── App factory ──────────────────────────────────────────────────────────────


def create_app() -> FastAPI:
    """Build and return the configured FastAPI application."""
    application = FastAPI(
        title="AI-Based UML Diagram Generator",
        description="Automatically extract UML class diagrams from plain-English requirements.",
        version="1.0.0",
    )

    # Static assets (JS, CSS, images)
    application.mount(
        "/static",
        StaticFiles(directory="app/static"),
        name="static",
    )

    # Routes
    application.include_router(api_router)

    logger.info("Application initialised successfully.")
    return application


app = create_app()
