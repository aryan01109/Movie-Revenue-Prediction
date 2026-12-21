"""
API integrations package for Movie Revenue Intelligence AI
"""
from api.tmdb import TMDBClient
from api.google_trends import GoogleTrendsEngine
from api.wikipedia import WikipediaPageviewsClient
from api.youtube import YouTubeTrailerClient
from api.news import NewsBuzzClient
from api.reddit import RedditBuzzClient
from api.social import SocialIntelligenceClient

__all__ = [
    "TMDBClient",
    "GoogleTrendsEngine",
    "WikipediaPageviewsClient",
    "YouTubeTrailerClient",
    "NewsBuzzClient",
    "RedditBuzzClient",
    "SocialIntelligenceClient"
]
