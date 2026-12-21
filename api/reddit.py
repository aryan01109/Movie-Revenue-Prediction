"""
Reddit Discussion Intelligence Client
Queries public discussion volume, thread count, and comment momentum
across r/movies and r/boxoffice using official Reddit OAuth or public endpoints.
"""

from datetime import datetime, timedelta
import requests
from typing import Dict, Any, Optional
from config.settings import REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET, REDDIT_USER_AGENT

REDDIT_SEARCH_URL = "https://www.reddit.com/r/movies+boxoffice/search.json"


class RedditBuzzClient:
    """Client for gathering verified Reddit community discussion signals."""

    def __init__(self):
        self.headers = {"User-Agent": REDDIT_USER_AGENT}

    def get_discussion_metrics(self, movie_title: str) -> Dict[str, Any]:
        """
        Searches r/movies and r/boxoffice for discussion threads and comments.
        """
        params = {
            "q": f'"{movie_title}"',
            "restrict_sr": "1",
            "sort": "relevance",
            "limit": "25"
        }
        
        try:
            resp = requests.get(REDDIT_SEARCH_URL, headers=self.headers, params=params, timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                posts = data.get("data", {}).get("children", [])
                
                total_comments = sum(p["data"].get("num_comments", 0) for p in posts)
                total_score = sum(p["data"].get("score", 0) for p in posts)
                thread_count = len(posts)
                
                # Check recent discussion velocity
                cutoff = (datetime.utcnow() - timedelta(days=14)).timestamp()
                recent_comments = sum(
                    p["data"].get("num_comments", 0)
                    for p in posts
                    if p["data"].get("created_utc", 0) >= cutoff
                )
                
                momentum = (recent_comments / max(total_comments - recent_comments, 1.0)) if total_comments > 0 else 0.0
                
                return {
                    "reddit_thread_count": thread_count,
                    "reddit_discussion_volume": total_comments,
                    "reddit_upvote_sum": total_score,
                    "community_buzz_momentum": round(float(momentum), 3),
                    "status": "OK",
                    "source": "REDDIT_PUBLIC_API"
                }
        except Exception:
            pass
            
        return {
            "reddit_thread_count": 0,
            "reddit_discussion_volume": 0,
            "reddit_upvote_sum": 0,
            "community_buzz_momentum": 0.0,
            "status": "DATA_UNAVAILABLE",
            "source": "REDDIT_PUBLIC_API"
        }
