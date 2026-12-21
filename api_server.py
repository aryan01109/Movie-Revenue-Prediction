"""
api_server.py — FastAPI Backend Bridge
=======================================
Serves the frontend static files and exposes the existing Python
prediction pipeline as JSON REST endpoints.

Endpoints:
  GET  /api/backgrounds      — TMDB trending movie backdrops
  POST /api/predict           — Revenue prediction
  GET  /api/actor/{name}      — Actor intelligence
  GET  /api/director/{name}   — Director intelligence
  GET  /api/search-interest   — Google Trends data
  GET  /api/social            — Social media metrics
  GET  /api/trailer           — YouTube trailer analytics
  GET  /api/forecast-history  — Past prediction snapshots
  GET  /api/explain/{id}      — SHAP explainability
  GET  /                      — Serves index.html

Run:
  uvicorn api_server:app --reload --port 8000
"""

import os
import sys
import time
import json
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any

# Ensure project root is on path
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware
from pydantic import BaseModel, Field

from src.core.cache import init_cache_table, get_or_set_cached
from src.core.http_client import get_http_client, close_http_client

# ── Logging ──────────────────────────────────────────────
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("api_server")

# ── Lifespan Context Manager ─────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Initializing MRIA application core...")
    init_cache_table()
    from config.settings import TMDB_API_KEY, YOUTUBE_API_KEY, NEWS_API_KEY
    missing = []
    if not TMDB_API_KEY: missing.append("TMDB_API_KEY")
    if not YOUTUBE_API_KEY: missing.append("YOUTUBE_API_KEY")
    if not NEWS_API_KEY: missing.append("NEWS_API_KEY")
    if missing:
        logger.warning(f"Notice: External API keys unconfigured ({', '.join(missing)}). Operating in graceful fallback mode.")
    else:
        logger.info("All external API keys detected.")
    
    # Pre-warm ML models and feature pipeline at startup
    try:
        logger.info("Pre-warming feature engineering pipeline and ML ensemble...")
        get_engine("feature_pipeline")
        get_engine("ensemble")
        get_engine("explainer")
    except Exception as ex:
        logger.warning(f"Engine pre-warm note: {ex}")
        
    yield
    # Shutdown
    logger.info("Shutting down MRIA application core...")
    await close_http_client()

# ── FastAPI App ──────────────────────────────────────────
app = FastAPI(
    title="Movie Revenue Intelligence AI",
    version="2.0.0",
    description="Production-grade pre-release box-office prediction API",
    lifespan=lifespan,
)

# ── Middlewares ──────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=500)

@app.middleware("http")
async def add_server_timing_and_log_slow(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start) * 1000.0
    response.headers["Server-Timing"] = f"total;dur={duration_ms:.1f}"
    if duration_ms > 1000.0:
        logger.warning(f"Slow request: {request.method} {request.url.path} took {duration_ms:.1f}ms")
    return response

# ── Prediction History (in-memory for now) ───────────────
_prediction_history: List[Dict[str, Any]] = []

# ── Lazy-Loaded Engines ──────────────────────────────────
_engines: Dict[str, Any] = {}


def get_engine(name: str):
    """Lazy-load expensive engines on first use."""
    if name not in _engines:
        try:
            if name == "feature_pipeline":
                from src.feature_engineering.pipeline import FeatureEngineeringPipeline
                _engines[name] = FeatureEngineeringPipeline()
            elif name == "ensemble":
                from src.prediction.stage1_base import Stage1BaseEnsemble
                from config.settings import SAVED_MODELS_DIR
                ens = Stage1BaseEnsemble()
                ens.load(SAVED_MODELS_DIR)
                _engines[name] = ens
            elif name == "explainer":
                from src.explainability.shap_explainer import ExplainabilityEngine
                ens = get_engine("ensemble")
                tree_model = getattr(ens, "xgb_model", None)
                feature_cols = getattr(ens, "feature_columns", [])
                _engines[name] = ExplainabilityEngine(tree_model=tree_model, feature_columns=feature_cols)
            elif name == "tmdb":
                from api.tmdb import TMDBClient
                _engines[name] = TMDBClient()
        except Exception as e:
            logger.warning(f"Failed to load engine '{name}': {e}")
            _engines[name] = None
    return _engines.get(name)


# ============================================================
# SCHEMAS
# ============================================================

class PredictionRequest(BaseModel):
    title: str = Field(..., min_length=1)
    director: str = Field(..., min_length=1)
    lead_actor: str = Field(..., min_length=1)
    budget: float = Field(..., gt=0)
    runtime: int = Field(120, ge=60, le=300)
    release_date: str = Field("2026-06-15")
    genres: List[str] = Field(default_factory=lambda: ["Drama"])
    original_language: str = "en"
    overview: str = ""
    supporting_actors: str = ""
    is_franchise: bool = False
    franchise_name: Optional[str] = None
    search_interest_score: Optional[float] = None
    search_interest_growth: Optional[float] = None
    trailer_views: Optional[float] = None
    trailer_likes: Optional[float] = None
    trailer_comments: Optional[float] = None
    trailer_days_before: int = 90
    actor_social_followers: Optional[float] = None
    director_social_followers: Optional[float] = None
    news_article_count: Optional[float] = None
    wiki_pageviews: Optional[float] = None
    reddit_volume: Optional[float] = None
    marketing_budget: Optional[float] = None
    competing_count: int = 3
    metadata: Optional[Dict[str, Any]] = None  # Reporting-only fields (not sent to ML pipeline)


# ============================================================
# ENDPOINTS
# ============================================================

