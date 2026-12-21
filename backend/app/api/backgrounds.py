"""
Background and Poster Wall endpoint for MRIA.
Serves 40-60 TMDB w342 posters with 24-hour caching and graceful fallback.
"""

import logging
from typing import List, Dict, Any
from fastapi import APIRouter, Query
from backend.app.core.config import TMDB_API_KEY
from backend.app.core.cache import get_or_set_cached
from backend.app.core.http_client import get_http_client

logger = logging.getLogger("mria.backgrounds")
router = APIRouter(tags=["Backgrounds"])

@router.get("/backgrounds")
@router.get("/api/backgrounds")
@router.get("/backgrounds/posters")
@router.get("/api/backgrounds/posters")
async def get_backgrounds(size: str = Query("w342")):
    """
    Returns 40-60 TMDB movie poster URLs for the tilted 3D poster wall.
    Cached for 24 hours.
    If TMDB is unavailable: returns status 'unavailable' with 0 posters.
    NO fake or placeholder posters are ever injected.
    """
    cache_key = f"tmdb_posters_{size}"

    async def _fetch():
        if not TMDB_API_KEY or not TMDB_API_KEY.strip():
            logger.info("TMDB_API_KEY unconfigured; serving graceful fallback with 0 fake posters.")
            return {
                "posters": [],
                "total": 0,
                "status": "unavailable",
                "message": "TMDB API key unconfigured. Operating in cinematic dark-grain fallback mode.",
                "attribution": "This product uses the TMDB API but is not endorsed or certified by TMDB.",
            }

        client = get_http_client()
        endpoints = [
            f"https://api.themoviedb.org/3/trending/movie/week?api_key={TMDB_API_KEY}",
            f"https://api.themoviedb.org/3/movie/popular?api_key={TMDB_API_KEY}&page=1",
            f"https://api.themoviedb.org/3/movie/top_rated?api_key={TMDB_API_KEY}&page=1",
            f"https://api.themoviedb.org/3/movie/upcoming?api_key={TMDB_API_KEY}&page=1",
        ]

        posters: List[str] = []
        backdrops: List[Dict[str, Any]] = []
        seen_posters = set()
        seen_backdrops = set()

        for url in endpoints:
            try:
                res = await client.get(url, timeout=5.0)
                if res.status_code == 200:
                    data = res.json()
                    for movie in data.get("results", []):
                        p = movie.get("poster_path")
                        if p and p not in seen_posters:
                            seen_posters.add(p)
                            posters.append(f"https://image.tmdb.org/t/p/{size}{p}")

                        bp = movie.get("backdrop_path")
                        if bp and bp not in seen_backdrops:
                            seen_backdrops.add(bp)
                            backdrops.append({
                                "id": movie.get("id"),
                                "title": movie.get("title", "Unknown"),
                                "year": str(movie.get("release_date", ""))[:4],
                                "rating": str(round(movie.get("vote_average", 0), 1)),
                                "backdrop_path": bp,
                                "backdrop_url": f"https://image.tmdb.org/t/p/w1280{bp}",
                            })
            except Exception as ex:
                logger.debug(f"Failed fetching TMDB slice {url}: {ex}")

        posters = posters[:60]
        return {
            "posters": posters,
            "total": len(posters),
            "status": "ok" if len(posters) >= 40 else ("partial" if posters else "unavailable"),
            "backdrops": backdrops,
            "attribution": "This product uses the TMDB API but is not endorsed or certified by TMDB.",
            "tmdb_logo": "https://www.themoviedb.org/assets/2/v4/logos/v2/blue_short-8e7b30f73a4020692ccca9c88bafe5dcb6f8a62a4c6bc55cd9ba82bb2cd95f6c.svg",
        }

    return await get_or_set_cached(cache_key, ttl_seconds=86400, fetch_coroutine=_fetch, allow_stale=True)
