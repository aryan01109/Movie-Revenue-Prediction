"""
Actor Intelligence Engine
Computes time-aware historical actor performance metrics strictly before release date D.
Includes Bayesian shrinkage, career momentum trends, hit/flop rates, and genre success.
Guarantees NO lookahead leakage.
"""

from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Union
import numpy as np
import pandas as pd

from config.settings import (
    HIT_ROI_THRESHOLD, FLOP_ROI_THRESHOLD, LEAKAGE_BUFFER_DAYS,
    BAYESIAN_SMOOTHING_PRIOR_WEIGHT
)


class ActorIntelligenceEngine:
    """Calculates leak-free historical metrics for lead and supporting cast."""

    def __init__(self, historical_df: Optional[pd.DataFrame] = None, default_prior_rev: float = 120_000_000.0):
        self.historical_df = historical_df
        self.default_prior_rev = default_prior_rev
<<<<<<< HEAD
        self._global_median_rev = 70_000_000.0
=======
>>>>>>> 712e0b2a6ff1ebcc019c0436ed6380bb6418ff34

    def _get_time_aware_global_stats(self, cutoff_date: pd.Timestamp):
        """Calculates global benchmarks using ONLY films released strictly before cutoff_date."""
        if self.historical_df is None or self.historical_df.empty:
            return self.default_prior_rev, 70_000_000.0, 0.35
            
        rev_col = "revenue_adj" if "revenue_adj" in self.historical_df.columns else "revenue"
        bud_col = "budget_adj" if "budget_adj" in self.historical_df.columns else "budget"
        
        date_mask = pd.to_datetime(self.historical_df["release_date"], errors="coerce") < cutoff_date
        past_df = self.historical_df[date_mask]
        
        if past_df.empty:
            return self.default_prior_rev, 70_000_000.0, 0.35
            
        valid_rev = past_df[rev_col].dropna()
        mean_rev = float(valid_rev.mean()) if not valid_rev.empty else self.default_prior_rev
        med_rev = float(valid_rev.median()) if not valid_rev.empty else 70_000_000.0
        
        rois = past_df[rev_col] / past_df[bud_col].clip(lower=100000)
        hit_rate = float((rois >= HIT_ROI_THRESHOLD).mean()) if not rois.empty else 0.35
        
        return mean_rev, med_rev, hit_rate

    def compute_actor_metrics(
        self,
        actor_name: str,
        as_of_date: Union[str, datetime],
        primary_genre: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Computes historical actor metrics using ONLY films released strictly before
        (as_of_date - LEAKAGE_BUFFER_DAYS).
        """
        try:
            if isinstance(as_of_date, str):
                target_dt = pd.to_datetime(str(as_of_date)[:10])
            else:
                target_dt = pd.to_datetime(as_of_date)
        except Exception:
            target_dt = pd.Timestamp.now()
            
        cutoff_date = target_dt - pd.Timedelta(days=LEAKAGE_BUFFER_DAYS)
        global_mean_rev, global_median_rev, global_hit_rate = self._get_time_aware_global_stats(cutoff_date)

        # Default missing/debut values
        empty_result = {
            "actor_name": actor_name,
            "lead_actor_movie_count": 0,
            "lead_actor_has_history": 0,
            "lead_actor_mean_revenue": global_mean_rev,
            "lead_actor_median_revenue": global_median_rev,
            "lead_actor_max_revenue": 0.0,
            "lead_actor_avg_roi": 1.0,
            "lead_actor_hit_count": 0,
            "lead_actor_flop_count": 0,
            "lead_actor_hit_rate": round(1.0 / (0 + BAYESIAN_SMOOTHING_PRIOR_WEIGHT), 3),
            "lead_actor_flop_rate": 0.0,
            "lead_actor_recent_3_avg_rev": global_mean_rev,
            "lead_actor_career_trend": 1.0,
            "lead_actor_genre_hit_rate": global_hit_rate
        }
        
        if not actor_name or actor_name in ["Unknown", "None", ""] or self.historical_df is None or self.historical_df.empty:
            return empty_result
            
        # Filter strictly before cutoff date to prevent leakage
        df = self.historical_df
        date_mask = pd.to_datetime(df["release_date"], errors="coerce") < cutoff_date
        
        # Match actor in lead_actor or supporting_actors column
        actor_clean = str(actor_name).strip().lower()
        actor_mask = (
            df["lead_actor"].astype(str).str.lower().str.contains(actor_clean, regex=False) |
            df["supporting_actors"].astype(str).str.lower().str.contains(actor_clean, regex=False)
        )
        
        actor_films = df[date_mask & actor_mask].sort_values("release_date").copy()
        n_films = len(actor_films)
        
        if n_films == 0:
            return empty_result
            
        rev_col = "revenue_adj" if "revenue_adj" in actor_films.columns else "revenue"
        bud_col = "budget_adj" if "budget_adj" in actor_films.columns else "budget"
        
        revs = actor_films[rev_col].values
        budgets = actor_films[bud_col].clip(lower=100_000).values
        rois = revs / budgets
        
        hits = int((rois >= HIT_ROI_THRESHOLD).sum())
        flops = int((rois < FLOP_ROI_THRESHOLD).sum())
        
        # Bayesian smoothing for mean revenue
        # Weighted combination of observed mean and global prior
        raw_mean = float(np.mean(revs))
        m = BAYESIAN_SMOOTHING_PRIOR_WEIGHT
        smoothed_mean = (n_films * raw_mean + m * global_mean_rev) / (n_films + m)
        
        # Bayesian smoothed hit rate: (hits + alpha) / (total + alpha + beta)
        smoothed_hit_rate = (hits + 1.0) / (n_films + m)
        
        # Recent 3 films performance
        recent_3 = revs[-3:]
        recent_3_avg = float(np.mean(recent_3))
        career_trend = recent_3_avg / max(smoothed_mean, 1.0)
        
        # Genre specific hit rate
        genre_hit_rate = smoothed_hit_rate
        if primary_genre and "genres_clean" in actor_films.columns:
            genre_films = actor_films[actor_films["genres_clean"].astype(str).str.contains(primary_genre, case=False, regex=False)]
            if len(genre_films) > 0:
                g_rois = genre_films[rev_col].values / genre_films[bud_col].clip(lower=100_000).values
                genre_hit_rate = (int((g_rois >= HIT_ROI_THRESHOLD).sum()) + 1.0) / (len(genre_films) + 2.0)
                
        return {
            "actor_name": actor_name,
            "lead_actor_movie_count": n_films,
            "lead_actor_has_history": 1,
            "lead_actor_mean_revenue": round(smoothed_mean, 2),
            "lead_actor_median_revenue": round(float(np.median(revs)), 2),
            "lead_actor_max_revenue": round(float(np.max(revs)), 2),
            "lead_actor_avg_roi": round(float(np.mean(rois)), 2),
            "lead_actor_hit_count": hits,
            "lead_actor_flop_count": flops,
            "lead_actor_hit_rate": round(float(smoothed_hit_rate), 3),
            "lead_actor_flop_rate": round(flops / n_films, 3),
            "lead_actor_recent_3_avg_rev": round(recent_3_avg, 2),
            "lead_actor_career_trend": round(float(career_trend), 3),
            "lead_actor_genre_hit_rate": round(float(genre_hit_rate), 3)
        }

    def compute_cast_aggregates(
        self,
        lead_actor: str,
        supporting_actors: Union[str, List[str]],
        as_of_date: Union[str, datetime],
        primary_genre: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Computes aggregate metrics across lead actor and top supporting actors.
        """
        lead_metrics = self.compute_actor_metrics(lead_actor, as_of_date, primary_genre)
        
        if isinstance(supporting_actors, str):
            sup_list = [s.strip() for s in supporting_actors.split(",") if s.strip()]
        else:
            sup_list = supporting_actors or []
            
        sup_metrics_list = [
            self.compute_actor_metrics(s, as_of_date, primary_genre)
            for s in sup_list[:4]
        ]
        
        if sup_metrics_list:
            sup_strengths = [m["lead_actor_mean_revenue"] for m in sup_metrics_list]
            supporting_cast_strength = float(np.mean(sup_strengths))
            all_hit_rates = [lead_metrics["lead_actor_hit_rate"]] + [m["lead_actor_hit_rate"] for m in sup_metrics_list]
            cast_avg_success = float(np.mean(all_hit_rates))
        else:
<<<<<<< HEAD
            supporting_cast_strength = getattr(self, "_global_median_rev", 70_000_000.0)
=======
            supporting_cast_strength = self._global_median_rev
>>>>>>> 712e0b2a6ff1ebcc019c0436ed6380bb6418ff34
            cast_avg_success = lead_metrics["lead_actor_hit_rate"]
            
        lead_metrics["supporting_cast_strength"] = round(supporting_cast_strength, 2)
        lead_metrics["cast_avg_success"] = round(cast_avg_success, 3)
        return lead_metrics
