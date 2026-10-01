"""
Live Snapshot Manager
Handles persisting, querying, and diffing multi-temporal prediction snapshots
for tracking continuous pre-release movie buzz and revenue forecast trajectory.
"""

from datetime import datetime
import json
from typing import Dict, Any, List, Optional
import pandas as pd
from database.models import get_db_connection, init_db


class SnapshotManager:
    """Manages temporal snapshot storage and diff analysis."""

    def __init__(self):
        init_db()

    def record_snapshot(self, snapshot: Dict[str, Any]) -> int:
        """
        Saves a snapshot of features, predictions, and SHAP contributions.
        """
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
        INSERT INTO movie_snapshots (
            movie_id, title, snapshot_date, days_to_release,
            predicted_revenue_expected, predicted_revenue_low, predicted_revenue_high,
            confidence_level, completeness_score,
            search_interest_score, search_interest_growth,
            wiki_pageviews_sum, news_article_count, reddit_volume,
            trailer_views, trailer_likes, trailer_engagement_rate,
            actor_social_followers, director_social_followers,
            feature_vector_json, shap_contributions_json, source_metadata_json,
            created_at
        ) VALUES (
            :movie_id, :title, :snapshot_date, :days_to_release,
            :predicted_revenue_expected, :predicted_revenue_low, :predicted_revenue_high,
            :confidence_level, :completeness_score,
            :search_interest_score, :search_interest_growth,
            :wiki_pageviews_sum, :news_article_count, :reddit_volume,
            :trailer_views, :trailer_likes, :trailer_engagement_rate,
            :actor_social_followers, :director_social_followers,
            :feature_vector_json, :shap_contributions_json, :source_metadata_json,
            :created_at
        )
        """, {
            "movie_id": snapshot.get("movie_id"),
            "title": snapshot["title"],
            "snapshot_date": snapshot.get("snapshot_date", datetime.utcnow().strftime("%Y-%m-%d")),
            "days_to_release": snapshot.get("days_to_release", 0),
            "predicted_revenue_expected": snapshot.get("predicted_revenue_expected", 0.0),
            "predicted_revenue_low": snapshot.get("predicted_revenue_low", 0.0),
            "predicted_revenue_high": snapshot.get("predicted_revenue_high", 0.0),
            "confidence_level": snapshot.get("confidence_level", 0.8),
            "completeness_score": snapshot.get("completeness_score", 1.0),
            "search_interest_score": snapshot.get("search_interest_score", 0.0),
            "search_interest_growth": snapshot.get("search_interest_growth", 0.0),
            "wiki_pageviews_sum": snapshot.get("wiki_pageviews_sum", 0.0),
            "news_article_count": snapshot.get("news_article_count", 0.0),
            "reddit_volume": snapshot.get("reddit_volume", 0.0),
            "trailer_views": snapshot.get("trailer_views", 0.0),
            "trailer_likes": snapshot.get("trailer_likes", 0.0),
            "trailer_engagement_rate": snapshot.get("trailer_engagement_rate", 0.0),
            "actor_social_followers": snapshot.get("actor_social_followers", 0.0),
            "director_social_followers": snapshot.get("director_social_followers", 0.0),
            "feature_vector_json": json.dumps(snapshot.get("features", {})),
            "shap_contributions_json": json.dumps(snapshot.get("shap_contributions", {})),
            "source_metadata_json": json.dumps(snapshot.get("metadata", {})),
            "created_at": datetime.utcnow().isoformat()
        })
        
        snapshot_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return snapshot_id

    def get_snapshots_for_movie(self, title: str) -> List[Dict[str, Any]]:
        """Retrieves chronological snapshot series for a movie."""
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
        SELECT * FROM movie_snapshots 
        WHERE LOWER(title) = LOWER(?)
        ORDER BY snapshot_date ASC, id ASC
        """, (title,))
        
        rows = [dict(r) for r in cursor.fetchall()]
        conn.close()
        
        for r in rows:
            if r.get("feature_vector_json"):
                r["features"] = json.loads(r["feature_vector_json"])
            if r.get("shap_contributions_json"):
                r["shap_contributions"] = json.loads(r["shap_contributions_json"])
            if r.get("source_metadata_json"):
                r["metadata"] = json.loads(r["source_metadata_json"])
        return rows

    def diff_snapshots(self, prev_snap: Dict[str, Any], curr_snap: Dict[str, Any]) -> Dict[str, Any]:
        """
        Explains why the forecast changed since the last snapshot.
        Analyzes delta in revenue, delta in features, and delta in SHAP signal families.
        """
        revenue_delta = curr_snap["predicted_revenue_expected"] - prev_snap["predicted_revenue_expected"]
        revenue_pct = (revenue_delta / max(prev_snap["predicted_revenue_expected"], 1.0)) * 100.0
        
        prev_shap = prev_snap.get("shap_contributions", {})
        curr_shap = curr_snap.get("shap_contributions", {})
        
        shap_diffs = {}
        all_families = set(prev_shap.keys()).union(set(curr_shap.keys()))
        for fam in all_families:
            val_prev = prev_shap.get(fam, 0.0)
            val_curr = curr_shap.get(fam, 0.0)
            shap_diffs[fam] = {
                "previous_contrib": val_prev,
                "current_contrib": val_curr,
                "delta": val_curr - val_prev
            }
            
        # Sort signal families by largest positive and negative impact on forecast change
        sorted_impacts = sorted(shap_diffs.items(), key=lambda x: abs(x[1]["delta"]), reverse=True)
        top_driver = sorted_impacts[0] if sorted_impacts else ("None", {"delta": 0.0})
        
        return {
            "movie_title": curr_snap["title"],
            "prev_date": prev_snap["snapshot_date"],
            "curr_date": curr_snap["snapshot_date"],
            "previous_forecast_usd": prev_snap["predicted_revenue_expected"],
            "current_forecast_usd": curr_snap["predicted_revenue_expected"],
            "delta_usd": revenue_delta,
            "delta_percent": revenue_pct,
            "family_contributions_diff": shap_diffs,
            "top_driver_family": top_driver[0],
            "top_driver_delta": top_driver[1]["delta"],
            "plain_english_summary": (
                f"Forecast changed by {revenue_delta:+,.0f} USD ({revenue_pct:+.1f}%) "
                f"from {prev_snap['snapshot_date']} to {curr_snap['snapshot_date']}. "
                f"Primary driver of change: '{top_driver[0]}' with {top_driver[1]['delta']:+.2f} signal impact."
            )
        }