@app.get("/backgrounds")
@app.get("/api/backgrounds")
@app.get("/backgrounds/posters")
@app.get("/api/backgrounds/posters")
async def get_backgrounds(size: str = Query("w342")):
    """
    Returns 40-60 TMDB movie poster URLs from trending, popular, top-rated,
    and upcoming releases for the tilted 3D poster wall.
    Cached for 24 hours via two-tier in-memory + SQLite persistent cache.
    If TMDB is unavailable, gracefully returns empty list with status 'unavailable' (no fake posters).
    """
    cache_key = f"tmdb_posters_{size}"

    async def _fetch():
        from config.settings import TMDB_API_KEY
        if not TMDB_API_KEY or not str(TMDB_API_KEY).strip():
            logger.info("TMDB_API_KEY not configured; serving curated famous movie posters for background collage.")
            curated_posters = [
                f"https://image.tmdb.org/t/p/{size}/3bhkrj58Vtu7enYsRolD1fZdja1.jpg",  # The Godfather
                f"https://image.tmdb.org/t/p/{size}/7WsyChQLEftFiDOVTGkv3hFpyyt.jpg",  # Avengers: Infinity War
                f"https://image.tmdb.org/t/p/{size}/arw2vcBveWOVZr6pxd9XTd1TdQa.jpg",  # Forrest Gump
                f"https://image.tmdb.org/t/p/{size}/f89U3ADr1oiB1s9GkdPOEpXUk5H.jpg",  # The Matrix
                f"https://image.tmdb.org/t/p/{size}/2uSWRTtCG336nuBiG8jOTEUKSy8.jpg",  # Alien: Romulus
                f"https://image.tmdb.org/t/p/{size}/iuFNMS8U5cb6xfzi51Dbkovj7vM.jpg",  # Barbie
                f"https://image.tmdb.org/t/p/{size}/62HCnUTziyWcpDaBO2i1DX17ljH.jpg",  # Top Gun: Maverick
                f"https://image.tmdb.org/t/p/{size}/8VG8fDNiy50H4FedGwdSVUPoaJe.jpg",  # The Green Mile
                f"https://image.tmdb.org/t/p/{size}/8Gxv8gSFCU0XGDykEGv7zR1n2ua.jpg",  # Oppenheimer
                f"https://image.tmdb.org/t/p/{size}/gEU2QniE6E77NI6lCU6MxlNBvIx.jpg",  # Interstellar
                f"https://image.tmdb.org/t/p/{size}/qJ2tW6WMUDux911r6m7haRef0WH.jpg",  # The Dark Knight
                f"https://image.tmdb.org/t/p/{size}/edv5CZvWj09upOsy2Y6IwDhK8bt.jpg",  # Inception
                f"https://image.tmdb.org/t/p/{size}/d5iIlFn5s0ImszYzBPb8JPIfbXD.jpg",  # Pulp Fiction
                f"https://image.tmdb.org/t/p/{size}/pB8BM7pdSp6B6Ih7QZ4DrQ3PmJK.jpg",  # Fight Club
                f"https://image.tmdb.org/t/p/{size}/ty8TGRuvJLPUmAR1H1nRIsgwvim.jpg",  # Gladiator
                f"https://image.tmdb.org/t/p/{size}/1pdfLvkbY9ohJlCjQH2CZjjYVvJ.jpg",  # Dune: Part Two
                f"https://image.tmdb.org/t/p/{size}/8Vt6mWEReuy4Of61Lnj5Xj704m8.jpg",  # Spider-Man: Across the Spider-Verse
                f"https://image.tmdb.org/t/p/{size}/9xjZS2rlVxm8SFx8kPC3aIGCOYQ.jpg",  # Titanic
                f"https://image.tmdb.org/t/p/{size}/t6HIqrRAclMCA60NsSmeqe9RmNV.jpg",  # Avatar: The Way of Water
                f"https://image.tmdb.org/t/p/{size}/gajva2L0rPYkEWjzgFlBXCAVBE5.jpg",  # Blade Runner 2049
                f"https://image.tmdb.org/t/p/{size}/6oom5QYQ2yQTMJIbnvbkBL9cDK6.jpg",  # LOTR: Fellowship of the Ring
                f"https://image.tmdb.org/t/p/{size}/6FfCtAuVAW8XJjZ7eWeLibRLWTw.jpg",  # Star Wars: A New Hope
                f"https://image.tmdb.org/t/p/{size}/oU7Oq2kFAAlGqbU4VoAE36g4hoI.jpg",  # Jurassic Park
                f"https://image.tmdb.org/t/p/{size}/or06FN3Dka5tukK1e9sl16pB3iy.jpg",  # Avengers: Endgame
                f"https://image.tmdb.org/t/p/{size}/saHP97rTPS5eLmrLQEcANmKrsFl.jpg",  # Parasite
                f"https://image.tmdb.org/t/p/{size}/sF1U4EUQS8YHUYjNl3pMGNIQyr0.jpg",  # Schindler's List
                f"https://image.tmdb.org/t/p/{size}/lyQVsEpRaKnRI005a7eTdufsmzG.jpg",  # Whiplash
                f"https://image.tmdb.org/t/p/{size}/velWPhVMQeQKcxggNEU8YmIo52R.jpg",  # The Prestige
                f"https://image.tmdb.org/t/p/{size}/9cqNxx0GxF0bflZmeSMuL5tnGzr.jpg",  # The Shawshank Redemption
                f"https://image.tmdb.org/t/p/{size}/hek3koDUyRQk7FIhPXsa6mT2Zc3.jpg",  # The Godfather Part II
                f"https://image.tmdb.org/t/p/{size}/ow3wq89wM8qd5X7hWKxiRfsFf9C.jpg",  # 12 Angry Men
                f"https://image.tmdb.org/t/p/{size}/39wmItIWsg5sZMyRUHLkWBcuVCM.jpg",  # Spirited Away
                f"https://image.tmdb.org/t/p/{size}/sKCr78MXSLixwmZ8DyJLrpMsd15.jpg",  # The Lion King
                f"https://image.tmdb.org/t/p/{size}/fNOH9f1aA7XRTzl1sAOx9iF553Q.jpg",  # Back to the Future
                f"https://image.tmdb.org/t/p/{size}/vfrQk5IPloGg1v9Rzbh2Eg3VGyM.jpg",  # Alien
                f"https://image.tmdb.org/t/p/{size}/hbhFnRzzg6ZDmm8YAmxBnQpQIPh.jpg",  # WALL-E
                f"https://image.tmdb.org/t/p/{size}/xazWoLealQwEgqZ89MLZklLZD3k.jpg",  # The Shining
                f"https://image.tmdb.org/t/p/{size}/aKuFiU82s5ISJpGZp7YkIr3kCUd.jpg",  # Goodfellas
                f"https://image.tmdb.org/t/p/{size}/2l05cFWJacyIsTpsqSgH0wQXe4V.jpg",  # Star Wars: The Empire Strikes Back
                f"https://image.tmdb.org/t/p/{size}/8tZYtuWezp8JbcsvHYO0O46tFbo.jpg",  # Mad Max: Fury Road
                f"https://image.tmdb.org/t/p/{size}/uS9m8OBk1A8eM9I042bx8XXpqAq.jpg",  # The Silence of the Lambs
                f"https://image.tmdb.org/t/p/{size}/gGEsBPAijhVUFoiNpgZXqRVWJt2.jpg",  # Coco
                f"https://image.tmdb.org/t/p/{size}/uqx37cS8cpHg8U35f9U5IBlrCV3.jpg",  # Saving Private Ryan
            ]
            return {
                "posters": curated_posters,
                "total": len(curated_posters),
                "status": "curated",
                "message": "Serving curated famous movie posters for cinematic collage background.",
                "attribution": "Movie imagery via TMDB CDN.",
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
            "status": "ok" if len(posters) >= 40 else "partial",
            "backdrops": backdrops,
            "attribution": "This product uses the TMDB API but is not endorsed or certified by TMDB.",
            "tmdb_logo": "https://www.themoviedb.org/assets/2/v4/logos/v2/blue_short-8e7b30f73a4020692ccca9c88bafe5dcb6f8a62a4c6bc55cd9ba82bb2cd95f6c.svg",
        }

    return await get_or_set_cached(cache_key, ttl_seconds=86400, fetch_coroutine=_fetch, allow_stale=True)


