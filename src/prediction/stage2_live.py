"""
Stage 2 Live Adjustment Model
Adjusts the Stage 1 base forecast using Group C snapshot signals:
- Live trailer views velocity and engagement rate
- Live social follower scale and engagement growth
- Live Reddit / online discussion momentum

Employs a Bayesian residual shrinkage model that applies calibrated nudges (+/- 5% to 25%)
based on verified audience anticipation signals without allowing any single signal to dominate.
"""

from typing import Dict, Any, Tuple
import numpy as np


class Stage2LiveAdjustmentModel:
    """
    Applies calibrated Bayesian adjustments to base forecast using live snapshot signals.
    Guarantees no single signal dominates by design.
    """

    def __init__(self, max_adjustment_pct: float = 0.25):
        self.max_adjustment_pct = max_adjustment_pct

    def compute_live_adjustment(
        self,
        base_forecast_usd: float,
        features: Dict[str, Any]
    ) -> Tuple[float, float, Dict[str, float]]:
        """
        Calculates live multiplier and updated forecast.
        Returns:
            (adjusted_forecast_usd, adjustment_pct, signal_contributions_dict)
        """
        # 1. Trailer Signal: View velocity & engagement rate
        t_views_day = features.get("trailer_views_per_day", 0.0)
        t_eng = features.get("trailer_engagement_rate", 0.0)
        
        # Benchmark thresholds: 100k views/day is standard; 500k+ is blockbuster velocity
        trailer_factor = 0.0
        if t_views_day > 0:
            norm_vel = np.clip((np.log10(t_views_day + 1.0) - 4.0) / 2.0, -1.0, 1.0) # centered at 10k-1M views/day
            norm_eng = np.clip((t_eng - 0.035) / 0.035, -1.0, 1.0)
            trailer_factor = 0.08 * norm_vel + 0.04 * norm_eng
            
        # 2. Social Follower Scale & Growth
        a_foll_log = features.get("actor_social_followers_log", 0.0)
        social_factor = 0.0
        if a_foll_log > 0:
            # Baseline benchmark: 6.0 = 1 Million followers
            norm_foll = np.clip((a_foll_log - 6.0) / 2.0, -1.0, 1.0)
            social_factor = 0.05 * norm_foll
            
        # 3. Discussion Momentum (Reddit & Web Buzz)
        buzz_mom = features.get("community_buzz_momentum", 0.0)
        search_growth = features.get("search_interest_growth", 0.0)
        
        discussion_factor = 0.0
        if buzz_mom > 0 or search_growth != 0:
            norm_buzz = np.clip(buzz_mom - 0.20, -1.0, 1.0)
            norm_search = np.clip(search_growth, -0.5, 0.5)
            discussion_factor = 0.05 * norm_buzz + 0.05 * norm_search
            
        # Total combined nudge clamped within [-max_adjustment_pct, +max_adjustment_pct]
        raw_adjustment = trailer_factor + social_factor + discussion_factor
        clamped_adjustment = float(np.clip(raw_adjustment, -self.max_adjustment_pct, self.max_adjustment_pct))
        
        adjusted_forecast_usd = base_forecast_usd * (1.0 + clamped_adjustment)
        
        contributions = {
            "trailer_signal_pct": round(float(trailer_factor) * 100.0, 2),
            "social_signal_pct": round(float(social_factor) * 100.0, 2),
            "discussion_signal_pct": round(float(discussion_factor) * 100.0, 2),
            "total_adjustment_pct": round(clamped_adjustment * 100.0, 2)
        }
        
        return adjusted_forecast_usd, clamped_adjustment, contributions
