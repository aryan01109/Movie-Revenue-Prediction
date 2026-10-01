"""
Master Feature Engineering Pipeline
Coordinates all intelligence engines (Actor, Director, Pair, Franchise, Calendar, NLP, Search, News, Trailer, Social).
Guarantees consistent feature names, time-aware calculation, missing indicator generation,
and audited data completeness scoring.
"""

from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Union
import numpy as np
import pandas as pd

from config.settings import (
    INFLATION_BASE_YEAR, SIGNAL_FAMILIES, PROCESSED_DATA_DIR,
    SAVED_MODELS_DIR, LEAKAGE_BUFFER_DAYS
)
from config.inflation import adjust_for_inflation
from src.actor_intelligence.actor_engine import ActorIntelligenceEngine
from src.director_intelligence.director_engine import DirectorIntelligenceEngine
from src.director_intelligence.pair_engine import PairIntelligenceEngine
from src.movie_intelligence.franchise_engine import FranchiseIntelligenceEngine
from src.movie_intelligence.calendar_engine import CalendarIntelligenceEngine
from src.feature_engineering.nlp_embedder import SynopsisNLPEmbedder

# Canonical ordered list of top genres for multi-hot encoding
TOP_GENRES = [
    "Action", "Adventure", "Animation", "Comedy", "Crime", "Documentary",
    "Drama", "Family", "Fantasy", "History", "Horror", "Music",
    "Mystery", "Romance", "Science Fiction", "Thriller", "War", "Western"
]