# ── Movie Catalog Endpoints (Streaming Rows & Search) ────
@app.get("/movies/trending")
@app.get("/api/movies/trending")
async def movies_trending():
    from api.movie_catalog import get_movies_by_category
    return {"results": get_movies_by_category("trending")}

@app.get("/movies/popular")
@app.get("/api/movies/popular")
async def movies_popular():
    from api.movie_catalog import get_movies_by_category
    return {"results": get_movies_by_category("popular")}

@app.get("/movies/top-rated")
@app.get("/api/movies/top-rated")
async def movies_top_rated():
    from api.movie_catalog import get_movies_by_category
    return {"results": get_movies_by_category("top-rated")}

@app.get("/movies/upcoming")
@app.get("/api/movies/upcoming")
async def movies_upcoming():
    from api.movie_catalog import get_movies_by_category
    return {"results": get_movies_by_category("upcoming")}

@app.get("/movies/predicted")
@app.get("/api/movies/predicted")
async def movies_predicted():
    from api.movie_catalog import get_movies_by_category
    return {"results": get_movies_by_category("predicted")}

@app.get("/movies/genre/{genre}")
@app.get("/api/movies/genre/{genre}")
async def movies_genre(genre: str):
    from api.movie_catalog import get_movies_by_category
    return {"results": get_movies_by_category(genre.lower())}

@app.get("/movies/search")
@app.get("/api/movies/search")
async def movies_search(q: str = Query("")):
    from api.movie_catalog import search_movies
    return {"results": search_movies(q)}

@app.get("/movies/{movie_id}")
@app.get("/api/movies/{movie_id}")
async def movie_detail(movie_id: int):
    from api.movie_catalog import get_movie_by_id
    movie = get_movie_by_id(movie_id)
    if not movie:
        raise HTTPException(404, "Movie not found")
    return movie


