"""
Calendar and Competition Intelligence Engine
Computes temporal release timing, seasonal flags, holiday proximity,
and theatrical marketplace competition within +/- 2 weeks.
"""

from datetime import datetime, timedelta
from typing import Dict, Any, Optional, Union
import pandas as pd

from config.holidays import calculate_holiday_features


class CalendarIntelligenceEngine:
    """Computes release timing and competition metrics."""

    def __init__(self, historical_df: Optional[pd.DataFrame] = None):
        self.historical_df = historical_df

    def compute_calendar_metrics(
        self,
        release_date: Union[str, datetime],
        competing_count_override: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Computes weekday, season, holiday proximity, and competing release volume.
        """
        try:
            if isinstance(release_date, str):
                dt = pd.to_datetime(str(release_date)[:10])
            else:
                dt = pd.to_datetime(release_date)
        except Exception:
            dt = pd.Timestamp.now()
            
        month = int(dt.month)
        quarter = int((month - 1) // 3 + 1)
        day_of_week = int(dt.dayofweek)
        is_weekend = 1 if day_of_week in [4, 5, 6] else 0 # Fri, Sat, Sun
        
        is_holiday, days_to_holiday, is_summer = calculate_holiday_features(dt.to_pydatetime().date())
        
        # Calculate competing releases within +/- 14 days in historical DB
        comp_count = 0
        comp_budget_sum = 0.0
        
        if competing_count_override is not None:
            comp_count = int(competing_count_override)
            comp_budget_sum = comp_count * 50_000_000.0
        elif self.historical_df is not None and not self.historical_df.empty:
            start_w = dt - pd.Timedelta(days=14)
            end_w = dt + pd.Timedelta(days=14)
            df = self.historical_df
            dates = pd.to_datetime(df["release_date"], errors="coerce")
            comp_mask = (dates >= start_w) & (dates <= end_w)
            comp_count = int(comp_mask.sum())
            bud_col = "budget_adj" if "budget_adj" in df.columns else "budget"
            comp_budget_sum = float(df.loc[comp_mask, bud_col].sum())
            
        return {
            "release_month": month,
            "release_quarter": quarter,
            "release_day_of_week": day_of_week,
            "is_weekend_release": is_weekend,
            "is_summer_season": is_summer,
            "is_holiday_window": is_holiday,
            "days_to_nearest_holiday": days_to_holiday,
            "competing_releases_2w_count": comp_count,
            "competing_releases_budget_sum": comp_budget_sum
        }
