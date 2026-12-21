"""
System Configuration for MOVIE REVENUE INTELLIGENCE AI
Production settings, file paths, thresholds, and API configurations.
"""

import os
import shutil
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

# Root directory
ROOT_DIR = Path(__file__).resolve().parent.parent

# Data directories
DATA_DIR = ROOT_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
SNAPSHOTS_DIR = DATA_DIR / "snapshots"
MODELS_DIR = ROOT_DIR / "models"
SAVED_MODELS_DIR = MODELS_DIR / "saved_models"

IS_VERCEL = bool(os.getenv("VERCEL"))

for directory in [DATA_DIR, RAW_DATA_DIR, PROCESSED_DATA_DIR, SNAPSHOTS_DIR, MODELS_DIR, SAVED_MODELS_DIR]:
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError:
        # Read-only filesystem (e.g. Vercel serverless)
        pass

# Database — copy bundled SQLite DB to writable /tmp when running on Vercel
_SOURCE_DB_PATH = DATA_DIR / "movie_intelligence.db"
if IS_VERCEL:
    DB_PATH = Path("/tmp") / "movie_intelligence.db"
    if not DB_PATH.exists() and _SOURCE_DB_PATH.exists():
        try:
            shutil.copy2(_SOURCE_DB_PATH, DB_PATH)
        except OSError:
            DB_PATH = _SOURCE_DB_PATH
else:
    DB_PATH = _SOURCE_DB_PATH
SQLITE_URL = f"sqlite:///{DB_PATH}"

# Target definitions
PRIMARY_TARGET = "revenue_worldwide_adj"
SECONDARY_TARGET = "revenue_domestic_adj"
LOG_TARGET = "log_revenue"

# Financial & Performance Thresholds
INFLATION_BASE_YEAR = 2026
HIT_ROI_THRESHOLD = 2.0         # Revenue >= 2.0x Budget defines a Hit
FLOP_ROI_THRESHOLD = 0.8        # Revenue < 0.8x Budget defines a Flop
BAYESIAN_SMOOTHING_PRIOR_WEIGHT = 3.0  # Weight given to global mean for actors/directors with few films

# Time-Aware Leakage Prevention Rules
LEAKAGE_BUFFER_DAYS = 21        # Only use films released strictly < (D - 21 days)

# Chronological Train / Validation / Test Splits (Strict Time Validation - No Random Splits)
TRAIN_MAX_YEAR = 2014           # Train up to 2014
VAL_MIN_YEAR = 2015             # Validation 2015-2016
VAL_MAX_YEAR = 2016
TEST_MIN_YEAR = 2017            # Test 2017 onwards

# API Credentials & Settings
TMDB_API_KEY = os.getenv("TMDB_API_KEY", "")
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "")
NEWS_API_KEY = os.getenv("NEWS_API_KEY", "")
REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID", "")
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET", "")
REDDIT_USER_AGENT = os.getenv("REDDIT_USER_AGENT", "MovieRevenueIntelligenceAI/1.0")
SERPAPI_API_KEY = os.getenv("SERPAPI_API_KEY", "")

# Search Interest Reference Query (Fixed reference anchor for Google Trends comparability)
TRENDS_REFERENCE_ANCHOR = "Avatar movie"

# Signal Family Groups
SIGNAL_FAMILIES = {
    "historical_meta": ["budget_adj", "runtime", "is_english", "genre_count", "primary_genre"],
    "cast": [
        "lead_actor_movie_count", "lead_actor_mean_revenue", "lead_actor_median_revenue",
        "lead_actor_max_revenue", "lead_actor_avg_roi", "lead_actor_hit_rate",
        "lead_actor_recent_3_avg_rev", "lead_actor_career_trend", "supporting_cast_strength",
        "cast_avg_success"
    ],
    "director": [
        "director_movie_count", "director_mean_revenue", "director_median_revenue",
        "director_max_revenue", "director_avg_roi", "director_hit_rate",
        "director_recent_3_avg_rev", "director_career_trend", "director_franchise_exp"
    ],
    "pairs": [
        "pair_movies_together", "pair_has_prior_collab", "pair_avg_revenue",
        "pair_avg_roi", "pair_hit_rate", "pair_last_collab_revenue"
    ],
    "franchise": [
        "is_franchise", "franchise_installment_no", "franchise_prior_avg_rev",
        "franchise_prev_movie_rev", "franchise_hit_rate", "franchise_momentum"
    ],
    "timing": [
        "release_month", "release_quarter", "release_day_of_week", "is_weekend_release",
        "is_summer_season", "is_holiday_window", "days_to_nearest_holiday",
        "competing_releases_2w_count", "competing_releases_budget_sum"
    ],
    "nlp": [
        "synopsis_char_length", "synopsis_word_count", "synopsis_sentiment_score",
        "synopsis_subjectivity"
    ] + [f"synopsis_pca_{i+1}" for i in range(16)],
    "search": [
        "search_interest_score", "search_interest_growth", "search_interest_momentum",
        "search_actor_interest", "search_director_interest", "wiki_pageviews_90d_sum",
        "wiki_pageviews_growth"
    ],
    "news": [
        "news_article_count_90d", "news_mention_growth", "news_sentiment_score",
        "reddit_discussion_volume", "community_buzz_momentum"
    ],
    "trailer": [
        "trailer_views", "trailer_likes", "trailer_comments", "trailer_engagement_rate",
        "trailer_views_per_day", "trailer_snapshot_growth"
    ],
    "social": [
        "actor_social_followers_log", "director_social_followers_log",
        "movie_social_mentions_24h", "movie_social_growth_rate"
    ],
    "marketing": [
        "marketing_budget", "marketing_ratio", "trailer_launch_days_before", "marketing_score"
    ]
}