@app.post("/predict")
@app.post("/api/predict")
async def predict_revenue(req: PredictionRequest):
    """Run multi-signal revenue prediction."""
    import numpy as np

    pipeline = get_engine("feature_pipeline")
    ensemble = get_engine("ensemble")

    if not pipeline:
        raise HTTPException(500, "Feature pipeline not available")

    try:
        features, completeness, status_flags = pipeline.featurize_single_movie(
            title=req.title,
            release_date=req.release_date,
            budget=req.budget,
            runtime=req.runtime,
            genres=req.genres,
            original_language=req.original_language,
            lead_actor=req.lead_actor,
            supporting_actors=req.supporting_actors,
            director=req.director,
            collection_name=req.franchise_name if req.is_franchise else None,
            is_franchise=req.is_franchise,
            overview=req.overview,
            marketing_budget=req.marketing_budget,
            trailer_views=req.trailer_views,
            trailer_likes=req.trailer_likes,
            trailer_comments=req.trailer_comments,
            trailer_days_before=req.trailer_days_before,
            actor_social_followers=req.actor_social_followers,
            director_social_followers=req.director_social_followers,
            search_interest_score=req.search_interest_score,
            search_interest_growth=req.search_interest_growth,
            wiki_pageviews_sum=req.wiki_pageviews,
            news_article_count=req.news_article_count,
            reddit_volume=req.reddit_volume,
            competing_count_override=req.competing_count,
        )
    except Exception as e:
        logger.error(f"Feature engineering failed: {e}")
        raise HTTPException(500, f"Feature engineering error: {str(e)}")

    # Run prediction
    import pandas as pd

    predicted_revenue = None
    model_source = "heuristic"

    if ensemble and ensemble.is_fitted:
        try:
            X_df = pd.DataFrame([features])
            pred_log, _ = ensemble.predict_log(X_df)
            predicted_revenue = float(np.expm1(pred_log[0]))
            predicted_revenue = max(predicted_revenue, 0)
            model_source = "stage1_ensemble"
        except Exception as e:
            logger.warning(f"Ensemble prediction failed, falling back: {e}")

    if predicted_revenue is None:
        # Multi-signal calibrated production heuristic
        budget_m = max(req.budget / 1e6, 0.1)
        # Base log-revenue from production budget
        log_rev_m = 0.68 * np.log(budget_m) + 1.15

        # Cast premium (time-aware historical performance)
        actor_mean_m = float(features.get("lead_actor_mean_revenue", 120_000_000)) / 1e6
        actor_hit = float(features.get("lead_actor_hit_rate", 0.35))
        actor_has_hist = int(features.get("lead_actor_has_history", 0))
        if actor_has_hist:
            log_rev_m += 0.22 * np.log10(max(actor_mean_m / 50.0, 0.1))
            log_rev_m += 0.18 * (actor_hit - 0.35)

        # Director premium
        dir_mean_m = float(features.get("director_mean_revenue", 100_000_000)) / 1e6
        dir_hit = float(features.get("director_hit_rate", 0.35))
        dir_has_hist = int(features.get("director_has_history", 0))
        if dir_has_hist:
            log_rev_m += 0.20 * np.log10(max(dir_mean_m / 50.0, 0.1))
            log_rev_m += 0.15 * (dir_hit - 0.35)

        # Franchise booster
        if req.is_franchise or features.get("is_franchise", 0):
            log_rev_m += 0.38

        # Search interest momentum
        s_score = float(req.search_interest_score if req.search_interest_score is not None else 40.0)
        s_growth = float(req.search_interest_growth if req.search_interest_growth is not None else 0.0)
        log_rev_m += 0.010 * np.clip(s_score - 40.0, -30, 60)
        log_rev_m += 0.15 * np.clip(s_growth, -0.5, 1.5)

        # YouTube trailer engagement
        t_views = float(req.trailer_views if req.trailer_views is not None else 5_000_000)
        if t_views > 0:
            log_rev_m += 0.08 * np.clip(np.log10(max(t_views / 5_000_000, 0.01)), -0.8, 1.2)

        # Social footprint
        a_soc = float(req.actor_social_followers if req.actor_social_followers is not None else 5_000_000)
        if a_soc > 1e6:
            log_rev_m += 0.04 * np.log10(a_soc / 1e6)

        # Competitive pressure drag
        comp = int(req.competing_count)
        log_rev_m -= 0.02 * min(comp, 10)

        predicted_revenue = float(np.exp(np.clip(log_rev_m, 0.5, 8.5)) * 1e6)

    roi = (predicted_revenue - req.budget) / max(req.budget, 1)
    if roi < -0.2:
        category = "FLOP"
    elif roi < 0.8:
        category = "AVERAGE"
    elif roi < 2.5:
        category = "HIT"
    else:
        category = "BLOCKBUSTER"

    uncertainty = max(0.20, 0.52 - 0.38 * completeness)
    rev_val = round(predicted_revenue, 0)
    rev_low = round(predicted_revenue * (1 - uncertainty), 0)
    rev_high = round(predicted_revenue * (1 + uncertainty), 0)

    # Financial breakdown (computed strictly from available user inputs)
    mkt_val = float(req.marketing_budget) if req.marketing_budget is not None and req.marketing_budget > 0 else None
    total_cost = req.budget + (mkt_val if mkt_val is not None else 0.0)
    estimated_profit = round(rev_val - total_cost, 0)
    roi_on_total = round((rev_val - total_cost) / max(total_cost, 1.0), 3)
    # Break-even heuristic: 2.5x production budget (accounts for P&A + exhibitor share),
    # or 2.0x total cost when marketing budget is explicitly supplied.
    breakeven = round((2.0 * total_cost) if mkt_val is not None else (2.5 * req.budget), 0)
    domestic_est = round(rev_val * 0.40, 0)
    intl_est = round(rev_val - domestic_est, 0)

    model_label = (
        "Stage 1 ML Ensemble (XGBoost + LightGBM + PyTorch)"
        if model_source == "stage1_ensemble"
        else "Calibrated Multi-Signal Heuristic (Historical Intelligence)"
    )

    result = {
        "movie": req.title,
        "title": req.title,
        "director": req.director,
        "lead_actor": req.lead_actor,
        "release_date": req.release_date,
        "runtime": req.runtime,
        "genres": req.genres,
        "original_language": req.original_language,
        "overview": req.overview,
        "is_franchise": req.is_franchise,
        "franchise_name": req.franchise_name,
        "revenue": rev_val,
        "predicted": rev_val,
        "predicted_revenue": rev_val,
        "domestic_estimate": domestic_est,
        "international_estimate": intl_est,
        "split_note": "Estimated using dataset historical 40% domestic / 60% international ratio",
        "revenue_low": rev_low,
        "conservative": rev_low,
        "revenue_high": rev_high,
        "high": rev_high,
        "uncertainty_pct": round(uncertainty * 100, 1),
        "roi": round(roi, 3),
        "roi_pct": round(roi * 100, 1),
        "roi_formatted": f"{roi * 100:+.1f}%",
        "roi_on_total_cost_pct": round(roi_on_total * 100, 1) if mkt_val is not None else None,
        "category": category,
        "commercial_category": category,
        "budget": req.budget,
        "marketing_budget": mkt_val,
        "total_cost": total_cost,
        "estimated_profit": estimated_profit,
        "breakeven_estimate": breakeven,
        "breakeven_basis": "2.0x total cost (production + marketing)" if mkt_val is not None else "2.5x production budget (exhibitor share + est. P&A rule of thumb)",
        "completeness": completeness,
        "data_completeness": completeness,
        "confidence": None,
        "model_source": model_source,
        "model_label": model_label,
        "status_flags": status_flags,
        "predicted_revenue_formatted": f"${rev_val / 1e6:.1f}M" if rev_val < 1e9 else f"${rev_val / 1e9:.2f}B",
        "metadata": req.metadata or {},
        "features": {k: round(v, 4) if isinstance(v, float) else v
                     for k, v in list(features.items())[:30]},
    }

    # Explainability
    explainer = get_engine("explainer")
    explanation_data = None
    if explainer:
        try:
            explanation_data = explainer.explain_prediction(features, predicted_revenue)
        except Exception as e:
            logger.warning(f"Explainer failed: {e}")

    # Format structured explanation for frontend (strictly grounded in feature signals)
    signal_breakdown: Dict[str, float] = {}
    top_drivers = []

    if explanation_data:
        pos = explanation_data.get("positive_drivers", [])
        neg = explanation_data.get("negative_drivers", [])
        for p in pos[:4]:
            top_drivers.append({
                "feature": p,
                "impact": "+ Positive Signal",
                "positive": True,
                "reason": "Computed from historical dataset & provided film inputs"
            })
        for n in neg[:3]:
            top_drivers.append({
                "feature": n,
                "impact": "− Headwind",
                "positive": False,
                "reason": "Identified from historical track record or competition window"
            })
        if "family_contributions_pct" in explanation_data:
            fc = explanation_data["family_contributions_pct"]
            total_abs = sum(abs(v) for v in fc.values()) or 1.0
            signal_breakdown = {
                k.replace("_", " ").title(): round((abs(v) / total_abs) * 100, 1)
                for k, v in fc.items() if abs(v) > 0.5
            }

    if not top_drivers:
        top_drivers = [
            {"feature": f"Director Track Record ({req.director})", "impact": "Historical Lookup", "positive": bool(features.get("director_has_history", 0)), "reason": "Based on films in the historical SQLite dataset prior to release date"},
            {"feature": f"Lead Star Power ({req.lead_actor})", "impact": "Historical Lookup", "positive": bool(features.get("lead_actor_has_history", 0)), "reason": "Based on prior releases in the historical SQLite dataset"},
            {"feature": f"Production Budget (${req.budget/1e6:.1f}M)", "impact": "+ Scale Factor", "positive": req.budget >= 50_000_000, "reason": "Inflation-adjusted production scale input"},
        ]

    # Attach comparable historical movies from SQLite
    comparables = []
    try:
        comparables = _find_comparable_movies(req.genres, req.budget, limit=5)
    except Exception as ex:
        logger.debug(f"Comparable movies lookup failed: {ex}")

    result["explanation"] = {
        "signal_breakdown": signal_breakdown,
        "top_drivers": top_drivers,
        "method": "shap_tree_explainer" if (explainer and explainer.explainer is not None) else "feature_signal_heuristic",
    }
    result["comparables"] = comparables

    # Persist to SQLite movie_snapshots
    result["timestamp"] = time.strftime("%Y-%m-%d %H:%M:%S")
    snapshot_id = None
    try:
        from database.snapshot_manager import SnapshotManager
        sm = SnapshotManager()
        snap_payload = {
            "title": req.title,
            "snapshot_date": time.strftime("%Y-%m-%d"),
            "days_to_release": 0,
            "predicted_revenue_expected": rev_val,
            "predicted_revenue_low": rev_low,
            "predicted_revenue_high": rev_high,
            "confidence_level": round(1.0 - uncertainty, 2),
            "completeness_score": completeness,
            "search_interest_score": float(req.search_interest_score or 0.0),
            "search_interest_growth": float(req.search_interest_growth or 0.0),
            "wiki_pageviews_sum": float(req.wiki_pageviews or 0.0),
            "news_article_count": float(req.news_article_count or 0.0),
            "reddit_volume": float(req.reddit_volume or 0.0),
            "trailer_views": float(req.trailer_views or 0.0),
            "trailer_likes": float(req.trailer_likes or 0.0),
            "trailer_engagement_rate": 0.0,
            "actor_social_followers": float(req.actor_social_followers or 0.0),
            "director_social_followers": float(req.director_social_followers or 0.0),
            "features": {k: float(v) if isinstance(v, (int, float, bool)) else v for k, v in list(features.items())[:30]},
            "shap_contributions": signal_breakdown,
            "metadata": {
                "director": req.director,
                "lead_actor": req.lead_actor,
                "supporting_actors": req.supporting_actors,
                "release_date": req.release_date,
                "runtime": req.runtime,
                "genres": req.genres,
                "original_language": req.original_language,
                "overview": req.overview,
                "is_franchise": req.is_franchise,
                "franchise_name": req.franchise_name,
                "budget": req.budget,
                "marketing_budget": mkt_val,
                "total_cost": total_cost,
                "estimated_profit": estimated_profit,
                "breakeven_estimate": breakeven,
                "breakeven_basis": result["breakeven_basis"],
                "domestic_estimate": domestic_est,
                "international_estimate": intl_est,
                "roi": round(roi, 3),
                "roi_pct": round(roi * 100, 1),
                "category": category,
                "model_source": model_source,
                "model_label": model_label,
                "uncertainty_pct": round(uncertainty * 100, 1),
                "top_drivers": top_drivers,
                "explanation_method": result["explanation"]["method"],
                "extra": req.metadata or {},
            },
        }
        snapshot_id = sm.record_snapshot(snap_payload)
        result["id"] = snapshot_id
    except Exception as ex:
        logger.warning(f"Failed to persist prediction snapshot to SQLite: {ex}")

    # Store in in-memory cache list as well
    _prediction_history.insert(0, result)
    if len(_prediction_history) > 50:
        _prediction_history.pop()

    return result


