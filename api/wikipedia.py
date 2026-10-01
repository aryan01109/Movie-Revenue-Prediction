"""
Wikipedia Pageviews API Client
Retrieves daily pageviews for movie titles, actors, and directors
via the official Wikimedia REST API. Free, stable, no API key required.
"""

from datetime import datetime, timedelta
import urllib.parse
import requests
from typing import Dict, Any, Optional, List

WIKI_API_BASE = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/all-agents"

_WIKI_CACHE: Dict[str, Any] = {}


class WikipediaPageviewsClient:
    """Client for Wikimedia Pageviews API."""

    def __init__(self, user_agent: str = "MovieRevenueIntelligenceAI/1.0 (contact: research@movierevenue.ai)"):
        self.headers = {"User-Agent": user_agent}

    def _normalize_title(self, title: str) -> str:
        """Converts human title to Wikipedia slug format."""
        slug = title.strip().replace(" ", "_")
        return urllib.parse.quote(slug, safe="()_")

    def get_daily_views(self, article_title: str, start_date: str, end_date: str) -> List[Dict[str, Any]]:
        """
        Fetches daily pageviews between start_date and end_date (format YYYYMMDD).
        """
        article_slug = self._normalize_title(article_title)
        cache_key = f"{article_slug}:{start_date}:{end_date}"
        if cache_key in _WIKI_CACHE:
            return _WIKI_CACHE[cache_key]
            
        url = f"{WIKI_API_BASE}/{article_slug}/daily/{start_date}/{end_date}"
        
        try:
            resp = requests.get(url, headers=self.headers, timeout=5)
            if resp.status_code == 200:
                items = resp.json().get("items", [])
                _WIKI_CACHE[cache_key] = items
                return items
            elif resp.status_code == 404:
                # Try with "(film)" suffix if plain title 404s
                if not article_title.endswith("film)") and not article_title.endswith("movie)"):
                    alt_slug = self._normalize_title(f"{article_title} (film)")
                    alt_url = f"{WIKI_API_BASE}/{alt_slug}/daily/{start_date}/{end_date}"
                    alt_resp = requests.get(alt_url, headers=self.headers, timeout=5)
                    if alt_resp.status_code == 200:
                        items = alt_resp.json().get("items", [])
                        _WIKI_CACHE[cache_key] = items
                        return items
        except Exception:
            pass
        return []

    def get_pre_release_pageviews_metrics(self, article_title: str, release_date: str, days: int = 90) -> Dict[str, Any]:
        """
        Calculates 90-day cumulative pageviews, last 30-day velocity, and momentum before release_date.
        """
        try:
            rel_dt = datetime.strptime(str(release_date)[:10], "%Y-%m-%d")
        except Exception:
            rel_dt = datetime.utcnow()
            
        start_dt = rel_dt - timedelta(days=days)
        end_dt = rel_dt
        
        start_str = start_dt.strftime("%Y%m%d")
        end_str = end_dt.strftime("%Y%m%d")
        
        daily_items = self.get_daily_views(article_title, start_str, end_str)
        if not daily_items:
            return {
                "wiki_pageviews_sum": 0,
                "wiki_pageviews_growth": 0.0,
                "wiki_daily_avg": 0.0,
                "status": "DATA_UNAVAILABLE"
            }
            
        views = [item.get("views", 0) for item in daily_items]
        total_views = sum(views)
        
        # Growth: compare last 30 days with preceding 60 days
        if len(views) >= 45:
            last_30 = sum(views[-30:])
            prior_window = sum(views[:-30]) / max(len(views[:-30]), 1) * 30.0
            growth = (last_30 - prior_window) / max(prior_window, 1.0)
        else:
            growth = 0.0
            
        return {
            "wiki_pageviews_sum": total_views,
            "wiki_pageviews_growth": round(float(growth), 4),
            "wiki_daily_avg": round(total_views / max(len(views), 1), 1),
            "status": "OK"
        }
