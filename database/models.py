"""
Database schema and models for Movie Revenue Intelligence AI.
Supports SQLite out of the box and is fully PostgreSQL-ready.
"""

from datetime import datetime
import json
import sqlite3
from typing import Dict, Any, List, Optional
from pathlib import Path
from config.settings import DB_PATH


def get_db_connection() -> sqlite3.Connection:
    """Creates a connection to SQLite with row dictionary factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initializes the database schema."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Historical Movies Table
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
        status TEXT DEFAULT 'OK'
    );
    """)
    
    # 2. Historical Cast & Director Intelligence Cache
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS person_intelligence (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        person_name TEXT NOT NULL,
        role TEXT NOT NULL, -- 'actor' or 'director'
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
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(person_name, role, as_of_date)
    );
    """)
    
    # 3. Live Movie Snapshots Table (for tracking live prediction evolution over time)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS movie_snapshots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        movie_id INTEGER,
        title TEXT NOT NULL,
        snapshot_date TEXT NOT NULL,
        days_to_release INTEGER,
        predicted_revenue_expected REAL,
        predicted_revenue_low REAL,
        predicted_revenue_high REAL,
        confidence_level REAL,
        completeness_score REAL,
        search_interest_score REAL,
        search_interest_growth REAL,
        wiki_pageviews_sum REAL,
        news_article_count REAL,
        reddit_volume REAL,
        trailer_views REAL,
        trailer_likes REAL,
        trailer_engagement_rate REAL,
        actor_social_followers REAL,
        director_social_followers REAL,
        feature_vector_json TEXT,
        shap_contributions_json TEXT,
        source_metadata_json TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)
    
    # 4. Continuous Forecast Scheduled Log
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS forecast_audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        movie_title TEXT NOT NULL,
        execution_timestamp TEXT NOT NULL,
        stage_applied TEXT NOT NULL,
        forecast_change_usd REAL,
        primary_driver_feature TEXT,
        primary_driver_impact REAL,
        notes TEXT
    );
    """)
    
    conn.commit()
    conn.close()