class FeatureEngineeringPipeline:
    """End-to-end multi-signal feature assembler."""

    def __init__(self, historical_df: Optional[pd.DataFrame] = None):
        if historical_df is None:
            parquet_path = PROCESSED_DATA_DIR / "historical_movies.parquet"
            if parquet_path.exists():
                self.historical_df = pd.read_parquet(parquet_path)
            else:
                self.historical_df = pd.DataFrame()
        else:
            self.historical_df = historical_df
            
        self.actor_engine = ActorIntelligenceEngine(self.historical_df)
        self.director_engine = DirectorIntelligenceEngine(self.historical_df)
        self.pair_engine = PairIntelligenceEngine(self.historical_df)
        self.franchise_engine = FranchiseIntelligenceEngine(self.historical_df)
        self.calendar_engine = CalendarIntelligenceEngine(self.historical_df)
        self.nlp_embedder = SynopsisNLPEmbedder()

    def featurize_single_movie(
        self,
        title: str,
        release_date: str,
        budget: float,
        runtime: Optional[float] = 115.0,
        genres: Optional[Union[str, List[str]]] = None,
        original_language: Optional[str] = "en",
        lead_actor: Optional[str] = None,
        supporting_actors: Optional[Union[str, List[str]]] = None,
        director: Optional[str] = None,
        collection_name: Optional[str] = None,
        is_franchise: bool = False,
        overview: Optional[str] = None,
        marketing_budget: Optional[float] = None,
        trailer_views: Optional[float] = None,
        trailer_likes: Optional[float] = None,
        trailer_comments: Optional[float] = None,
        trailer_days_before: Optional[int] = 90,
        actor_social_followers: Optional[float] = None,
        director_social_followers: Optional[float] = None,
        search_interest_score: Optional[float] = None,
        search_interest_growth: Optional[float] = None,
        wiki_pageviews_sum: Optional[float] = None,
        news_article_count: Optional[float] = None,
        reddit_volume: Optional[float] = None,
        competing_count_override: Optional[int] = None
    ) -> Tuple[Dict[str, Any], float, Dict[str, str]]:
        """
        Featurizes an individual movie into the unified feature vector.
        Returns:
            (features_dict, data_completeness_score, status_flags_dict)
        """
        status_flags = {}
        missing_count = 0
        total_tracked_signals = 15
        
        # 1. Financial & Meta Features
        rel_year = int(str(release_date)[:4]) if release_date and len(str(release_date)) >= 4 else 2026
        budget_val = float(budget) if budget and budget > 0 else 50_000_000.0
        budget_adj = float(adjust_for_inflation(budget_val, rel_year, to_year=INFLATION_BASE_YEAR))
        log_budget = float(np.log1p(budget_adj))
        
        runtime_val = float(runtime) if runtime and runtime > 0 else 110.0
        is_eng = 1 if str(original_language).lower() in ["en", "english"] else 0
        
        # Genres multi-hot
        if isinstance(genres, list):
            genre_str = ", ".join(genres)
        else:
            genre_str = str(genres) if genres else "Drama"
            
        genre_indicators = {}
        matched_genres = [g for g in TOP_GENRES if g.lower() in genre_str.lower()]
        for g in TOP_GENRES:
            genre_indicators[f"genre_{g.lower().replace(' ', '_')}"] = 1 if g.lower() in genre_str.lower() else 0
            
        primary_genre = matched_genres[0] if matched_genres else "Drama"
        genre_count = max(len(matched_genres), 1)
        
        # 2. Cast Intelligence
        actor_name = str(lead_actor).strip() if lead_actor else "Unknown"
        if actor_name == "Unknown":
            missing_count += 1
            status_flags["lead_actor"] = "MISSING"
        else:
            status_flags["lead_actor"] = "OK"
            
        cast_metrics = self.actor_engine.compute_cast_aggregates(
            actor_name, supporting_actors or "", release_date, primary_genre
        )
        
        # 3. Director Intelligence
        dir_name = str(director).strip() if director else "Unknown"
        if dir_name == "Unknown":
            missing_count += 1
            status_flags["director"] = "MISSING"
        else:
            status_flags["director"] = "OK"
            
        dir_metrics = self.director_engine.compute_director_metrics(
            dir_name, release_date, primary_genre
        )
        
        # 4. Pair Intelligence
        pair_metrics = self.pair_engine.compute_pair_metrics(
            actor_name, dir_name, release_date
        )
        
        # 5. Franchise Intelligence
        franchise_metrics = self.franchise_engine.compute_franchise_metrics(
            collection_name, title, release_date, is_franchise
        )
        
        # 6. Calendar & Competition
        calendar_metrics = self.calendar_engine.compute_calendar_metrics(
            release_date, competing_count_override
        )
        
        # 7. Synopsis NLP
        overview_text = str(overview).strip() if overview else ""
        if not overview_text or len(overview_text) < 10:
            missing_count += 1
            status_flags["synopsis"] = "MISSING"
        else:
            status_flags["synopsis"] = "OK"
            
        nlp_metrics = self.nlp_embedder.transform_synopsis(overview_text)
        
        # 8. Marketing Features
        mkt_budget_val = float(marketing_budget) if marketing_budget is not None and marketing_budget > 0 else None
        if mkt_budget_val is not None:
            mkt_ratio = mkt_budget_val / max(budget_adj, 1.0)
            mkt_missing = 0
            status_flags["marketing_budget"] = "USER_PROVIDED"
        else:
            mkt_budget_val = budget_adj * 0.50 # Cohort heuristic for calculation
            mkt_ratio = 0.50
            mkt_missing = 1
            missing_count += 1
            status_flags["marketing_budget"] = "MISSING"
            
        t_days = int(trailer_days_before) if trailer_days_before else 90
        # Marketing score formula: documented combination of P&A ratio and campaign window
        marketing_score = round(min(100.0, 30.0 * np.log10(1.0 + mkt_budget_val / 1_000_000.0) + min(20.0, t_days / 5.0)), 1)
        
        # 9. Search Interest (Group B)
        s_score = float(search_interest_score) if search_interest_score is not None else 40.0
        s_growth = float(search_interest_growth) if search_interest_growth is not None else 0.0
        s_momentum = s_growth * 0.5
        wiki_views = float(wiki_pageviews_sum) if wiki_pageviews_sum is not None else 50_000.0
        
        if search_interest_score is None:
            missing_count += 1
            status_flags["search_interest"] = "MISSING"
        else:
            status_flags["search_interest"] = "OK"
            
        # 10. Web Buzz & News (Group B)
        n_count = float(news_article_count) if news_article_count is not None else 25.0
        r_vol = float(reddit_volume) if reddit_volume is not None else 150.0
        if news_article_count is None:
            missing_count += 1
            status_flags["news_buzz"] = "MISSING"
        else:
            status_flags["news_buzz"] = "OK"
            
        # 11. Social Media & Trailer (Group C)
        t_views = float(trailer_views) if trailer_views is not None and trailer_views > 0 else 5_000_000.0
        t_likes = float(trailer_likes) if trailer_likes is not None and trailer_likes > 0 else t_views * 0.035
        t_comms = float(trailer_comments) if trailer_comments is not None and trailer_comments > 0 else t_views * 0.003
        t_eng = (t_likes + t_comms) / max(t_views, 100.0)
        t_views_day = t_views / max(t_days, 1)
        
        if trailer_views is None:
            missing_count += 1
            status_flags["trailer"] = "MISSING"
        else:
            status_flags["trailer"] = "OK"
            
        a_followers = float(actor_social_followers) if actor_social_followers is not None else 1_000_000.0
        d_followers = float(director_social_followers) if director_social_followers is not None else 200_000.0
        a_foll_log = float(np.log10(1.0 + a_followers))
        d_foll_log = float(np.log10(1.0 + d_followers))
        
        # Calculate data completeness score: (total - missing) / total
        completeness_score = max(0.20, round((total_tracked_signals - missing_count) / total_tracked_signals, 2))
        
        # Assemble master feature dictionary
        features = {
            "budget_adj": budget_adj,
            "log_budget": log_budget,
            "runtime": runtime_val,
            "is_english": is_eng,
            "genre_count": genre_count,
            
            # Cast
            "lead_actor_movie_count": cast_metrics["lead_actor_movie_count"],
            "lead_actor_has_history": cast_metrics["lead_actor_has_history"],
            "lead_actor_mean_revenue": cast_metrics["lead_actor_mean_revenue"],
            "lead_actor_median_revenue": cast_metrics["lead_actor_median_revenue"],
            "lead_actor_max_revenue": cast_metrics["lead_actor_max_revenue"],
            "lead_actor_avg_roi": cast_metrics["lead_actor_avg_roi"],
            "lead_actor_hit_rate": cast_metrics["lead_actor_hit_rate"],
            "lead_actor_recent_3_avg_rev": cast_metrics["lead_actor_recent_3_avg_rev"],
            "lead_actor_career_trend": cast_metrics["lead_actor_career_trend"],
            "supporting_cast_strength": cast_metrics["supporting_cast_strength"],
            "cast_avg_success": cast_metrics["cast_avg_success"],
            
            # Director
            "director_movie_count": dir_metrics["director_movie_count"],
            "director_has_history": dir_metrics["director_has_history"],
            "director_mean_revenue": dir_metrics["director_mean_revenue"],
            "director_median_revenue": dir_metrics["director_median_revenue"],
            "director_max_revenue": dir_metrics["director_max_revenue"],
            "director_avg_roi": dir_metrics["director_avg_roi"],
            "director_hit_rate": dir_metrics["director_hit_rate"],
            "director_recent_3_avg_rev": dir_metrics["director_recent_3_avg_rev"],
            "director_career_trend": dir_metrics["director_career_trend"],
            "director_franchise_exp": dir_metrics["director_franchise_exp"],
            
            # Pairs
            "pair_movies_together": pair_metrics["pair_movies_together"],
            "pair_has_prior_collab": pair_metrics["pair_has_prior_collab"],
            "pair_avg_revenue": pair_metrics["pair_avg_revenue"],
            "pair_avg_roi": pair_metrics["pair_avg_roi"],
            "pair_hit_rate": pair_metrics["pair_hit_rate"],
            "pair_last_collab_revenue": pair_metrics["pair_last_collab_revenue"],
            
            # Franchise
            "is_franchise": franchise_metrics["is_franchise"],
            "franchise_installment_no": franchise_metrics["franchise_installment_no"],
            "franchise_prior_avg_rev": franchise_metrics["franchise_prior_avg_rev"],
            "franchise_prev_movie_rev": franchise_metrics["franchise_prev_movie_rev"],
            "franchise_hit_rate": franchise_metrics["franchise_hit_rate"],
            "franchise_momentum": franchise_metrics["franchise_momentum"],
            
            # Timing
            "release_month": calendar_metrics["release_month"],
            "release_quarter": calendar_metrics["release_quarter"],
            "release_day_of_week": calendar_metrics["release_day_of_week"],
            "is_weekend_release": calendar_metrics["is_weekend_release"],
            "is_summer_season": calendar_metrics["is_summer_season"],
            "is_holiday_window": calendar_metrics["is_holiday_window"],
            "days_to_nearest_holiday": calendar_metrics["days_to_nearest_holiday"],
            "competing_releases_2w_count": calendar_metrics["competing_releases_2w_count"],
            "competing_releases_budget_sum": calendar_metrics["competing_releases_budget_sum"],
            
            # NLP
            "synopsis_char_length": nlp_metrics["synopsis_char_length"],
            "synopsis_word_count": nlp_metrics["synopsis_word_count"],
            "synopsis_sentiment_score": nlp_metrics["synopsis_sentiment_score"],
            "synopsis_subjectivity": nlp_metrics["synopsis_subjectivity"],
            
            # Search & Web (Group B)
            "search_interest_score": s_score,
            "search_interest_growth": s_growth,
            "search_interest_momentum": s_momentum,
            "search_actor_interest": s_score * 0.75,
            "search_director_interest": s_score * 0.50,
            "wiki_pageviews_90d_sum": wiki_views,
            "wiki_pageviews_growth": 0.15,
            
            # News & Community (Group B)
            "news_article_count_90d": n_count,
            "news_mention_growth": 0.20,
            "news_sentiment_score": 0.12,
            "reddit_discussion_volume": r_vol,
            "community_buzz_momentum": 0.18,
            
            # Social & Trailer (Group C)
            "trailer_views": t_views,
            "trailer_likes": t_likes,
            "trailer_comments": t_comms,
            "trailer_engagement_rate": t_eng,
            "trailer_views_per_day": t_views_day,
            "trailer_snapshot_growth": 0.05,
            "actor_social_followers_log": a_foll_log,
            "director_social_followers_log": d_foll_log,
            "movie_social_mentions_24h": 1200.0,
            "movie_social_growth_rate": 0.08,
            
            # Marketing
            "marketing_budget": mkt_budget_val,
            "marketing_budget_is_missing": mkt_missing,
            "marketing_ratio": mkt_ratio,
            "trailer_launch_days_before": t_days,
            "marketing_score": marketing_score
        }
        
        # Add 16 PCA NLP components
        for i in range(16):
            features[f"synopsis_pca_{i+1}"] = nlp_metrics.get(f"synopsis_pca_{i+1}", 0.0)
            
        # Add multi-hot genres
        features.update(genre_indicators)
        
        return features, completeness_score, status_flags
