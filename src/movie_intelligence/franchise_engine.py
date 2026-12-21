"""
Franchise and IP Lineage Intelligence Engine
Tracks franchise track record, sequel momentum, and installment position strictly before release date D.
"""

from datetime import datetime
from typing import Dict, Any, Optional, Union
import numpy as np
import pandas as pd

from config.settings import HIT_ROI_THRESHOLD, LEAKAGE_BUFFER_DAYS


class FranchiseIntelligenceEngine:
    """Calculates leak-free franchise metrics."""

    def __init__(self, historical_df: Optional[pd.DataFrame] = None):
        self.historical_df = historical_df
        self._global_franchise_avg = 350_000_000.0

    def compute_franchise_metrics(
        self,
        collection_name: Optional[str],
        title: str,
        as_of_date: Union[str, datetime],
        is_franchise_declared: bool = False
    ) -> Dict[str, Any]:
        """
        Computes franchise history strictly before (as_of_date - LEAKAGE_BUFFER_DAYS).
        """
        # Default for original standalone IP
        if not is_franchise_declared and (not collection_name or collection_name in ["", "None"]):
            return {
                "is_franchise": 0,
                "franchise_installment_no": 1,
                "franchise_prior_avg_rev": 0.0,
                "franchise_prev_movie_rev": 0.0,
                "franchise_hit_rate": 0.35,
                "franchise_momentum": 1.0,
                "franchise_history_missing": 1
            }
            
        try:
            if isinstance(as_of_date, str):
                target_dt = pd.to_datetime(str(as_of_date)[:10])
            else:
                target_dt = pd.to_datetime(as_of_date)
        except Exception:
            target_dt = pd.Timestamp.now()
            
        cutoff_date = target_dt - pd.Timedelta(days=LEAKAGE_BUFFER_DAYS)
        
        if self.historical_df is None or self.historical_df.empty:
            return {
                "is_franchise": 1,
                "franchise_installment_no": 2,
                "franchise_prior_avg_rev": self._global_franchise_avg,
                "franchise_prev_movie_rev": self._global_franchise_avg,
                "franchise_hit_rate": 0.65,
                "franchise_momentum": 1.0,
                "franchise_history_missing": 0
            }
            
        df = self.historical_df
        date_mask = pd.to_datetime(df["release_date"], errors="coerce") < cutoff_date
        
        c_name = str(collection_name).strip().lower() if collection_name else ""
        t_clean = str(title).strip().lower()
        
        # Match collection name or title lineage (e.g. "Avengers", "Harry Potter", "Fast & Furious")
        col_mask = pd.Series([False] * len(df))
        if c_name:
            col_mask = df["collection_name"].astype(str).str.lower().str.contains(c_name, regex=False)
        else:
            # Fallback heuristic: check if prior titles share the first 2 words
            words = t_clean.split()
            if len(words) >= 2:
                prefix = " ".join(words[:2])
                col_mask = df["title"].astype(str).str.lower().str.startswith(prefix)
                
        prior_films = df[date_mask & col_mask].sort_values("release_date").copy()
        n_priors = len(prior_films)
        
        if n_priors == 0:
            return {
                "is_franchise": 1,
                "franchise_installment_no": 1,
                "franchise_prior_avg_rev": self._global_franchise_avg,
                "franchise_prev_movie_rev": self._global_franchise_avg,
                "franchise_hit_rate": 0.50,
                "franchise_momentum": 1.0,
                "franchise_history_missing": 0
            }
            
        rev_col = "revenue_adj" if "revenue_adj" in prior_films.columns else "revenue"
        bud_col = "budget_adj" if "budget_adj" in prior_films.columns else "budget"
        
        revs = prior_films[rev_col].values
        budgets = prior_films[bud_col].clip(lower=100_000).values
        rois = revs / budgets
        
        avg_rev = float(np.mean(revs))
        prev_rev = float(revs[-1])
        hits = int((rois >= HIT_ROI_THRESHOLD).sum())
        hit_rate = (hits + 1.0) / (n_priors + 2.0)
        momentum = prev_rev / max(avg_rev, 1.0)
        
        return {
            "is_franchise": 1,
            "franchise_installment_no": n_priors + 1,
            "franchise_prior_avg_rev": round(avg_rev, 2),
            "franchise_prev_movie_rev": round(prev_rev, 2),
            "franchise_hit_rate": round(float(hit_rate), 3),
            "franchise_momentum": round(float(momentum), 3),
            "franchise_history_missing": 0
        }