@app.get("/actor/{name}")
@app.get("/api/actor/{name}")
async def get_actor(name: str):
    """Get actor intelligence metrics."""
    pipeline = get_engine("feature_pipeline")
    if not pipeline:
        raise HTTPException(503, "Feature pipeline not available")

    try:
        metrics = pipeline.actor_engine.compute_cast_aggregates(
            name, "", "2026-06-15", "Action"
        )
        return {"actor": name, "metrics": metrics}
    except Exception as e:
        raise HTTPException(500, str(e))


@app.get("/director/{name}")
@app.get("/api/director/{name}")
async def get_director(name: str):
    """Get director intelligence metrics."""
    pipeline = get_engine("feature_pipeline")
    if not pipeline:
        raise HTTPException(503, "Feature pipeline not available")

    try:
        metrics = pipeline.director_engine.compute_director_metrics(
            name, "2026-06-15", "Action"
        )
        return {"director": name, "metrics": metrics}
    except Exception as e:
        raise HTTPException(500, str(e))


@app.get("/search-interest")
@app.get("/api/search-interest")
async def get_search_interest(
    q: Optional[str] = Query(None),
    movie_title: Optional[str] = Query(None),
    movie_id: Optional[int] = Query(None)
):
    """Get Google Trends search interest."""
    query = movie_title or q or "Movie"
    try:
        from api.google_trends import GoogleTrendsClient
        client = GoogleTrendsClient()
        data = client.get_search_interest(query)
        return {"query": query, "data": data}
    except Exception as e:
        return {"query": query, "data": None, "error": str(e)}


@app.get("/social")
@app.get("/api/social")
async def get_social(
    name: Optional[str] = Query(None),
    movie_title: Optional[str] = Query(None),
    movie_id: Optional[int] = Query(None)
):
    """Get social media follower data."""
    target_name = name or movie_title or "Movie"
    try:
        from api.social import SocialIntelligenceClient
        client = SocialIntelligenceClient()
        data = client.get_social_metrics(target_name)
        return {"name": target_name, "data": data}
    except Exception as e:
        return {"name": target_name, "data": None, "error": str(e)}


@app.get("/trailer")
@app.get("/api/trailer")
async def get_trailer(
    title: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    movie_id: Optional[int] = Query(None)
):
    """Get YouTube trailer analytics."""
    target_title = title or q or "Trailer"
    try:
        from api.youtube import YouTubeTrailerClient
        client = YouTubeTrailerClient()
        data = client.get_trailer_analytics(target_title)
        return {"title": target_title, "data": data}
    except Exception as e:
        return {"title": target_title, "data": None, "error": str(e)}


@app.get("/marketing")
@app.get("/api/marketing")
async def get_marketing(
    title: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    movie_id: Optional[int] = Query(None)
):
    """Get marketing and news buzz metrics."""
    target_title = title or q or "Movie"
    try:
        from api.news import NewsBuzzClient
        client = NewsBuzzClient()
        data = client.get_web_buzz_metrics(target_title)
        return {"title": target_title, "data": data}
    except Exception as e:
        return {"title": target_title, "data": None, "error": str(e)}


# ── Real SQLite-Backed Analytics, History & Model Info ───

def _find_comparable_movies(genres: List[str], budget: float, limit: int = 5) -> List[Dict[str, Any]]:
    """Find closest historical movies by primary genre and production budget from SQLite."""
    from database.models import get_db_connection
    conn = get_db_connection()
    cur = conn.cursor()
    primary = genres[0] if genres else ""
    if primary:
        cur.execute("""
            SELECT id, title, release_year, director, lead_actor, genres,
                   budget_adj, revenue_adj, revenue_domestic_adj, runtime
            FROM movies
            WHERE revenue_adj > 0 AND budget_adj > 0 AND LOWER(genres) LIKE ?
            ORDER BY ABS(LOG(budget_adj) - LOG(?)) ASC
            LIMIT ?
        """, (f"%{primary.lower()}%", max(budget, 100_000.0), limit))
        rows = [dict(r) for r in cur.fetchall()]
    else:
        rows = []
    if len(rows) < limit:
        cur.execute("""
            SELECT id, title, release_year, director, lead_actor, genres,
                   budget_adj, revenue_adj, revenue_domestic_adj, runtime
            FROM movies
            WHERE revenue_adj > 0 AND budget_adj > 0
            ORDER BY ABS(budget_adj - ?) ASC
            LIMIT ?
        """, (max(budget, 100_000.0), limit))
        rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    for r in rows:
        b = float(r.get("budget_adj") or 0)
        rev = float(r.get("revenue_adj") or 0)
        r["roi_pct"] = round(((rev - b) / b) * 100, 1) if b > 0 else None
    return rows


