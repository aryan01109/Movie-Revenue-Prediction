"""
Holiday and Theatrical Calendar Intelligence
Tracks major box office holiday corridors (Memorial Day, July 4th, Labor Day,
Thanksgiving, Christmas-New Year, Presidents Day, Martin Luther King Jr. Day).
"""

from datetime import date, datetime
from typing import Tuple, Union
import pandas as pd


def get_major_holidays_for_year(year: int) -> list:
    """
    Returns dates for key theatrical holiday release windows in North America.
    """
    # Specific holiday estimates for given year
    holidays = [
        # New Year's Day
        date(year, 1, 1),
        # MLK Day (approx 3rd Monday of Jan)
        date(year, 1, 18),
        # Valentine's / Presidents Day (mid-Feb)
        date(year, 2, 14),
        # Memorial Day (last Monday in May, approx May 28)
        date(year, 5, 28),
        # Independence Day (July 4)
        date(year, 7, 4),
        # Labor Day (first Monday in September, approx Sep 5)
        date(year, 9, 5),
        # Halloween
        date(year, 10, 31),
        # Thanksgiving (fourth Thursday in November, approx Nov 24)
        date(year, 11, 24),
        # Christmas Day
        date(year, 12, 25),
        # New Year's Eve
        date(year, 12, 31),
    ]
    return holidays


def calculate_holiday_features(dt: Union[str, date, datetime]) -> Tuple[int, int, int]:
    """
    Given a release date, returns:
    - is_holiday_window: 1 if within 5 days of a major holiday, 0 otherwise
    - days_to_nearest_holiday: absolute difference in days to closest holiday
    - is_summer_season: 1 if month in [5, 6, 7, 8], 0 otherwise
    """
    if pd.isna(dt):
        return 0, 30, 0
        
    if isinstance(dt, str):
        try:
            dt = datetime.strptime(str(dt)[:10], "%Y-%m-%d").date()
        except Exception:
            return 0, 30, 0
    elif isinstance(dt, datetime):
        dt = dt.date()
        
    year = dt.year
    holidays = (
        get_major_holidays_for_year(year - 1) +
        get_major_holidays_for_year(year) +
        get_major_holidays_for_year(year + 1)
    )
    
    diffs = [abs((dt - h).days) for h in holidays]
    min_dist = min(diffs) if diffs else 30
    
    is_holiday = 1 if min_dist <= 5 else 0
    is_summer = 1 if dt.month in [5, 6, 7, 8] else 0
    
    return is_holiday, min_dist, is_summer
