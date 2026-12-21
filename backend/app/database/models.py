"""
Database schema, connection pool, and migrations for MRIA.
Supports SQLite out-of-the-box with WAL mode enabled and is PostgreSQL-ready.
"""

import sqlite3
from pathlib import Path
from typing import Optional
from backend.app.core.config import DB_PATH

def get_db_connection() -> sqlite3.Connection:
    """Creates a connection to SQLite with WAL mode and row dictionary factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initializes the production database schema with all required tables and indexes."""
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. Cache Entries Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS cache_entries (
        key TEXT PRIMARY KEY,
        value_json TEXT NOT NULL,
        created_at REAL NOT NULL,
        expires_at REAL NOT NULL
    );
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_cache_expires ON cache_entries(expires_at);")

    # 2. Movies Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS movies (
        id INTEGER PRIMARY KEY,
        tmdb_id INTEGER UNIQUE,
        title TEXT NOT NULL,
        release_date TEXT,
        release_year INTEGER,
        release_month INTEGER,
        release_day INTEGER,
        budget REAL,
        budget_adj REAL,
        revenue REAL,
        revenue_adj REAL,
        revenue_domestic REAL,
        revenue_domestic_adj REAL,
        runtime INTEGER,
        original_language TEXT,
        director TEXT,
        lead_actor TEXT,
        supporting_actors TEXT,
        genres TEXT,
        production_companies TEXT,
        collection_id INTEGER,
        collection_name TEXT,
        overview TEXT,
        poster_path TEXT,
        backdrop_path TEXT,
        status TEXT DEFAULT 'OK'
    );
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_movies_tmdb_id ON movies(tmdb_id);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_movies_title ON movies(title);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_movies_release_date ON movies(release_date);")

    # 3. People Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS people (
        id INTEGER PRIMARY KEY,
        tmdb_id INTEGER UNIQUE,
        name TEXT NOT NULL,
        known_for_department TEXT,
        profile_path TEXT,
        birthday TEXT,
        place_of_birth TEXT,
        biography TEXT
    );
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_people_name ON people(name);")

    # 4. Cast & Directors Mapping
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS movie_cast (
        movie_id INTEGER,
        person_name TEXT,
        character_name TEXT,
        cast_order INTEGER,
        PRIMARY KEY (movie_id, person_name, cast_order)
    );
    """)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS movie_directors (
        movie_id INTEGER,
        director_name TEXT,
        PRIMARY KEY (movie_id, director_name)
    );
    """)

    # 5. Precomputed Time-Aware Actor Features
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS actor_features (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        actor_name TEXT NOT NULL,
        as_of_date TEXT NOT NULL,
        movie_count INTEGER DEFAULT 0,
        mean_revenue REAL DEFAULT 0,
        median_revenue REAL DEFAULT 0,
        max_revenue REAL DEFAULT 0,
        avg_roi REAL DEFAULT 0,
        hit_rate REAL DEFAULT 0,
        flop_rate REAL DEFAULT 0,
        recent_3_avg_rev REAL DEFAULT 0,
        career_trend REAL DEFAULT 1.0,
        genre_affinity_json TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(actor_name, as_of_date)
    );
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_actor_features_lookup ON actor_features(actor_name, as_of_date);")

    # 6. Precomputed Time-Aware Director Features
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS director_features (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        director_name TEXT NOT NULL,
        as_of_date TEXT NOT NULL,
        movie_count INTEGER DEFAULT 0,
        mean_revenue REAL DEFAULT 0,
        median_revenue REAL DEFAULT 0,
        max_revenue REAL DEFAULT 0,
        avg_roi REAL DEFAULT 0,
        hit_rate REAL DEFAULT 0,
        flop_rate REAL DEFAULT 0,
        recent_3_avg_rev REAL DEFAULT 0,
        career_trend REAL DEFAULT 1.0,
        franchise_experience INTEGER DEFAULT 0,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(director_name, as_of_date)
    );
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_director_features_lookup ON director_features(director_name, as_of_date);")

    # 7. Collaborations (Pair Intelligence)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS collaborations (
        actor_name TEXT NOT NULL,
        director_name TEXT NOT NULL,
        as_of_date TEXT NOT NULL,
        movies_together INTEGER DEFAULT 0,
        avg_revenue REAL DEFAULT 0,
        avg_roi REAL DEFAULT 0,
        hit_rate REAL DEFAULT 0,
        PRIMARY KEY (actor_name, director_name, as_of_date)
    );
    """)

    # 8. External Signal Snapshots (Trends, Social, Trailers, News)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS trend_snapshots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        entity_type TEXT NOT NULL,
        entity_id TEXT NOT NULL,
        query TEXT NOT NULL,
        interest_score REAL,
        growth_rate REAL,
        momentum TEXT,
        data_envelope_json TEXT NOT NULL,
        collected_at TEXT NOT NULL
    );
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_trends_entity ON trend_snapshots(entity_type, entity_id);")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS social_snapshots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        entity_type TEXT NOT NULL,
        entity_id TEXT NOT NULL,
        followers REAL,
        mentions_24h REAL,
        data_envelope_json TEXT NOT NULL,
        collected_at TEXT NOT NULL
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS trailer_snapshots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        movie_id TEXT NOT NULL,
        video_id TEXT,
        views REAL,
        likes REAL,
        comments REAL,
        engagement_rate REAL,
        data_envelope_json TEXT NOT NULL,
        collected_at TEXT NOT NULL
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS news_snapshots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        entity_id TEXT NOT NULL,
        article_count REAL,
        sentiment_score REAL,
        data_envelope_json TEXT NOT NULL,
        collected_at TEXT NOT NULL
    );
    """)

    # 9. Predictions, Features & Explanations (Immutable)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS predictions (
        id TEXT PRIMARY KEY,
        movie_title TEXT NOT NULL,
        release_date TEXT NOT NULL,
        forecast_timestamp TEXT NOT NULL,
        forecast_mode TEXT NOT NULL,
        model_version TEXT NOT NULL,
        data_completeness REAL NOT NULL,
        predicted_revenue REAL NOT NULL,
        conservative_p10 REAL NOT NULL,
        expected_p50 REAL NOT NULL,
        high_p90 REAL NOT NULL,
        budget REAL NOT NULL,
        estimated_breakeven REAL NOT NULL,
        breakeven_ratio REAL NOT NULL,
        confidence_level REAL NOT NULL,
        commercial_category TEXT NOT NULL,
        actual_revenue REAL,
        actual_recorded_at TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_predictions_title ON predictions(movie_title);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_predictions_timestamp ON predictions(forecast_timestamp);")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS prediction_features (
        prediction_id TEXT PRIMARY KEY,
        features_json TEXT NOT NULL,
        source_envelopes_json TEXT NOT NULL
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS prediction_explanations (
        prediction_id TEXT PRIMARY KEY,
        shap_values_json TEXT NOT NULL,
        family_contributions_json TEXT NOT NULL,
        top_drivers_json TEXT NOT NULL
    );
    """)

    conn.commit()
    conn.close()
