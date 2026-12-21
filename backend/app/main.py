"""
MRIA (Movie Revenue Intelligence AI) — Master FastAPI Application
================================================================
This is the single entry point served by uvicorn.

Architecture:
  - Serves the frontend SPA (frontend/index.html + static assets)
  - Exposes /health, /api/health
  - Exposes /api/backgrounds/posters
  - Mounts the full api_server.app at /  so every route defined
    in api_server.py (/api/predict, /api/movies/*, /actor/*, etc.)
    is available without duplication.

Run:
  uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
"""

import sys
import time
import logging
from pathlib import Path
from contextlib import asynccontextmanager

# Ensure project root is importable (api_server, src/, config/, api/)
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mria.main")

# ── Frontend directory ───────────────────────────────────
FRONTEND_DIR = PROJECT_ROOT / "frontend"


# ── Lifespan ─────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("MRIA starting up …")

    # Load config keys
    try:
        from config.settings import TMDB_API_KEY, YOUTUBE_API_KEY, NEWS_API_KEY
        missing = [k for k, v in {
            "TMDB_API_KEY": TMDB_API_KEY,
            "YOUTUBE_API_KEY": YOUTUBE_API_KEY,
            "NEWS_API_KEY": NEWS_API_KEY,
        }.items() if not v]
        if missing:
            logger.warning(
                f"External API keys not set ({', '.join(missing)}). "
                "Graceful fallback mode active."
            )
        else:
            logger.info("All external API keys configured.")
    except Exception as e:
        logger.warning(f"Config load warning: {e}")

    # Init database + cache
    try:
        from backend.app.database.models import init_db
        init_db()
    except Exception as e:
        logger.warning(f"DB init warning: {e}")

    try:
        from src.core.cache import init_cache_table
        init_cache_table()
    except Exception as e:
        logger.warning(f"Cache init warning: {e}")

    # Pre-warm ML engines
    try:
        from api_server import get_engine
        logger.info("Pre-warming ML engines …")
        get_engine("feature_pipeline")
        get_engine("ensemble")
        get_engine("explainer")
        logger.info("ML engines ready.")
    except Exception as e:
        logger.warning(f"Engine pre-warm note: {e}")

    logger.info("MRIA startup complete.")
    yield

    # Shutdown
    try:
        from src.core.http_client import close_http_client
        await close_http_client()
    except Exception:
        pass
    logger.info("MRIA shutdown complete.")


# ── App ───────────────────────────────────────────────────
app = FastAPI(
    title="Movie Revenue Intelligence AI (MRIA)",
    version="2.0.0",
    description="Enterprise-grade pre-release box-office intelligence & forecasting platform",
    lifespan=lifespan,
)

# Middlewares
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=500)


@app.middleware("http")
async def server_timing(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    ms = (time.perf_counter() - start) * 1000.0
    response.headers["Server-Timing"] = f"total;dur={ms:.1f}"
    if ms > 1500.0:
        logger.warning(f"Slow: {request.method} {request.url.path} → {ms:.0f}ms")
    return response


# ── Include all routes from api_server ───────────────────
# We import api_server.app and copy its router objects so every
# endpoint defined there is registered here.  This avoids running
# TWO separate ASGI apps and keeps a single process.
try:
    from api_server import app as _api_app
    for route in _api_app.routes:
        path = getattr(route, "path", "")
        # Skip duplicate root/static/catch-all routes that we handle ourselves
        if path in ["/", "/index.html", "/static", "/css", "/js", "/assets", "/posters", "/{full_path:path}"]:
            continue
        app.routes.append(route)
    logger.info(
        f"Mounted {len(_api_app.routes)} routes from api_server"
    )
except Exception as e:
    logger.error(
        f"CRITICAL: Could not import api_server routes: {e}. "
        "Prediction and catalog endpoints will be unavailable."
    )


# ── Static file mounts ────────────────────────────────────
if FRONTEND_DIR.exists():
    if (FRONTEND_DIR / "css").exists():
        app.mount("/css", StaticFiles(directory=str(FRONTEND_DIR / "css")), name="css")
    if (FRONTEND_DIR / "js").exists():
        app.mount("/js", StaticFiles(directory=str(FRONTEND_DIR / "js")), name="js")
    if (FRONTEND_DIR / "assets").exists():
        app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR / "assets")), name="assets")
    # Mount whole frontend dir last so /index.html is also reachable
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")
else:
    logger.warning(f"Frontend directory not found: {FRONTEND_DIR}")


# ── SPA Catch-all (must be last) ─────────────────────────
@app.get("/", include_in_schema=False)
@app.get("/{full_path:path}", include_in_schema=False)
async def serve_spa(full_path: str = ""):
    """
    Serve index.html for all unmatched paths so the JS router works.
    API paths are matched before this catch-all by FastAPI's routing order.
    """
    # Never intercept API or static paths
    if full_path.startswith(("api/", "health", "backgrounds", "static/", "css/", "js/", "assets/")):
        return JSONResponse({"detail": "Not Found"}, status_code=404)

    index = FRONTEND_DIR / "index.html"
    if index.exists():
        return FileResponse(str(index), headers={"Cache-Control": "no-cache, must-revalidate"})
    return JSONResponse({"error": "frontend/index.html not found"}, status_code=404)