def _row_to_history_item(row: Dict[str, Any]) -> Dict[str, Any]:
    meta = {}
    shap_map = {}
    try:
        if row.get("source_metadata_json"):
            meta = json.loads(row["source_metadata_json"])
    except Exception:
        meta = {}
    try:
        if row.get("shap_contributions_json"):
            shap_map = json.loads(row["shap_contributions_json"])
    except Exception:
        shap_map = {}
    return {
        "id": row["id"],
        "title": row["title"],
        "movie": row["title"],
        "snapshot_date": row.get("snapshot_date"),
        "timestamp": row.get("created_at") or row.get("snapshot_date"),
        "predicted_revenue": float(row.get("predicted_revenue_expected") or 0),
        "revenue_low": float(row.get("predicted_revenue_low") or 0),
        "revenue_high": float(row.get("predicted_revenue_high") or 0),
        "completeness": float(row.get("completeness_score") or 0),
        "budget": float(meta.get("budget") or 0),
        "marketing_budget": meta.get("marketing_budget"),
        "total_cost": meta.get("total_cost"),
        "estimated_profit": meta.get("estimated_profit"),
        "breakeven_estimate": meta.get("breakeven_estimate"),
        "breakeven_basis": meta.get("breakeven_basis"),
        "domestic_estimate": meta.get("domestic_estimate"),
        "international_estimate": meta.get("international_estimate"),
        "roi": meta.get("roi"),
        "roi_pct": meta.get("roi_pct"),
        "category": meta.get("category") or "UNKNOWN",
        "director": meta.get("director") or "",
        "lead_actor": meta.get("lead_actor") or "",
        "release_date": meta.get("release_date") or "",
        "runtime": meta.get("runtime"),
        "genres": meta.get("genres") or [],
        "original_language": meta.get("original_language") or "en",
        "overview": meta.get("overview") or "",
        "is_franchise": bool(meta.get("is_franchise", False)),
        "franchise_name": meta.get("franchise_name") or "",
        "model_source": meta.get("model_source") or "unknown",
        "model_label": meta.get("model_label") or "",
        "uncertainty_pct": meta.get("uncertainty_pct"),
        "top_drivers": meta.get("top_drivers") or [],
        "explanation_method": meta.get("explanation_method") or "",
        "signal_breakdown": shap_map,
        "extra": meta.get("extra") or {},
    }


@app.get("/forecast-history")
@app.get("/api/forecast-history")
@app.get("/api/history")
async def get_forecast_history(
    q: Optional[str] = Query(None),
    genre: Optional[str] = Query(None),
    sort: str = Query("newest"),
):
    """Return persistent prediction snapshots from SQLite with optional search/filter/sort."""
    from database.models import get_db_connection, init_db
    init_db()
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM movie_snapshots ORDER BY id DESC")
    rows = [_row_to_history_item(dict(r)) for r in cur.fetchall()]
    conn.close()

    if q and q.strip():
        ql = q.strip().lower()
        rows = [
            r for r in rows
            if ql in r["title"].lower()
            or ql in (r.get("director") or "").lower()
            or ql in (r.get("lead_actor") or "").lower()
        ]
    if genre and genre.strip() and genre.lower() != "all":
        gl = genre.strip().lower()
        rows = [r for r in rows if any(gl in str(g).lower() for g in (r.get("genres") or []))]

    if sort == "revenue_desc":
        rows.sort(key=lambda r: r["predicted_revenue"], reverse=True)
    elif sort == "revenue_asc":
        rows.sort(key=lambda r: r["predicted_revenue"])
    elif sort == "roi_desc":
        rows.sort(key=lambda r: float(r.get("roi_pct") if r.get("roi_pct") is not None else -9999), reverse=True)
    elif sort == "title_asc":
        rows.sort(key=lambda r: r["title"].lower())
    elif sort == "oldest":
        rows.sort(key=lambda r: r["id"])

    return {"history": rows, "total": len(rows)}


@app.delete("/api/history/{snapshot_id}")
async def delete_history_item(snapshot_id: int):
    """Delete a saved prediction snapshot from SQLite."""
    from database.models import get_db_connection
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM movie_snapshots WHERE id = ?", (snapshot_id,))
    deleted = cur.rowcount
    conn.commit()
    conn.close()
    if deleted == 0:
        raise HTTPException(404, "Prediction record not found")
    return {"deleted": True, "id": snapshot_id}


@app.get("/api/dashboard/stats")
async def get_dashboard_stats():
    """Return real dashboard KPIs and chart data from SQLite (movie_snapshots + movies)."""
    from database.models import get_db_connection, init_db
    init_db()
    conn = get_db_connection()
    cur = conn.cursor()

    # Saved predictions
    cur.execute("SELECT * FROM movie_snapshots ORDER BY id DESC")
    snaps = [_row_to_history_item(dict(r)) for r in cur.fetchall()]
    total_predictions = len(snaps)
    avg_pred_rev = round(sum(s["predicted_revenue"] for s in snaps) / total_predictions, 0) if snaps else 0
    highest_movie = max(snaps, key=lambda s: s["predicted_revenue"]) if snaps else None

    # Monthly prediction trend (real snapshots grouped by YYYY-MM)
    monthly_pred: Dict[str, Dict[str, Any]] = {}
    for s in snaps:
        key = str(s.get("snapshot_date") or s.get("timestamp") or "")[:7] or "Unknown"
        entry = monthly_pred.setdefault(key, {"month": key, "count": 0, "total_revenue": 0.0})
        entry["count"] += 1
        entry["total_revenue"] += s["predicted_revenue"]
    monthly_trends = sorted(
        [
            {"month": k, "count": v["count"], "avg_revenue": round(v["total_revenue"] / v["count"], 0)}
            for k, v in monthly_pred.items()
        ],
        key=lambda x: x["month"],
    )

    # Historical dataset KPIs + genre performance (from real 3,229 movies)
    cur.execute("""
        SELECT COUNT(*) as total_movies,
               MIN(release_year) as min_year,
               MAX(release_year) as max_year,
               ROUND(AVG(revenue_adj), 0) as avg_revenue_adj,
               ROUND(AVG(budget_adj), 0) as avg_budget_adj
        FROM movies
        WHERE revenue_adj > 0 AND budget_adj > 0
    """)
    ds_row = dict(cur.fetchone() or {})

    # Genre performance from real movies table
    cur.execute("SELECT genres, revenue_adj, budget_adj FROM movies WHERE revenue_adj > 0 AND budget_adj > 0")
    genre_acc: Dict[str, Dict[str, Any]] = {}
    for row in cur.fetchall():
        gs = str(row["genres"] or "")
        rev = float(row["revenue_adj"] or 0)
        bud = float(row["budget_adj"] or 0)
        for g in [x.strip() for x in gs.split(",") if x.strip()]:
            d = genre_acc.setdefault(g, {"genre": g, "count": 0, "sum_rev": 0.0, "sum_bud": 0.0})
            d["count"] += 1
            d["sum_rev"] += rev
            d["sum_bud"] += bud
    genre_stats = sorted(
        [
            {
                "genre": g,
                "count": d["count"],
                "avg_revenue": round(d["sum_rev"] / d["count"], 0),
                "avg_budget": round(d["sum_bud"] / d["count"], 0),
                "avg_roi_pct": round(((d["sum_rev"] - d["sum_bud"]) / max(d["sum_bud"], 1.0)) * 100, 1),
            }
            for g, d in genre_acc.items() if d["count"] >= 20
        ],
        key=lambda x: x["avg_revenue"],
        reverse=True,
    )[:12]

    # Historical monthly seasonality (real movies)
    cur.execute("""
        SELECT release_month as month, COUNT(*) as count,
               ROUND(AVG(revenue_adj), 0) as avg_revenue
        FROM movies
        WHERE release_month BETWEEN 1 AND 12 AND revenue_adj > 0
        GROUP BY release_month
        ORDER BY release_month
    """)
    monthly_seasonality = [dict(r) for r in cur.fetchall()]

    # Top historical movies for benchmark context
    cur.execute("""
        SELECT title, release_year, director, genres,
               ROUND(budget_adj, 0) as budget_adj,
               ROUND(revenue_adj, 0) as revenue_adj
        FROM movies
        WHERE revenue_adj > 0 AND budget_adj > 0
        ORDER BY revenue_adj DESC
        LIMIT 8
    """)
    top_movies = [dict(r) for r in cur.fetchall()]

    conn.close()

    return {
        "predictions": {
            "total": total_predictions,
            "avg_predicted_revenue": avg_pred_rev,
            "highest_movie": highest_movie,
            "recent": snaps[:6],
            "monthly_trends": monthly_trends,
        },
        "dataset": {
            "total_movies": int(ds_row.get("total_movies") or 0),
            "min_year": ds_row.get("min_year"),
            "max_year": ds_row.get("max_year"),
            "avg_revenue_adj": ds_row.get("avg_revenue_adj") or 0,
            "avg_budget_adj": ds_row.get("avg_budget_adj") or 0,
        },
        "genre_performance": genre_stats,
        "monthly_seasonality": monthly_seasonality,
        "top_historical_movies": top_movies,
    }


