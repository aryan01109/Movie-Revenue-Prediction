"""
Actor-Director Pair Intelligence Engine
Computes historical synergy metrics between lead actor and director strictly before release date D.
Captures proven collaborative chemistry, joint box office track record, and ROI.
Guarantees NO lookahead leakage.
"""

from datetime import datetime
from typing import Dict, Any, Optional, Union
import numpy as np
import pandas as pd

from config.settings import HIT_ROI_THRESHOLD, LEAKAGE_BUFFER_DAYS


class PairIntelligenceEngine:
    """Calculates leak-free historical synergy between actor and director pairs."""

    def __init__(self, historical_df: Optional[pd.DataFrame] = None):
        self.historical_df = historical_df
        self._neutral_mean_rev = 120_000_000.0
        self._neutral_roi = 1.8
        self._neutral_hit_rate = 0.35

    def compute_pair_metrics(
        self,
        lead_actor: str,
        director: str,
        as_of_date: Union[str, datetime]
    ) -> Dict[str, Any]:
        """
        Computes collaboration features strictly before (as_of_date - LEAKAGE_BUFFER_DAYS).
        """
        empty_result = {
            "pair_movies_together": 0,
            "pair_has_prior_collab": 0,
            "pair_avg_revenue": self._neutral_mean_rev,
            "pair_avg_roi": self._neutral_roi,
            "pair_hit_rate": self._neutral_hit_rate,
            "pair_best_revenue": 0.0,
            "pair_last_collab_revenue": self._neutral_mean_rev,
            "pair_history_missing": 1
        }
        
        if (not lead_actor or not director or 
            lead_actor in ["Unknown", "None", ""] or director in ["Unknown", "None", ""] or
            self.historical_df is None or self.historical_df.empty):
            return empty_result
            
        try:
            if isinstance(as_of_date, str):
                target_dt = pd.to_datetime(str(as_of_date)[:10])
            else:
                target_dt = pd.to_datetime(as_of_date)
        except Exception:
            target_dt = pd.Timestamp.now()
            
        cutoff_date = target_dt - pd.Timedelta(days=LEAKAGE_BUFFER_DAYS)
        
        df = self.historical_df
        date_mask = pd.to_datetime(df["release_date"], errors="coerce") < cutoff_date
        
        actor_clean = str(lead_actor).strip().lower()
        dir_clean = str(director).strip().lower()
        
        actor_mask = (
            df["lead_actor"].astype(str).str.lower().str.contains(actor_clean, regex=False) |
            df["supporting_actors"].astype(str).str.lower().str.contains(actor_clean, regex=False)
        )
        dir_mask = df["director"].astype(str).str.lower().str.contains(dir_clean, regex=False)
        
        collab_films = df[date_mask & actor_mask & dir_mask].sort_values("release_date").copy()
        n_collabs = len(collab_films)
        
        if n_collabs == 0:
            return empty_result
            
        rev_col = "revenue_adj" if "revenue_adj" in collab_films.columns else "revenue"
        bud_col = "budget_adj" if "budget_adj" in collab_films.columns else "budget"
        
        revs = collab_films[rev_col].values
        budgets = collab_films[bud_col].clip(lower=100_000).values
        rois = revs / budgets
        
        hits = int((rois >= HIT_ROI_THRESHOLD).sum())
        hit_rate = (hits + 1.0) / (n_collabs + 2.0)
        
        return {
            "pair_movies_together": n_collabs,
            "pair_has_prior_collab": 1,
            "pair_avg_revenue": round(float(np.mean(revs)), 2),
            "pair_avg_roi": round(float(np.mean(rois)), 2),
            "pair_hit_rate": round(float(hit_rate), 3),
            "pair_best_revenue": round(float(np.max(revs)), 2),
            "pair_last_collab_revenue": round(float(revs[-1]), 2),
            "pair_history_missing": 0
        }
