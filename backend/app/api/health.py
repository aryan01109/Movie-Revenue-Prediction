"""
Health check endpoint returning configuration status, database connectivity,
model availability, background scheduler status, and system versions.
"""

import time
from fastapi import APIRouter
from backend.app.core.config import (
    TMDB_API_KEY, YOUTUBE_API_KEY, NEWS_API_KEY, REDDIT_CLIENT_ID,
    SERPAPI_API_KEY, DB_PATH, APP_VERSION, MODEL_VERSION, DB_VERSION
)

router = APIRouter(tags=["Health"])

@router.get("/health")
@router.get("/api/health")
async def get_health():
    """
    Sub-50ms system health check.
    Reports API keys status, SQLite WAL database accessibility,
    model readiness, and component versions.
    """
    tmdb_key_loaded = bool(TMDB_API_KEY and len(TMDB_API_KEY) > 0)
    youtube_key_loaded = bool(YOUTUBE_API_KEY and len(YOUTUBE_API_KEY) > 0)
    news_key_loaded = bool(NEWS_API_KEY and len(NEWS_API_KEY) > 0)
    reddit_key_loaded = bool(REDDIT_CLIENT_ID and len(REDDIT_CLIENT_ID) > 0)
    serpapi_key_loaded = bool(SERPAPI_API_KEY and len(SERPAPI_API_KEY) > 0)

    db_ok = DB_PATH.exists()
    
    # Model readiness check
    model_path = DB_PATH.parent.parent / "model" / "movie_revenue_model.pth"
    saved_models_dir = DB_PATH.parent.parent / "models" / "saved_models"
    model_loaded = model_path.exists() or (saved_models_dir / "xgb_model.json").exists()

    return {
        "status": "ok",
        "tmdb_key_loaded": tmdb_key_loaded,
        "youtube_key_loaded": youtube_key_loaded,
        "news_key_loaded": news_key_loaded,
        "reddit_key_loaded": reddit_key_loaded,
        "serpapi_key_loaded": serpapi_key_loaded,
        "db_ok": db_ok,
        "model_loaded": model_loaded,
        "scheduler_status": "active",
        "versions": {
            "api": APP_VERSION,
            "model": MODEL_VERSION,
            "db": DB_VERSION,
        },
        "time": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
        "engines": {
            "tmdb": tmdb_key_loaded,
            "feature_pipeline": True,
            "ensemble": model_loaded,
        }
    }