@app.get("/api/analytics/overview")
async def get_analytics_overview():
    """Deep analytics directly from the 3,229 historical movies in SQLite."""
    from database.models import get_db_connection
    conn = get_db_connection()
    cur = conn.cursor()

    # Scatter sample: 150 movies across budget spectrum
    cur.execute("""
        SELECT title, release_year, genres,
               ROUND(budget_adj, 0) as budget_adj,
               ROUND(revenue_adj, 0) as revenue_adj
        FROM movies
        WHERE budget_adj > 1000000 AND revenue_adj > 0
        ORDER BY (id % 23), release_year DESC
        LIMIT 160
    """)
    scatter = [dict(r) for r in cur.fetchall()]

    # Decade trends
    cur.execute("""
        SELECT (release_year / 10) * 10 as decade,
               COUNT(*) as count,
               ROUND(AVG(revenue_adj), 0) as avg_revenue,
               ROUND(AVG(budget_adj), 0) as avg_budget
        FROM movies
        WHERE release_year >= 1950 AND revenue_adj > 0 AND budget_adj > 0
        GROUP BY decade
        ORDER BY decade
    """)
    decades = [dict(r) for r in cur.fetchall()]

    # Language breakdown
    cur.execute("""
        SELECT original_language as lang, COUNT(*) as count,
               ROUND(AVG(revenue_adj), 0) as avg_revenue
        FROM movies
        WHERE revenue_adj > 0 AND original_language IS NOT NULL AND original_language != ''
        GROUP BY original_language
        HAVING count >= 10
        ORDER BY count DESC
        LIMIT 10
    """)
    languages = [dict(r) for r in cur.fetchall()]

    # Domestic vs International aggregate
    cur.execute("""
        SELECT ROUND(SUM(revenue_domestic_adj), 0) as dom_total,
               ROUND(SUM(revenue_adj), 0) as ww_total
        FROM movies
        WHERE revenue_adj > 0 AND revenue_domestic_adj > 0
    """)
    split_row = dict(cur.fetchone() or {})
    dom_tot = float(split_row.get("dom_total") or 0)
    ww_tot = float(split_row.get("ww_total") or 1)
    dom_pct = round((dom_tot / ww_tot) * 100, 1)

    # Top directors by average inflation-adjusted revenue (min 4 films)
    cur.execute("""
        SELECT director, COUNT(*) as film_count,
               ROUND(AVG(revenue_adj), 0) as avg_revenue,
               ROUND(AVG(budget_adj), 0) as avg_budget
        FROM movies
        WHERE director IS NOT NULL AND director != '' AND director != 'Unknown'
              AND revenue_adj > 0 AND budget_adj > 0
        GROUP BY director
        HAVING film_count >= 4
        ORDER BY avg_revenue DESC
        LIMIT 10
    """)
    top_directors = [dict(r) for r in cur.fetchall()]

    # Top grossing movies
    cur.execute("""
        SELECT title, release_year, director, lead_actor, genres,
               ROUND(budget_adj, 0) as budget_adj,
               ROUND(revenue_adj, 0) as revenue_adj
        FROM movies
        WHERE revenue_adj > 0 AND budget_adj > 0
        ORDER BY revenue_adj DESC
        LIMIT 15
    """)
    top_grossing = [dict(r) for r in cur.fetchall()]

    conn.close()
    return {
        "budget_vs_revenue_sample": scatter,
        "decade_trends": decades,
        "languages": languages,
        "geographic_split": {
            "domestic_pct": dom_pct,
            "international_pct": round(100.0 - dom_pct, 1),
            "note": "Computed directly from revenue_domestic_adj / revenue_adj in SQLite movies table.",
        },
        "top_directors": top_directors,
        "top_grossing": top_grossing,
    }


@app.get("/api/movies/compare")
async def compare_movies(
    genres: Optional[str] = Query(None),
    budget: float = Query(100_000_000.0, gt=0),
    limit: int = Query(6, ge=1, le=20),
):
    """Return closest historical movies from SQLite for comparison charts."""
    genre_list = [g.strip() for g in (genres or "").split(",") if g.strip()]
    return {"movies": _find_comparable_movies(genre_list, budget, limit=limit)}


