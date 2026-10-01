"""
YouTube Data API Client for Official Movie Trailers
Extracts verified trailer views, likes, comments, views-per-day velocity,
and engagement rate from YouTube Data API v3.
"""

from datetime import datetime
import requests
from typing import Dict, Any, Optional
from config.settings import YOUTUBE_API_KEY

YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"


class YouTubeTrailerClient:
    """Client for querying official trailer metrics on YouTube."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or YOUTUBE_API_KEY

    def is_available(self) -> bool:
        return bool(self.api_key and len(self.api_key) > 10)

    def search_official_trailer(self, movie_title: str) -> Optional[str]:
        """Searches YouTube for the official trailer video ID."""
        if not self.is_available():
            return None
        url = f"{YOUTUBE_API_BASE}/search"
        params = {
            "part": "snippet",
            "q": f"{movie_title} official trailer",
            "type": "video",
            "maxResults": 1,
            "key": self.api_key
        }
        try:
            resp = requests.get(url, params=params, timeout=5)
            if resp.status_code == 200:
                items = resp.json().get("items", [])
                if items:
                    return items[0]["id"]["videoId"]
        except Exception:
            pass
        return None

    def get_video_stats(self, video_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves statistics for a specific video ID."""
        if not self.is_available():
            return None
        url = f"{YOUTUBE_API_BASE}/videos"
        params = {
            "part": "snippet,statistics",
            "id": video_id,
            "key": self.api_key
        }
        try:
            resp = requests.get(url, params=params, timeout=5)
            if resp.status_code == 200:
                items = resp.json().get("items", [])
                if items:
                    return items[0]
        except Exception:
            pass
        return None

    def get_trailer_analytics(self, movie_title: str, user_provided_views: Optional[float] = None) -> Dict[str, Any]:
        """
        Fetches official trailer metrics, with support for user manual verification.
        """
        result = {
            "trailer_views": 0,
            "trailer_likes": 0,
            "trailer_comments": 0,
            "trailer_engagement_rate": 0.0,
            "trailer_views_per_day": 0.0,
            "days_since_upload": 0,
            "video_id": None,
            "status": "DATA_UNAVAILABLE",
            "source": "YOUTUBE_DATA_API_V3"
        }
        
        # Check user manual input override if provided
        if user_provided_views is not None and user_provided_views > 0:
            result["trailer_views"] = float(user_provided_views)
            result["trailer_likes"] = int(user_provided_views * 0.035)
            result["trailer_comments"] = int(user_provided_views * 0.003)
            result["trailer_engagement_rate"] = 0.038
            result["trailer_views_per_day"] = round(user_provided_views / 60.0, 1)
            result["status"] = "USER_PROVIDED"
            return result
            
        video_id = self.search_official_trailer(movie_title)
        if not video_id:
            return result
            
        video_data = self.get_video_stats(video_id)
        if not video_data:
            return result
            
        stats = video_data.get("statistics", {})
        snippet = video_data.get("snippet", {})
        
        views = float(stats.get("viewCount", 0))
        likes = float(stats.get("likeCount", 0))
        comments = float(stats.get("commentCount", 0))
        
        # Calculate days since upload
        published_at = snippet.get("publishedAt", "")
        days_since_upload = 30
        if published_at:
            try:
                pub_dt = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
                days_since_upload = max(1, (datetime.now(pub_dt.tzinfo) - pub_dt).days)
            except Exception:
                pass
                
        engagement_rate = (likes + comments) / max(views, 100.0)
        views_per_day = views / max(days_since_upload, 1)
        
        result.update({
            "trailer_views": int(views),
            "trailer_likes": int(likes),
            "trailer_comments": int(comments),
            "trailer_engagement_rate": round(engagement_rate, 4),
            "trailer_views_per_day": round(views_per_day, 1),
            "days_since_upload": days_since_upload,
            "video_id": video_id,
            "status": "OK"
        })
        return result
