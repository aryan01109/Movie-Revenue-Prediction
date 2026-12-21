"""
Core configuration and environment settings for MRIA Backend.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Base directory: project root is 3 levels up from backend/app/core/
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
load_dotenv(PROJECT_ROOT / ".env")

# Directory Layout
DATA_DIR = PROJECT_ROOT / "data"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
MODELS_DIR = PROJECT_ROOT / "models"
SAVED_MODELS_DIR = MODELS_DIR / "saved_models"
FRONTEND_DIR = PROJECT_ROOT / "frontend"

for d in [DATA_DIR, PROCESSED_DATA_DIR, MODELS_DIR, SAVED_MODELS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# Database
DB_PATH = DATA_DIR / "movie_intelligence.db"
SQLITE_URL = f"sqlite:///{DB_PATH}"

# External API Keys (backend-only, empty by default)
TMDB_API_KEY = os.getenv("TMDB_API_KEY", "").strip()
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "").strip()
NEWS_API_KEY = os.getenv("NEWS_API_KEY", "").strip()
REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID", "").strip()
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET", "").strip()
REDDIT_USER_AGENT = os.getenv("REDDIT_USER_AGENT", "MovieRevenueIntelligenceAI/2.0")
SERPAPI_API_KEY = os.getenv("SERPAPI_API_KEY", "").strip()

# App metadata
APP_VERSION = "2.0.0"
MODEL_VERSION = "Stage 1 Ensemble v2.0"
DB_VERSION = "1.0.0"
