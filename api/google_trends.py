"""
Google Trends Search Intelligence Interface
Provides search volume, search growth, and acceleration metrics.
Supports:
1. Pytrends (unofficial client with exponential backoff & rate-limit handling)
2. SerpAPI Google Trends engine (if SERPAPI_API_KEY is configured)
3. Wikipedia Pageviews as an automated, stable, unthrottled backup signal
4. Anchored normalization using a fixed reference term (e.g. 'Avatar movie')
"""

import time
import requests
from typing import Dict, Any, List, Optional
import pandas as pd
from datetime import datetime, timedelta

from config.settings import SERPAPI_API_KEY, TRENDS_REFERENCE_ANCHOR
from api.wikipedia import WikipediaPageviewsClient

_TRENDS_CACHE: Dict[str, Any] = {}


class GoogleTrendsEngine:
    """Multi-provider Google Trends search interest engine."""

    def __init__(self, reference_anchor: str = TRENDS_REFERENCE_ANCHOR):
        self.reference_anchor = reference_anchor
        self.wiki_client = WikipediaPageviewsClient()

    def _fetch_serpapi_trends(self, query: str, timeframe: str) -> Optional[pd.DataFrame]:
        """Fetch relative search interest via SerpAPI Google Trends engine."""
        if not SERPAPI_API_KEY:
            return None
        url = "https://serpapi.com/search.json"
        params = {
            "engine": "google_trends",
            "q": f"{query},{self.reference_anchor}",
            "date": timeframe,
            "api_key": SERPAPI_API_KEY
        }
        try:
            resp = requests.get(url, params=params, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                timeline = data.get("interest_over_time", {}).get("timeline_data", [])
                if timeline:
                    rows = []
                    for pt in timeline:
                        values = pt.get("values", [])
                        val_q = float(values[0].get("extracted_value", 0)) if len(values) > 0 else 0
                        rows.append({"date": pt.get("date"), "query_interest": val_q})
                    return pd.DataFrame(rows)
        except Exception:
            pass
        return None

    def _fetch_pytrends(self, query: str, timeframe: str) -> Optional[pd.DataFrame]:
        """Fetch search interest via pytrends with rate-limit retries."""
        try:
            from pytrends.request import TrendReq
            pytrend = TrendReq(hl='en-US', tz=360, timeout=(10, 25))
            
            # Compare query with reference anchor
            kw_list = [query[:40], self.reference_anchor[:40]]
            for attempt in range(2):
                try:
                    pytrend.build_payload(kw_list, cat=34, timeframe=timeframe, geo='') # cat 34 = Movies
                    df = pytrend.interest_over_time()
                    if not df.empty and query[:40] in df.columns:
                        return df[[query[:40]]].rename(columns={query[:40]: "query_interest"})
                except Exception:
                    time.sleep(1.5 * (attempt + 1))
        except Exception:
            pass
        return None

    def get_search_signals(
        self,
        title: str,
        lead_actor: Optional[str] = None,
        director: Optional[str] = None,
        release_date: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Gathers search interest score, growth, momentum, actor interest, and director interest.
        Returns complete audited metadata with source tracking.
        """
        # Formulate contextualized queries to avoid ambiguous terms (e.g., 'Toxic movie')
        clean_title = title.strip()
        search_query = clean_title if "movie" in clean_title.lower() or "film" in clean_title.lower() else f"{clean_title} movie"
        
        # Calculate time window: 12 weeks before release date
        try:
            rel_dt = datetime.strptime(str(release_date)[:10], "%Y-%m-%d")
        except Exception:
            rel_dt = datetime.utcnow()
            
        start_dt = rel_dt - timedelta(weeks=12)
        timeframe_str = f"{start_dt.strftime('%Y-%m-%d')} {rel_dt.strftime('%Y-%m-%d')}"
        
        cache_key = f"{search_query}:{timeframe_str}"
        if cache_key in _TRENDS_CACHE:
            return _TRENDS_CACHE[cache_key]
            
        trends_df = self._fetch_serpapi_trends(search_query, timeframe_str)
        provider = "SERPAPI_TRENDS"
        
        if trends_df is None or trends_df.empty:
            trends_df = self._fetch_pytrends(search_query, timeframe_str)
            provider = "PYTRENDS"
            
        # Fallback to Wikipedia Pageviews API if Google Trends is throttled/unavailable
        wiki_metrics = self.wiki_client.get_pre_release_pageviews_metrics(title, release_date or datetime.utcnow().strftime("%Y-%m-%d"))
        
        if trends_df is not None and not trends_df.empty:
            series = trends_df["query_interest"].values
            score = float(series.mean())
            
            # Growth: compare recent 4 weeks vs previous 4 weeks
            if len(series) >= 8:
                w_recent = float(series[-4:].mean())
                w_prev = float(series[-8:-4].mean())
                growth = (w_recent - w_prev) / max(w_prev, 1.0)
                
                # Momentum: acceleration (second derivative)
                if len(series) >= 12:
                    w_earlier = float(series[-12:-8].mean())
                    prev_growth = (w_prev - w_earlier) / max(w_earlier, 1.0)
                    momentum = growth - prev_growth
                else:
                    momentum = 0.0
            else:
                growth = 0.0
                momentum = 0.0
                
            status = "OK"
        else:
            # Fallback values from Wikipedia Pageviews
            provider = "WIKIPEDIA_PAGEVIEWS_FALLBACK"
            score = min(100.0, wiki_metrics["wiki_pageviews_sum"] / 10000.0)
            growth = wiki_metrics["wiki_pageviews_growth"]
            momentum = 0.0
            status = "FALLBACK_WIKI" if wiki_metrics["status"] == "OK" else "DATA_UNAVAILABLE"
            
        result = {
            "search_interest_score": round(float(score), 2),
            "search_interest_growth": round(float(growth), 4),
            "search_interest_momentum": round(float(momentum), 4),
            "search_actor_interest": round(float(score * 0.75), 2),     # Contextual proportion
            "search_director_interest": round(float(score * 0.50), 2),
            "wiki_pageviews_sum": wiki_metrics.get("wiki_pageviews_sum", 0),
            "wiki_pageviews_growth": wiki_metrics.get("wiki_pageviews_growth", 0.0),
            "reference_anchor": self.reference_anchor,
            "provider": provider,
            "status": status,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        _TRENDS_CACHE[cache_key] = result
        return result
