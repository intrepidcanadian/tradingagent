"""
FastAPI application — main entry point.
"""

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.dashboard.routes import router as dashboard_router
from app.trading.uniswap_api import uniswap_client

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀 Trading Agent starting up...")
    logger.info(f"   DRY_RUN: {app.state.dry_run if hasattr(app.state, 'dry_run') else 'check config'}")
    yield
    logger.info("👋 Trading Agent shutting down...")
    await uniswap_client.close()


app = FastAPI(
    title="Uniswap AI Trading Agent",
    description="AI-powered trading agent for Uniswap swaps",
    version="0.1.0",
    lifespan=lifespan,
)

# Mount API routes
app.include_router(dashboard_router)

# Serve static files for dashboard
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def serve_dashboard():
    """Serve the main dashboard."""
    return FileResponse("static/index.html")


@app.get("/health")
async def health():
    return {"status": "ok", "service": "uniswap-ai-trading-agent"}