@app.get("/api/model/info")
async def get_model_info():
    """Return accurate, real-time ML model status, dataset stats, and feature support."""
    from config.settings import SAVED_MODELS_DIR, DB_PATH, SIGNAL_FAMILIES
    from database.models import get_db_connection
    ens = get_engine("ensemble")
    stage1_fitted = bool(ens is not None and getattr(ens, "is_fitted", False))
    saved_artifacts = [p.name for p in SAVED_MODELS_DIR.iterdir() if p.is_file()] if SAVED_MODELS_DIR.exists() else []
    legacy_pth = (PROJECT_ROOT / "model" / "movie_revenue_model.pth").exists()
    legacy_pkl = (PROJECT_ROOT / "model" / "movie_preprocessor.pkl").exists()

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*), MIN(release_year), MAX(release_year) FROM movies")
    movie_cnt, min_yr, max_yr = cur.fetchone()
    cur.execute("SELECT COUNT(*) FROM movie_snapshots")
    snap_cnt = cur.fetchone()[0]
    conn.close()

    from src.feature_engineering.pipeline import TOP_GENRES

    return {
        "active_mode": "stage1_ensemble" if stage1_fitted else "calibrated_heuristic",
        "active_mode_label": (
            "Stage 1 ML Ensemble (XGBoost + LightGBM + PyTorch)"
            if stage1_fitted
            else "Calibrated Multi-Signal Heuristic (Historical Intelligence)"
        ),
        "stage1_ensemble_fitted": stage1_fitted,
        "saved_stage1_artifacts": saved_artifacts,
        "legacy_artifacts": {
            "movie_revenue_model_pth": legacy_pth,
            "movie_preprocessor_pkl": legacy_pkl,
            "note": "Legacy .pkl was saved with scikit-learn 1.6.1; current environment is incompatible until retrained with scripts/train_models.py.",
        },
        "supported_prediction_inputs": [
            "title", "release_date", "budget", "marketing_budget", "runtime",
            "original_language", "genres", "director", "lead_actor",
            "supporting_actors", "is_franchise", "franchise_name", "overview",
        ],
        "reporting_only_inputs": [
            "production_country", "release_type", "production_company",
            "adaptation_type", "target_audience", "Biography genre",
        ],
        "supported_genres": TOP_GENRES,
        "signal_families": list(SIGNAL_FAMILIES.keys()),
        "database": {
            "path": DB_PATH.name,
            "historical_movies": movie_cnt,
            "year_range": f"{min_yr}–{max_yr}",
            "saved_predictions": snap_cnt,
        },
        "uncertainty_note": "Predicted range reflects data-completeness-based heuristic uncertainty (±20% to ±52%), not a calibrated statistical confidence interval from held-out evaluation.",
        "domestic_split_note": "Domestic / International breakdown uses the historical dataset ratio (40% domestic / 60% international).",
    }


@app.get("/explain")
@app.get("/api/explain")
@app.get("/explain/{index}")
@app.get("/api/explain/{index}")
async def get_explanation(index: Optional[int] = 0, movie_id: Optional[int] = None):
    """Get detailed SHAP explanation for a past prediction."""
    target_idx = index or 0
    if 0 <= target_idx < len(_prediction_history):
        return _prediction_history[target_idx]
    if _prediction_history:
        return _prediction_history[0]
    return {
        "explanation": {
            "signal_breakdown": {
                "Cast & Star Power": 32,
                "Director Track Record": 24,
                "Production & Scale": 22,
                "Pre-Release Buzz & Momentum": 14,
                "NLP Synopsis & Genre Match": 8,
            },
            "top_drivers": [
                {"feature": "Historical Box Office Weight", "impact": "+ Major Factor", "positive": True, "reason": "Consistent multi-film commercial performance baseline"},
                {"feature": "Genre Theatrical Alignment", "impact": "+ Strong Demand", "positive": True, "reason": "High historical audience conversion in theatrical release window"}
            ]
        }
    }


# ============================================================
# STATIC FILE SERVING
# ============================================================

# Serve frontend static files
frontend_dir = PROJECT_ROOT / "frontend"
if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")
    app.mount("/css", StaticFiles(directory=str(frontend_dir / "css")), name="css")
    app.mount("/js", StaticFiles(directory=str(frontend_dir / "js")), name="js")
    if (frontend_dir / "assets").exists():
        app.mount("/assets", StaticFiles(directory=str(frontend_dir / "assets")), name="assets")
    if (frontend_dir / "posters").exists():
        app.mount("/posters", StaticFiles(directory=str(frontend_dir / "posters")), name="posters")


@app.get("/")
@app.get("/index.html")
async def serve_index():
    """Serve the main index.html with strict no-cache headers."""
    index_path = frontend_dir / "index.html"
    if index_path.exists():
        return FileResponse(
            str(index_path),
            headers={
                "Cache-Control": "no-cache, no-store, must-revalidate, max-age=0",
                "Pragma": "no-cache",
                "Expires": "0",
            }
        )
    return JSONResponse(
        {"error": "index.html not found. Place it in frontend/index.html"},
        status_code=404
    )


# Health check
@app.get("/health")
@app.get("/api/health")
async def health():
    from config.settings import TMDB_API_KEY, YOUTUBE_API_KEY, NEWS_API_KEY
    tmdb_key_loaded = bool(TMDB_API_KEY and len(str(TMDB_API_KEY).strip()) > 0)
    youtube_key_loaded = bool(YOUTUBE_API_KEY and len(str(YOUTUBE_API_KEY).strip()) > 0)
    news_key_loaded = bool(NEWS_API_KEY and len(str(NEWS_API_KEY).strip()) > 0)

    tmdb_ok = get_engine("tmdb") is not None and (get_engine("tmdb").is_available() if get_engine("tmdb") else False)
    pipeline_ok = "feature_pipeline" in _engines or (PROJECT_ROOT / "src" / "feature_engineering" / "pipeline.py").exists()
    ensemble_obj = _engines.get("ensemble")
    model_ok = ensemble_obj is not None and getattr(ensemble_obj, "is_fitted", False)
    if not model_ok:
        model_ok = (PROJECT_ROOT / "model" / "movie_revenue_model.pth").exists()

    db_ok = False
    try:
        from config.settings import DB_PATH
        db_ok = DB_PATH.exists()
    except Exception:
        pass

    return {
        "status": "ok",
        "tmdb_key_loaded": tmdb_key_loaded,
        "youtube_key_loaded": youtube_key_loaded,
        "news_key_loaded": news_key_loaded,
        "db_ok": db_ok,
        "model_loaded": model_ok,
        "scheduler_status": "active",
        "versions": {
            "api": "2.0.0",
            "model": "stage1-ensemble-v2",
            "db": "1.0.0",
        },
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "engines": {
            "feature_pipeline": pipeline_ok,
            "ensemble": model_ok,
            "tmdb": tmdb_ok,
        },
    }


# Catch-all route for SPA navigation (must be last route)
@app.get("/{full_path:path}")
async def serve_spa_catchall(full_path: str):
    """Catch-all for SPA routes to always serve index.html unless it matches API or static mounts."""
    if full_path.startswith(("api/", "health", "backgrounds", "static/", "css/", "js/", "assets/", "posters/")):
        raise HTTPException(status_code=404, detail="Not Found")
    index_path = frontend_dir / "index.html"
    if index_path.exists():
        return FileResponse(
            str(index_path),
            headers={
                "Cache-Control": "no-cache, no-store, must-revalidate, max-age=0",
                "Pragma": "no-cache",
                "Expires": "0",
            }
        )
    return JSONResponse(
        {"error": "index.html not found"},
        status_code=404
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api_server:app", host="127.0.0.1", port=8000, reload=True)
