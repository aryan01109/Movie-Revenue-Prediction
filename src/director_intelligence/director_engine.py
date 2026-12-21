"""
Director Intelligence Engine
Computes time-aware historical director track records strictly before release date D.
Includes Bayesian shrinkage, career momentum, hit/flop rates, franchise experience, and genre success.
Guarantees NO lookahead leakage.
"""

from datetime import datetime
from typing import Dict, Any, Optional, Union
import numpy as np
import pandas as pd

from config.settings import (
    HIT_ROI_THRESHOLD, FLOP_ROI_THRESHOLD, LEAKAGE_BUFFER_DAYS,
    BAYESIAN_SMOOTHING_PRIOR_WEIGHT
)


class DirectorIntelligenceEngine:
    """Calculates leak-free historical performance metrics for film directors."""

    def __init__(self, historical_df: Optional[pd.DataFrame] = None, default_prior_rev: float = 120_000_000.0):
        self.historical_df = historical_df
        self.default_prior_rev = default_prior_rev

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

    def compute_director_metrics(
        self,
        director_name: str,
        as_of_date: Union[str, datetime],
        primary_genre: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Computes historical director track record using films released strictly before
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

        empty_result = {
            "director_name": director_name,
            "director_movie_count": 0,
            "director_has_history": 0,
            "director_mean_revenue": global_mean_rev,
            "director_median_revenue": global_median_rev,
            "director_max_revenue": 0.0,
            "director_avg_roi": 1.0,
            "director_hit_count": 0,
            "director_flop_count": 0,
            "director_hit_rate": round(1.0 / (0 + BAYESIAN_SMOOTHING_PRIOR_WEIGHT), 3),
            "director_flop_rate": 0.0,
            "director_recent_3_avg_rev": global_mean_rev,
            "director_career_trend": 1.0,
            "director_genre_hit_rate": global_hit_rate,
            "director_franchise_exp": 0
        }
        
        if not director_name or director_name in ["Unknown", "None", ""] or self.historical_df is None or self.historical_df.empty:
            return empty_result
            
        df = self.historical_df
        date_mask = pd.to_datetime(df["release_date"], errors="coerce") < cutoff_date
        dir_clean = str(director_name).strip().lower()
        dir_mask = df["director"].astype(str).str.lower().str.contains(dir_clean, regex=False)
        
        dir_films = df[date_mask & dir_mask].sort_values("release_date").copy()
        n_films = len(dir_films)
        
        if n_films == 0:
            return empty_result
            
        rev_col = "revenue_adj" if "revenue_adj" in dir_films.columns else "revenue"
        bud_col = "budget_adj" if "budget_adj" in dir_films.columns else "budget"
        
        revs = dir_films[rev_col].values
        budgets = dir_films[bud_col].clip(lower=100_000).values
        rois = revs / budgets
        
        hits = int((rois >= HIT_ROI_THRESHOLD).sum())
        flops = int((rois < FLOP_ROI_THRESHOLD).sum())
        
        # Bayesian smoothing for mean revenue
        raw_mean = float(np.mean(revs))
        m = BAYESIAN_SMOOTHING_PRIOR_WEIGHT
        smoothed_mean = (n_films * raw_mean + m * global_mean_rev) / (n_films + m)
        smoothed_hit_rate = (hits + 1.0) / (n_films + m)
        
        recent_3 = revs[-3:]
        recent_3_avg = float(np.mean(recent_3))
        career_trend = recent_3_avg / max(smoothed_mean, 1.0)
        
        genre_hit_rate = smoothed_hit_rate
        if primary_genre and "genres_clean" in dir_films.columns:
            genre_films = dir_films[dir_films["genres_clean"].astype(str).str.contains(primary_genre, case=False, regex=False)]
            if len(genre_films) > 0:
                g_rois = genre_films[rev_col].values / genre_films[bud_col].clip(lower=100_000).values
                genre_hit_rate = (int((g_rois >= HIT_ROI_THRESHOLD).sum()) + 1.0) / (len(genre_films) + 2.0)
                
        franchise_exp = int(dir_films.get("is_franchise", pd.Series([0]*n_films)).sum())
        
        return {
            "director_name": director_name,
            "director_movie_count": n_films,
            "director_has_history": 1,
            "director_mean_revenue": round(smoothed_mean, 2),
            "director_median_revenue": round(float(np.median(revs)), 2),
            "director_max_revenue": round(float(np.max(revs)), 2),
            "director_avg_roi": round(float(np.mean(rois)), 2),
            "director_hit_count": hits,
            "director_flop_count": flops,
            "director_hit_rate": round(float(smoothed_hit_rate), 3),
            "director_flop_rate": round(flops / n_films, 3),
            "director_recent_3_avg_rev": round(recent_3_avg, 2),
            "director_career_trend": round(float(career_trend), 3),
            "director_genre_hit_rate": round(float(genre_hit_rate), 3),
            "director_franchise_exp": franchise_exp
        }
