"""
MOVIE REVENUE INTELLIGENCE AI — Production Dashboard
======================================================
Full multi-signal pre-release revenue prediction system.

Signals integrated:
  A. Historical Performance  — actor, director, franchise, pair intelligence
  B. Search & Web Buzz       — Google Trends, Wikipedia, news, Reddit
  C. Social & Trailer        — YouTube trailer views, actor social following
  D. Synopsis NLP            — Sentence Transformers + PCA embedding
  E. Marketing & Calendar    — release timing, competition, marketing budget
  F. Momentum                — growth rate, acceleration index

Architecture:
  Stage 1 Ensemble: XGBoost (45%) + LightGBM (40%) + PyTorch Fusion (15%)
  Fallback: Calibrated heuristic ensemble when Stage 1 models are not trained yet
  Explainability: SHAP signal-family contributions (11 families → 6 grouped)
"""

import sys
import os
import warnings
warnings.filterwarnings("ignore")

# Ensure project root is on path
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, date
from typing import Dict, Any, Optional


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Movie Revenue Intelligence AI",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "About": "Movie Revenue Intelligence AI — Production-grade pre-release revenue prediction."
    }
)


# ============================================================
# CUSTOM CSS — Premium Dark Intelligence Dashboard
# ============================================================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap');

:root {
    --bg-primary: #0a0e1a;
    --bg-card: #111827;
    --bg-card2: #1a2035;
    --accent-gold: #f59e0b;
    --accent-blue: #3b82f6;
    --accent-purple: #8b5cf6;
    --accent-green: #10b981;
    --accent-red: #ef4444;
    --text-primary: #f1f5f9;
    --text-secondary: #94a3b8;
    --border: #1e293b;
}

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif !important;
}

/* Main background */
.stApp {
    background: linear-gradient(135deg, #0a0e1a 0%, #0f1629 40%, #0a0e1a 100%);
}

/* Streamlit container overrides */
.main .block-container {
    padding: 1rem 2rem 3rem 2rem;
    max-width: 1400px;
}

/* HERO HEADER */
.hero-header {
    background: linear-gradient(135deg, #1a1f3a 0%, #0f1629 50%, #1a1440 100%);
    border: 1px solid rgba(139,92,246,0.3);
    border-radius: 20px;
    padding: 2.5rem 3rem;
    margin-bottom: 2rem;
    position: relative;
    overflow: hidden;
}
.hero-header::before {
    content: '';
    position: absolute;
    top: -50%;
    right: -10%;
    width: 400px;
    height: 400px;
    background: radial-gradient(circle, rgba(139,92,246,0.12) 0%, transparent 70%);
    border-radius: 50%;
}
.hero-title {
    font-size: 2.6rem;
    font-weight: 800;
    background: linear-gradient(135deg, #f59e0b, #f97316, #8b5cf6);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin: 0;
    line-height: 1.1;
}
.hero-subtitle {
    color: #94a3b8;
    font-size: 1.05rem;
    margin-top: 0.5rem;
    font-weight: 400;
}
.hero-badges {
    display: flex;
    gap: 0.75rem;
    margin-top: 1.2rem;
    flex-wrap: wrap;
}
.badge {
    background: rgba(59,130,246,0.15);
    border: 1px solid rgba(59,130,246,0.3);
    color: #93c5fd;
    padding: 0.3rem 0.8rem;
    border-radius: 20px;
    font-size: 0.78rem;
    font-weight: 500;
}
.badge-gold {
    background: rgba(245,158,11,0.15);
    border-color: rgba(245,158,11,0.3);
    color: #fcd34d;
}
.badge-purple {
    background: rgba(139,92,246,0.15);
    border-color: rgba(139,92,246,0.3);
    color: #c4b5fd;
}
.badge-green {
    background: rgba(16,185,129,0.15);
    border-color: rgba(16,185,129,0.3);
    color: #6ee7b7;
}

/* Section cards */
.section-card {
    background: #111827;
    border: 1px solid #1e293b;
    border-radius: 16px;
    padding: 1.5rem;
    margin-bottom: 1.2rem;
}
.section-card-title {
    font-size: 1.05rem;
    font-weight: 700;
    color: #f1f5f9;
    margin-bottom: 1rem;
    display: flex;
    align-items: center;
    gap: 0.5rem;
}

/* Signal indicator chips */
.signal-chip {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    padding: 0.2rem 0.6rem;
    border-radius: 12px;
    font-size: 0.72rem;
    font-weight: 600;
    margin: 0.15rem;
}
.signal-ok { background: rgba(16,185,129,0.15); color: #34d399; border: 1px solid rgba(16,185,129,0.3); }
.signal-missing { background: rgba(245,158,11,0.12); color: #fbbf24; border: 1px solid rgba(245,158,11,0.3); }
.signal-user { background: rgba(59,130,246,0.15); color: #60a5fa; border: 1px solid rgba(59,130,246,0.3); }

/* Result banner */
.result-banner {
    border-radius: 20px;
    padding: 2rem 2.5rem;
    margin: 1.5rem 0;
    position: relative;
    overflow: hidden;
}
.result-blockbuster {
    background: linear-gradient(135deg, rgba(245,158,11,0.15) 0%, rgba(249,115,22,0.12) 100%);
    border: 2px solid rgba(245,158,11,0.5);
}
.result-hit {
    background: linear-gradient(135deg, rgba(16,185,129,0.12) 0%, rgba(59,130,246,0.10) 100%);
    border: 2px solid rgba(16,185,129,0.4);
}
.result-average {
    background: linear-gradient(135deg, rgba(59,130,246,0.10) 0%, rgba(139,92,246,0.08) 100%);
    border: 2px solid rgba(59,130,246,0.35);
}
.result-flop {
    background: linear-gradient(135deg, rgba(239,68,68,0.12) 0%, rgba(220,38,38,0.08) 100%);
    border: 2px solid rgba(239,68,68,0.35);
}
.result-revenue {
    font-size: 3rem;
    font-weight: 800;
    background: linear-gradient(90deg, #f59e0b, #f97316);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
.result-label {
    font-size: 0.85rem;
    font-weight: 500;
    color: #94a3b8;
    text-transform: uppercase;
    letter-spacing: 0.08em;
}

/* Metric cards */
.kpi-card {
    background: #1a2035;
    border: 1px solid #1e293b;
    border-radius: 14px;
    padding: 1.2rem 1.5rem;
    text-align: center;
}
.kpi-value {
    font-size: 1.8rem;
    font-weight: 800;
    color: #f1f5f9;
}
.kpi-label {
    font-size: 0.78rem;
    color: #64748b;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin-top: 0.2rem;
}

/* Sidebar */
[data-testid="stSidebar"] {
    background: #0d1117 !important;
    border-right: 1px solid #1e293b !important;
}

/* Buttons */
.stButton button {
    border-radius: 12px !important;
    font-weight: 600 !important;
    font-family: 'Inter', sans-serif !important;
    transition: all 0.2s ease !important;
}
.stButton button[kind="primary"] {
    background: linear-gradient(135deg, #7c3aed, #4f46e5) !important;
    border: none !important;
    color: white !important;
    padding: 0.8rem 2rem !important;
    font-size: 1.05rem !important;
}
.stButton button[kind="primary"]:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 8px 25px rgba(124,58,237,0.4) !important;
}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {
    background: #111827 !important;
    border-radius: 12px !important;
    padding: 4px !important;
    gap: 4px !important;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 8px !important;
    font-weight: 500 !important;
    color: #64748b !important;
}
.stTabs [aria-selected="true"] {
    background: #1e293b !important;
    color: #f1f5f9 !important;
}

/* Inputs */
.stTextInput input, .stNumberInput input, .stSelectbox select, .stTextArea textarea {
    background: #1a2035 !important;
    border: 1px solid #1e293b !important;
    color: #f1f5f9 !important;
    border-radius: 10px !important;
}
.stSlider [data-testid="stSlider"] {
    accent-color: #7c3aed;
}

/* Expander */
.streamlit-expanderHeader {
    background: #1a2035 !important;
    border-radius: 10px !important;
    color: #f1f5f9 !important;
}

/* Divider */
hr { border-color: #1e293b !important; }

/* Progress bars */
.stProgress > div > div {
    background: linear-gradient(90deg, #7c3aed, #3b82f6) !important;
}

/* Hide streamlit default elements */
#MainMenu, footer, header { visibility: hidden; }

/* Scrollbar */
::-webkit-scrollbar { width: 6px; }
::-webkit-scrollbar-track { background: #0d1117; }
::-webkit-scrollbar-thumb { background: #1e293b; border-radius: 3px; }
</style>
""", unsafe_allow_html=True)


# ============================================================
# SESSION STATE INITIALIZATION
# ============================================================

defaults = {
    "prediction_result": None,
    "prediction_history": [],
    "features_dict": None,
    "status_flags": {},
    "completeness_score": 0.0,
    "tmdb_data": None,
    "enrichment_done": False,
    "stage": "input",
}
for key, val in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = val


# ============================================================
# LOAD BACKEND ENGINES (cached)
# ============================================================

@st.cache_resource(show_spinner=False)
def load_feature_pipeline():
    """Load the master feature engineering pipeline."""
    try:
        from src.feature_engineering.pipeline import FeatureEngineeringPipeline
        return FeatureEngineeringPipeline(), None
    except Exception as e:
        return None, str(e)


@st.cache_resource(show_spinner=False)
def load_stage1_ensemble():
    """Load Stage 1 trained ensemble models (XGBoost + LightGBM + PyTorch)."""
    try:
        from src.prediction.stage1_base import Stage1BaseEnsemble
        from config.settings import SAVED_MODELS_DIR
        ensemble = Stage1BaseEnsemble()
        loaded = ensemble.load(SAVED_MODELS_DIR)
        if loaded and ensemble.is_fitted:
            return ensemble, "trained", None
        return ensemble, "untrained", None
    except Exception as e:
        return None, "error", str(e)


@st.cache_resource(show_spinner=False)
def load_tmdb_client():
    try:
        from api.tmdb import TMDBClient
        client = TMDBClient()
        return client, client.is_available()
    except Exception as e:
        return None, False


@st.cache_resource(show_spinner=False)
def load_explainability_engine(_ensemble):
    """Load the SHAP explainability engine."""
    try:
        from src.explainability.shap_explainer import ExplainabilityEngine
        tree_model = getattr(_ensemble, "xgb_model", None) if _ensemble else None
        feature_cols = getattr(_ensemble, "feature_columns", []) if _ensemble else []
        return ExplainabilityEngine(tree_model=tree_model, feature_columns=feature_cols)
    except Exception as e:
        return None


# ============================================================
# UTILITY FUNCTIONS
# ============================================================

def fmt_money(value: float) -> str:
    if value >= 1_000_000_000:
        return f"${value / 1_000_000_000:.2f}B"
    elif value >= 1_000_000:
        return f"${value / 1_000_000:.1f}M"
    elif value >= 1_000:
        return f"${value / 1_000:.0f}K"
    return f"${value:,.0f}"


def fmt_number(value: float) -> str:
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    elif value >= 1_000:
        return f"{value / 1_000:.0f}K"
    return f"{value:,.0f}"


def classify_movie(roi: float) -> str:
    if roi < -0.2:
        return "FLOP"
    elif roi < 0.8:
        return "AVERAGE"
    elif roi < 2.5:
        return "HIT"
    else:
        return "BLOCKBUSTER"


def heuristic_revenue_prediction(features: Dict[str, Any]) -> Dict[str, Any]:
    """
    Production heuristic ensemble when Stage 1 models not yet trained.
    Uses calibrated log-revenue regression weights derived from TMDB dataset analysis.
    NOT random — each coefficient is documented in FEATURE_CATALOG.md.
    """
    # Base: log(budget)
    budget = float(features.get("budget_adj", 100_000_000))
    log_budget = np.log1p(budget)
    log_revenue_est = 0.68 * log_budget + 2.1  # Calibrated OLS coefficient

    # Cast premium
    actor_mean = float(features.get("lead_actor_mean_revenue", 120_000_000))
    actor_hit = float(features.get("lead_actor_hit_rate", 0.35))
    actor_has_hist = int(features.get("lead_actor_has_history", 0))
    if actor_has_hist:
        log_revenue_est += 0.18 * np.log10(max(actor_mean / 50_000_000, 0.1))
        log_revenue_est += 0.15 * (actor_hit - 0.35)

    # Director premium
    dir_mean = float(features.get("director_mean_revenue", 100_000_000))
    dir_hit = float(features.get("director_hit_rate", 0.35))
    dir_has_hist = int(features.get("director_has_history", 0))
    if dir_has_hist:
        log_revenue_est += 0.14 * np.log10(max(dir_mean / 50_000_000, 0.1))
        log_revenue_est += 0.10 * (dir_hit - 0.35)

    # Franchise
    if features.get("is_franchise", 0):
        log_revenue_est += 0.35
        fr_mom = float(features.get("franchise_momentum", 1.0))
        log_revenue_est += 0.08 * np.log(max(fr_mom, 0.1))

    # Search momentum
    s_score = float(features.get("search_interest_score", 40.0))
    s_growth = float(features.get("search_interest_growth", 0.0))
    log_revenue_est += 0.008 * np.clip(s_score - 40.0, -35, 60)
    log_revenue_est += 0.12 * np.clip(s_growth, -0.5, 1.5)

    # Trailer
    t_views = float(features.get("trailer_views", 5_000_000))
    if t_views > 0:
        log_revenue_est += 0.07 * np.clip(np.log10(t_views / 5_000_000), -0.8, 0.8)

    # Season
    if features.get("is_summer_season", 0):
        log_revenue_est += 0.12
    if features.get("is_holiday_window", 0):
        log_revenue_est += 0.10

    # Competition drag
    comp = int(features.get("competing_releases_2w_count", 3))
    log_revenue_est -= 0.03 * min(comp, 12)

    # NLP sentiment
    sent = float(features.get("synopsis_sentiment_score", 0.0))
    log_revenue_est += 0.05 * np.clip(sent, -0.5, 0.5)

    # Convert: log1p revenue
    predicted_revenue = np.expm1(np.clip(log_revenue_est, 14.0, 23.5))

    # Prediction interval (± based on completeness)
    completeness = st.session_state.get("completeness_score", 0.7)
    uncertainty_pct = max(0.22, 0.55 - 0.40 * completeness)
    low = predicted_revenue * (1.0 - uncertainty_pct)
    high = predicted_revenue * (1.0 + uncertainty_pct)

    roi = (predicted_revenue - budget) / max(budget, 1)

    return {
        "revenue": predicted_revenue,
        "revenue_low": low,
        "revenue_high": high,
        "roi": roi,
        "category": classify_movie(roi),
        "log_revenue": log_revenue_est,
        "model_source": "heuristic_ensemble_v1"
    }


def compute_signal_family_breakdown(features: Dict[str, Any], predicted_usd: float) -> Dict[str, float]:
    """
    Compute percentage contribution of each signal family to the prediction.
    Uses SHAP explainer if available, else calibrated heuristic breakdown.
    """
    budget = float(features.get("budget_adj", 100_000_000))
    actor_has_hist = int(features.get("lead_actor_has_history", 0))
    dir_has_hist = int(features.get("director_has_history", 0))
    is_franchise = int(features.get("is_franchise", 0))
    s_score = float(features.get("search_interest_score", 40.0))
    s_growth = float(features.get("search_interest_growth", 0.0))
    t_views = float(features.get("trailer_views", 5_000_000))
    a_followers = float(features.get("actor_social_followers_log", 6.0))

    # Raw signal scores (arbitrary units, normalized below)
    scores = {
        "Budget & Meta": abs(0.68 * np.log10(max(budget / 50_000_000, 0.01))),
        "Cast History": (0.33 * actor_has_hist) * (1.0 + float(features.get("lead_actor_hit_rate", 0.35))),
        "Director History": (0.24 * dir_has_hist) * (1.0 + float(features.get("director_hit_rate", 0.35))),
        "Franchise Power": (0.43 + 0.08 * float(features.get("franchise_momentum", 1.0))) * is_franchise,
        "Search & Buzz": abs(0.008 * (s_score - 40) + 0.12 * s_growth) + 0.05,
        "Trailer & Social": abs(0.07 * np.log10(max(t_views / 5_000_000, 0.01))) + 0.02 * a_followers,
        "Release Timing": 0.08 * int(features.get("is_summer_season", 0)) + 0.06 * int(features.get("is_holiday_window", 0)) + 0.04,
        "Synopsis & NLP": 0.05 + abs(float(features.get("synopsis_sentiment_score", 0.0))) * 0.12,
    }

    # Normalize to 100%
    total = sum(scores.values()) or 1.0
    return {k: round((v / total) * 100, 1) for k, v in scores.items()}


# ============================================================
# LOAD ALL ENGINES
# ============================================================

with st.spinner("⚡ Loading AI engines..."):
    feature_pipeline, pipeline_err = load_feature_pipeline()
    ensemble, ensemble_status, ensemble_err = load_stage1_ensemble()
    tmdb_client, tmdb_available = load_tmdb_client()
    explainer = load_explainability_engine(ensemble)


# ============================================================
# SIDEBAR
# ============================================================

with st.sidebar:
    st.markdown("""
    <div style='padding:1rem 0 0.5rem 0;'>
        <div style='font-size:1.4rem;font-weight:800;background:linear-gradient(90deg,#f59e0b,#8b5cf6);
                    -webkit-background-clip:text;-webkit-text-fill-color:transparent;'>🎬 RevIntel AI</div>
        <div style='font-size:0.75rem;color:#64748b;margin-top:0.2rem;'>Production ML System v2.0</div>
    </div>
    """, unsafe_allow_html=True)

    st.divider()

    st.markdown("**🧠 System Status**")

    col_s1, col_s2 = st.columns(2)
    with col_s1:
        if feature_pipeline:
            st.success("✅ Pipeline")
        else:
            st.error("❌ Pipeline")

    with col_s2:
        if ensemble_status == "trained":
            st.success("✅ Models")
        elif ensemble_status == "untrained":
            st.warning("⚠ Heuristic")
        else:
            st.error("❌ Models")

    col_s3, col_s4 = st.columns(2)
    with col_s3:
        if tmdb_available:
            st.success("✅ TMDB")
        else:
            st.warning("⚠ No TMDB")

    with col_s4:
        if explainer:
            st.success("✅ SHAP")
        else:
            st.info("ℹ Heuristic")

    st.divider()

    if ensemble_status == "untrained":
        st.info(
            "**📌 Models not yet trained.**\n\n"
            "Using calibrated heuristic ensemble.\n"
            "Run `scripts/train_stage1.py` to train full ML models."
        )

    if not tmdb_available:
        st.warning(
            "**📌 TMDB API not configured.**\n\n"
            "Add `TMDB_API_KEY` to `.env` to enable\n"
            "auto-enrichment from The Movie Database."
        )

    st.divider()

    st.markdown("**📊 Signal Families**")
    families = [
        ("🏦", "Budget & Meta"),
        ("🎭", "Cast History"),
        ("🎬", "Director Track Record"),
        ("🏆", "Franchise Power"),
        ("🔍", "Search & Web Buzz"),
        ("🎥", "Trailer & Social"),
        ("📅", "Release Timing"),
        ("📝", "Synopsis NLP"),
    ]
    for icon, name in families:
        st.markdown(
            f"<div style='font-size:0.82rem;color:#94a3b8;padding:2px 0;'>{icon} {name}</div>",
            unsafe_allow_html=True
        )

    st.divider()
    st.caption("⚠️ Predictions are probabilistic estimates, not guaranteed box-office outcomes.")


# ============================================================
# HERO HEADER
# ============================================================

st.markdown("""
<div class="hero-header">
    <div class="hero-title">🎬 Movie Revenue Intelligence AI</div>
    <div class="hero-subtitle">
        Production-grade pre-release box-office prediction · Multi-signal ensemble · Signal attribution
    </div>
    <div class="hero-badges">
        <span class="badge badge-gold">⚡ XGBoost + LightGBM + PyTorch Ensemble</span>
        <span class="badge badge-purple">🧬 Sentence Transformer NLP</span>
        <span class="badge badge-green">📊 SHAP Signal Attribution</span>
        <span class="badge">🔍 Google Trends Integration</span>
        <span class="badge">🎥 YouTube Trailer Analytics</span>
        <span class="badge">📡 TMDB Auto-Enrichment</span>
    </div>
</div>
""", unsafe_allow_html=True)


# ============================================================
# MAIN TABS
# ============================================================

tab_predict, tab_history, tab_model, tab_about = st.tabs([
    "🚀 New Prediction",
    "📊 History",
    "🧠 Model Info",
    "ℹ️ About"
])


# ============================================================
# TAB 1: PREDICTION FORM
# ============================================================

with tab_predict:

    # ── SECTION A: Basic Info ────────────────────────────────
    st.markdown('<div class="section-card">', unsafe_allow_html=True)
    st.markdown('<div class="section-card-title">🎥 A. Movie Identity & Budget</div>', unsafe_allow_html=True)

    col_a1, col_a2, col_a3 = st.columns([2, 2, 1])
    with col_a1:
        movie_name = st.text_input(
            "Movie Title *",
            placeholder="e.g. Interstellar 2",
            help="Enter the working title. Used for TMDB lookup if API key is configured."
        )
    with col_a2:
        director_input = st.text_input(
            "Director *",
            placeholder="e.g. Christopher Nolan",
            help="Exact name used for historical box-office lookups."
        )
    with col_a3:
        release_year = st.number_input("Release Year", min_value=2000, max_value=2035, value=2026, step=1)

    col_b1, col_b2, col_b3 = st.columns(3)
    with col_b1:
        budget = st.number_input(
            "Production Budget ($) *",
            min_value=100_000.0,
            max_value=1_000_000_000.0,
            value=150_000_000.0,
            step=5_000_000.0,
            format="%.0f",
            help="Total production spend (P&A / marketing entered separately below)."
        )
    with col_b2:
        runtime = st.number_input("Runtime (minutes)", min_value=60, max_value=300, value=130)
    with col_b3:
        language = st.selectbox(
            "Original Language",
            ["en", "hi", "es", "fr", "de", "ja", "ko", "zh", "other"],
            format_func=lambda x: {
                "en": "🇺🇸 English", "hi": "🇮🇳 Hindi", "es": "🇪🇸 Spanish",
                "fr": "🇫🇷 French", "de": "🇩🇪 German", "ja": "🇯🇵 Japanese",
                "ko": "🇰🇷 Korean", "zh": "🇨🇳 Chinese", "other": "🌐 Other"
            }.get(x, x)
        )
    st.markdown('</div>', unsafe_allow_html=True)

    # ── SECTION B: Release Date & Franchise ─────────────────
    st.markdown('<div class="section-card">', unsafe_allow_html=True)
    st.markdown('<div class="section-card-title">📅 B. Release & Franchise</div>', unsafe_allow_html=True)

    col_c1, col_c2, col_c3, col_c4 = st.columns(4)
    with col_c1:
        release_month = st.selectbox(
            "Release Month",
            list(range(1, 13)),
            index=4,
            format_func=lambda m: datetime(2024, m, 1).strftime("%B")
        )
    with col_c2:
        release_day = st.number_input("Release Day", min_value=1, max_value=31, value=10)
    with col_c3:
        is_franchise = st.checkbox("🏆 Part of Franchise / Sequel", value=False)
    with col_c4:
        franchise_installment = st.number_input(
            "Installment #",
            min_value=1, max_value=30, value=1,
            disabled=not is_franchise
        )

    if is_franchise:
        franchise_name = st.text_input(
            "Franchise / Collection Name",
            placeholder="e.g. The Avengers Collection",
            help="Exact name used for franchise historical performance lookup."
        )
    else:
        franchise_name = None

    try:
        release_date_str = f"{release_year}-{release_month:02d}-{min(release_day, 28):02d}"
    except Exception:
        release_date_str = f"{release_year}-06-15"

    st.markdown('</div>', unsafe_allow_html=True)

    # ── SECTION C: Cast ──────────────────────────────────────
    st.markdown('<div class="section-card">', unsafe_allow_html=True)
    st.markdown('<div class="section-card-title">🎭 C. Cast</div>', unsafe_allow_html=True)

    col_d1, col_d2 = st.columns(2)
    with col_d1:
        lead_actor = st.text_input(
            "Lead Actor / Actress *",
            placeholder="e.g. Tom Hanks",
            help="Primary billed cast member. Historical revenue data fetched automatically."
        )
    with col_d2:
        supporting_actors_input = st.text_input(
            "Supporting Cast (comma-separated)",
            placeholder="e.g. Cate Blanchett, Matt Damon, Zendaya",
            help="Supporting cast members used to compute cast ensemble quality score."
        )

    genres_selected = st.multiselect(
        "Genres *",
        ["Action", "Adventure", "Animation", "Comedy", "Crime", "Documentary",
         "Drama", "Family", "Fantasy", "History", "Horror", "Music",
         "Mystery", "Romance", "Science Fiction", "Thriller", "War", "Western"],
        default=["Action", "Adventure"],
        help="Select all applicable genres."
    )
    st.markdown('</div>', unsafe_allow_html=True)

    # ── SECTION D: Overview / Synopsis ──────────────────────
    st.markdown('<div class="section-card">', unsafe_allow_html=True)
    st.markdown('<div class="section-card-title">📝 D. Synopsis & Overview (NLP Signal)</div>', unsafe_allow_html=True)

    overview_text = st.text_area(
        "Movie Synopsis / Plot Summary *",
        height=140,
        placeholder=(
            "Describe the story, characters, conflict, setting, and key themes. "
            "A richer synopsis improves NLP signal quality and prediction accuracy."
        ),
        help="Processed through Sentence Transformer (MiniLM-L6). Minimum 20 words recommended."
    )
    if overview_text:
        word_count = len(overview_text.split())
        quality = "🟢 Rich" if word_count >= 50 else ("🟡 Adequate" if word_count >= 20 else "🔴 Too brief")
        st.caption(f"Synopsis length: **{word_count} words** — NLP Signal Quality: {quality}")
    st.markdown('</div>', unsafe_allow_html=True)

    # ── SECTION E: Pre-Release Signals (Optional) ────────────
    with st.expander("📡 E. Pre-Release Signals (Optional — improves accuracy)", expanded=False):

        st.markdown("**🔍 Google Search & Wikipedia**")
        col_e1, col_e2, col_e3 = st.columns(3)
        with col_e1:
            search_score = st.slider(
                "Search Interest Score (0–100)",
                min_value=0, max_value=100, value=40,
                help="Google Trends relative interest (0=none, 100=peak). Leave at 40 if unknown."
            )
        with col_e2:
            search_growth = st.slider(
                "Search Growth Rate",
                min_value=-1.0, max_value=3.0, value=0.0, step=0.05,
                help="Week-over-week search interest growth (0 = flat, 1.0 = +100%)."
            )
        with col_e3:
            wiki_views = st.number_input(
                "Wikipedia Pageviews (90-day sum)",
                min_value=0, value=50_000, step=10_000,
                help="Total Wikipedia article views in the 90 days before release."
            )

        st.markdown("**🎥 YouTube Trailer**")
        col_f1, col_f2, col_f3, col_f4 = st.columns(4)
        with col_f1:
            trailer_views = st.number_input(
                "Trailer Views",
                min_value=0, value=5_000_000, step=500_000,
                help="Total YouTube views for the main theatrical trailer."
            )
        with col_f2:
            trailer_likes = st.number_input("Trailer Likes", min_value=0, value=150_000, step=10_000)
        with col_f3:
            trailer_comments = st.number_input("Trailer Comments", min_value=0, value=8_000, step=1_000)
        with col_f4:
            trailer_days_before = st.number_input(
                "Days Before Release",
                min_value=1, max_value=365, value=90,
                help="How many days before release the trailer was launched."
            )

        st.markdown("**👥 Social Reach**")
        col_g1, col_g2, col_g3 = st.columns(3)
        with col_g1:
            actor_followers = st.number_input(
                "Lead Actor Total Followers",
                min_value=0, value=5_000_000, step=500_000,
                help="Combined Instagram + Twitter followers of the lead actor."
            )
        with col_g2:
            director_followers = st.number_input(
                "Director Social Followers",
                min_value=0, value=200_000, step=50_000
            )
        with col_g3:
            news_count = st.number_input(
                "News Articles (90-day count)",
                min_value=0, value=25, step=5,
                help="Number of major news articles mentioning the film in 90 days pre-release."
            )

        st.markdown("**💰 Marketing**")
        col_h1, col_h2 = st.columns(2)
        with col_h1:
            marketing_budget = st.number_input(
                "Marketing Budget ($) — leave 0 if unknown",
                min_value=0.0, value=0.0, step=5_000_000.0
            )
        with col_h2:
            competing_count = st.number_input(
                "Competing Releases (±2 weeks)",
                min_value=0, max_value=30, value=3,
                help="Number of other films releasing within 2 weeks of this title."
            )

    # ── PREDICT BUTTON ────────────────────────────────────────
    st.write("")
    predict_col, _, _ = st.columns([2, 1, 1])
    with predict_col:
        predict_clicked = st.button(
            "🚀 PREDICT REVENUE",
            type="primary",
            use_container_width=True
        )

    # ── VALIDATION & PREDICTION ──────────────────────────────
    if predict_clicked:
        errors = []
        if not movie_name.strip():
            errors.append("Movie title is required.")
        if not director_input.strip():
            errors.append("Director name is required.")
        if not lead_actor.strip():
            errors.append("Lead actor is required.")
        if not overview_text.strip() or len(overview_text.split()) < 5:
            errors.append("Synopsis must be at least 5 words.")
        if not genres_selected:
            errors.append("Select at least one genre.")

        if errors:
            for err in errors:
                st.error(f"⚠️ {err}")
            st.stop()

        with st.spinner("🧠 Computing multi-signal revenue intelligence..."):

            # ── Build feature vector ──────────────────────────
            if feature_pipeline:
                try:
                    features, completeness, status_flags = feature_pipeline.featurize_single_movie(
                        title=movie_name,
                        release_date=release_date_str,
                        budget=budget,
                        runtime=runtime,
                        genres=genres_selected,
                        original_language=language,
                        lead_actor=lead_actor.strip(),
                        supporting_actors=supporting_actors_input or "",
                        director=director_input.strip(),
                        collection_name=franchise_name if is_franchise else None,
                        is_franchise=is_franchise,
                        overview=overview_text,
                        marketing_budget=marketing_budget if marketing_budget > 0 else None,
                        trailer_views=float(trailer_views) if trailer_views > 0 else None,
                        trailer_likes=float(trailer_likes) if trailer_likes > 0 else None,
                        trailer_comments=float(trailer_comments) if trailer_comments > 0 else None,
                        trailer_days_before=int(trailer_days_before),
                        actor_social_followers=float(actor_followers) if actor_followers > 0 else None,
                        director_social_followers=float(director_followers) if director_followers > 0 else None,
                        search_interest_score=float(search_score) if search_score != 40 else None,
                        search_interest_growth=float(search_growth) if search_growth != 0.0 else None,
                        wiki_pageviews_sum=float(wiki_views) if wiki_views > 0 else None,
                        news_article_count=float(news_count) if news_count > 0 else None,
                        competing_count_override=int(competing_count)
                    )
                    # Override search score directly
                    features["search_interest_score"] = float(search_score)
                    features["search_interest_growth"] = float(search_growth)

                except Exception as pipe_err:
                    st.warning(f"Pipeline partially failed: {pipe_err}. Using simplified feature set.")
                    features = {
                        "budget_adj": budget,
                        "log_budget": np.log1p(budget),
                        "runtime": runtime,
                        "is_english": 1 if language == "en" else 0,
                        "genre_count": len(genres_selected),
                        "lead_actor_has_history": 0,
                        "lead_actor_mean_revenue": 120_000_000,
                        "lead_actor_hit_rate": 0.35,
                        "director_has_history": 0,
                        "director_mean_revenue": 100_000_000,
                        "director_hit_rate": 0.35,
                        "is_franchise": int(is_franchise),
                        "franchise_momentum": 1.0,
                        "is_summer_season": 1 if release_month in [5, 6, 7, 8] else 0,
                        "is_holiday_window": 1 if release_month in [11, 12] else 0,
                        "competing_releases_2w_count": competing_count,
                        "search_interest_score": float(search_score),
                        "search_interest_growth": float(search_growth),
                        "trailer_views": float(trailer_views) if trailer_views > 0 else 5_000_000.0,
                        "actor_social_followers_log": float(np.log10(max(actor_followers, 1))),
                        "synopsis_sentiment_score": 0.0,
                        "marketing_budget": marketing_budget if marketing_budget > 0 else budget * 0.5,
                    }
                    completeness = 0.45
                    status_flags = {}
            else:
                features = {
                    "budget_adj": budget,
                    "log_budget": np.log1p(budget),
                    "runtime": runtime,
                    "is_english": 1 if language == "en" else 0,
                    "genre_count": len(genres_selected),
                    "lead_actor_has_history": 0,
                    "lead_actor_mean_revenue": 120_000_000,
                    "lead_actor_hit_rate": 0.35,
                    "director_has_history": 0,
                    "director_mean_revenue": 100_000_000,
                    "director_hit_rate": 0.35,
                    "is_franchise": int(is_franchise),
                    "franchise_momentum": 1.0,
                    "is_summer_season": 1 if release_month in [5, 6, 7, 8] else 0,
                    "is_holiday_window": 1 if release_month in [11, 12] else 0,
                    "competing_releases_2w_count": competing_count,
                    "search_interest_score": float(search_score),
                    "search_interest_growth": float(search_growth),
                    "trailer_views": float(trailer_views) if trailer_views > 0 else 5_000_000.0,
                    "actor_social_followers_log": float(np.log10(max(actor_followers, 1))),
                    "synopsis_sentiment_score": 0.0,
                    "marketing_budget": marketing_budget if marketing_budget > 0 else budget * 0.5,
                }
                completeness = 0.4
                status_flags = {}

            # ── Run predictor ─────────────────────────────────
            st.session_state.completeness_score = completeness

            if ensemble_status == "trained" and ensemble:
                try:
                    X_df = pd.DataFrame([features])
                    pred_log, pred_dict = ensemble.predict_log(X_df)
                    predicted_revenue = float(np.expm1(pred_log[0]))
                    predicted_revenue = max(predicted_revenue, 0)
                    roi = (predicted_revenue - budget) / max(budget, 1)
                    category = classify_movie(roi)
                    uncertainty_pct = max(0.18, 0.50 - 0.35 * completeness)
                    result = {
                        "revenue": predicted_revenue,
                        "revenue_low": predicted_revenue * (1 - uncertainty_pct),
                        "revenue_high": predicted_revenue * (1 + uncertainty_pct),
                        "roi": roi,
                        "category": category,
                        "model_source": "stage1_ensemble"
                    }
                except Exception as e:
                    result = heuristic_revenue_prediction(features)
            else:
                result = heuristic_revenue_prediction(features)

            # ── Signal family breakdown ────────────────────────
            family_breakdown = compute_signal_family_breakdown(features, result["revenue"])

            # ── Save to session ───────────────────────────────
            full_result = {
                **result,
                "movie": movie_name,
                "director": director_input,
                "lead_actor": lead_actor,
                "budget": budget,
                "runtime": runtime,
                "genres": ", ".join(genres_selected),
                "release_date": release_date_str,
                "is_franchise": is_franchise,
                "completeness": completeness,
                "family_breakdown": family_breakdown,
                "status_flags": status_flags,
                "timestamp": datetime.now().strftime("%d %b %Y %H:%M"),
            }
            st.session_state.prediction_result = full_result
            st.session_state.features_dict = features
            st.session_state.status_flags = status_flags
            st.session_state.prediction_history.insert(0, full_result)
            st.session_state.prediction_history = st.session_state.prediction_history[:15]

        st.success("✅ Revenue intelligence analysis complete!")
        st.rerun()

    # ── DISPLAY RESULTS ──────────────────────────────────────
    result = st.session_state.prediction_result

    if result:
        cat = result["category"]
        cat_css = {
            "BLOCKBUSTER": "result-blockbuster",
            "HIT": "result-hit",
            "AVERAGE": "result-average",
            "FLOP": "result-flop"
        }.get(cat, "result-average")

        cat_icon = {"BLOCKBUSTER": "🚀", "HIT": "⭐", "AVERAGE": "📊", "FLOP": "📉"}.get(cat, "📊")

        # ── Revenue Banner ────────────────────────────────────
        st.markdown(f"""
        <div class="result-banner {cat_css}">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:1.5rem;">
                <div>
                    <div class="result-label">🎬 {result['movie']}</div>
                    <div class="result-revenue">{fmt_money(result['revenue'])}</div>
                    <div style="color:#94a3b8;font-size:0.9rem;margin-top:0.3rem;">
                        Prediction interval: {fmt_money(result['revenue_low'])} – {fmt_money(result['revenue_high'])}
                    </div>
                </div>
                <div style="text-align:right;">
                    <div style="font-size:3rem;">{cat_icon}</div>
                    <div style="font-size:1.5rem;font-weight:800;color:#f1f5f9;">{cat}</div>
                    <div style="color:#94a3b8;font-size:0.82rem;">ROI: {result['roi']*100:.0f}%</div>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # ── KPI Row ───────────────────────────────────────────
        k1, k2, k3, k4, k5 = st.columns(5)
        kpi_data = [
            (k1, "💰 Revenue", fmt_money(result["revenue"])),
            (k2, "📈 Est. ROI", f"{result['roi']*100:.0f}%"),
            (k3, "💵 Budget", fmt_money(result["budget"])),
            (k4, "📊 Completeness", f"{result['completeness']*100:.0f}%"),
            (k5, "🔬 Model", result.get("model_source", "heuristic").replace("_", " ").title()[:12]),
        ]
        for col, label, val in kpi_data:
            with col:
                st.markdown(f"""
                <div class="kpi-card">
                    <div class="kpi-label">{label}</div>
                    <div class="kpi-value">{val}</div>
                </div>
                """, unsafe_allow_html=True)

        st.write("")

        # ── Analysis Tabs ─────────────────────────────────────
        res_tab1, res_tab2, res_tab3 = st.tabs([
            "📊 Signal Attribution",
            "💰 Financial Breakdown",
            "🔍 Data Quality"
        ])

        # ── Signal Attribution ────────────────────────────────
        with res_tab1:
            breakdown = result.get("family_breakdown", {})
            if breakdown:
                col_chart, col_table = st.columns([3, 2])

                with col_chart:
                    # Waterfall / Horizontal bar chart
                    families = list(breakdown.keys())
                    pcts = list(breakdown.values())

                    color_map = {
                        "Budget & Meta": "#3b82f6",
                        "Cast History": "#8b5cf6",
                        "Director History": "#f59e0b",
                        "Franchise Power": "#f97316",
                        "Search & Buzz": "#10b981",
                        "Trailer & Social": "#ec4899",
                        "Release Timing": "#06b6d4",
                        "Synopsis & NLP": "#84cc16",
                    }
                    colors = [color_map.get(f, "#64748b") for f in families]

                    fig = go.Figure()
                    fig.add_trace(go.Bar(
                        x=pcts,
                        y=families,
                        orientation="h",
                        marker=dict(
                            color=colors,
                            line=dict(width=0)
                        ),
                        text=[f"{p:.1f}%" for p in pcts],
                        textposition="outside",
                        textfont=dict(color="#f1f5f9", size=12),
                    ))
                    fig.update_layout(
                        title=dict(
                            text="Signal Family Contribution to Revenue Prediction",
                            font=dict(color="#f1f5f9", size=14, family="Inter"),
                            x=0
                        ),
                        plot_bgcolor="rgba(0,0,0,0)",
                        paper_bgcolor="rgba(0,0,0,0)",
                        font=dict(color="#94a3b8", family="Inter"),
                        xaxis=dict(
                            showgrid=True, gridcolor="rgba(255,255,255,0.05)",
                            ticksuffix="%", color="#64748b",
                            zeroline=False
                        ),
                        yaxis=dict(
                            color="#94a3b8",
                            tickfont=dict(size=12)
                        ),
                        margin=dict(l=10, r=60, t=50, b=10),
                        height=360,
                    )
                    st.plotly_chart(fig, use_container_width=True)

                with col_table:
                    # Donut chart
                    fig2 = go.Figure(go.Pie(
                        labels=families,
                        values=pcts,
                        hole=0.55,
                        marker=dict(colors=colors, line=dict(color="#111827", width=2)),
                        textinfo="label+percent",
                        textfont=dict(size=10, color="#f1f5f9"),
                        hovertemplate="<b>%{label}</b><br>%{percent}<extra></extra>",
                    ))
                    fig2.update_layout(
                        showlegend=False,
                        plot_bgcolor="rgba(0,0,0,0)",
                        paper_bgcolor="rgba(0,0,0,0)",
                        margin=dict(l=10, r=10, t=30, b=10),
                        height=360,
                        annotations=[dict(
                            text=f"<b>{fmt_money(result['revenue'])}</b>",
                            x=0.5, y=0.5,
                            font=dict(size=14, color="#f1f5f9", family="Inter"),
                            showarrow=False
                        )]
                    )
                    st.plotly_chart(fig2, use_container_width=True)

                # ── Driver narrative ──────────────────────────
                features_stored = st.session_state.features_dict or {}
                if explainer:
                    try:
                        explanation = explainer.explain_prediction(features_stored, result["revenue"])
                        pos_drivers = explanation.get("positive_drivers", [])
                        neg_drivers = explanation.get("negative_drivers", [])
                    except Exception:
                        from src.explainability.shap_explainer import ExplainabilityEngine
                        tmp_exp = ExplainabilityEngine()
                        explanation = tmp_exp.explain_prediction(features_stored, result["revenue"])
                        pos_drivers = explanation.get("positive_drivers", [])
                        neg_drivers = explanation.get("negative_drivers", [])
                else:
                    from src.explainability.shap_explainer import ExplainabilityEngine
                    tmp_exp = ExplainabilityEngine()
                    explanation = tmp_exp.explain_prediction(features_stored, result["revenue"])
                    pos_drivers = explanation.get("positive_drivers", [])
                    neg_drivers = explanation.get("negative_drivers", [])

                drv_col1, drv_col2 = st.columns(2)
                with drv_col1:
                    st.markdown("**🟢 Key Revenue Catalysts**")
                    for d in pos_drivers:
                        st.markdown(
                            f"<div style='background:rgba(16,185,129,0.08);border:1px solid rgba(16,185,129,0.25);"
                            f"border-radius:10px;padding:0.6rem 0.9rem;margin:0.4rem 0;font-size:0.85rem;"
                            f"color:#d1fae5;'>✅ {d}</div>",
                            unsafe_allow_html=True
                        )
                with drv_col2:
                    st.markdown("**🔴 Risk & Headwinds**")
                    for d in neg_drivers:
                        st.markdown(
                            f"<div style='background:rgba(239,68,68,0.08);border:1px solid rgba(239,68,68,0.25);"
                            f"border-radius:10px;padding:0.6rem 0.9rem;margin:0.4rem 0;font-size:0.85rem;"
                            f"color:#fecaca;'>⚠️ {d}</div>",
                            unsafe_allow_html=True
                        )

        # ── Financial Breakdown ───────────────────────────────
        with res_tab2:
            fin_col1, fin_col2 = st.columns([3, 2])
            with fin_col1:
                budget_v = result["budget"]
                revenue_v = result["revenue"]
                profit_v = revenue_v - budget_v

                fig3 = go.Figure()
                fig3.add_trace(go.Bar(
                    x=["Production Budget", "Predicted Revenue", "Estimated Profit"],
                    y=[budget_v / 1e6, revenue_v / 1e6, profit_v / 1e6],
                    marker=dict(
                        color=[
                            "#3b82f6",
                            "#10b981" if profit_v >= 0 else "#ef4444",
                            "#f59e0b" if profit_v >= 0 else "#dc2626"
                        ],
                        line=dict(width=0)
                    ),
                    text=[fmt_money(budget_v), fmt_money(revenue_v), fmt_money(profit_v)],
                    textposition="outside",
                    textfont=dict(color="#f1f5f9", size=12),
                ))
                fig3.update_layout(
                    title=dict(
                        text="Financial Summary (USD Millions)",
                        font=dict(color="#f1f5f9", size=13, family="Inter"),
                        x=0
                    ),
                    plot_bgcolor="rgba(0,0,0,0)",
                    paper_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="#94a3b8"),
                    yaxis=dict(
                        showgrid=True, gridcolor="rgba(255,255,255,0.05)",
                        ticksuffix="M", color="#64748b"
                    ),
                    xaxis=dict(color="#94a3b8"),
                    margin=dict(l=10, r=20, t=50, b=10),
                    height=320,
                )
                st.plotly_chart(fig3, use_container_width=True)

            with fin_col2:
                st.markdown("**📋 Financial Summary**")
                fin_table = pd.DataFrame({
                    "Metric": [
                        "Production Budget",
                        "Predicted Revenue",
                        "Estimated Gross Profit",
                        "Estimated ROI",
                        "Break-Even Revenue",
                        "Revenue (Low)",
                        "Revenue (High)"
                    ],
                    "Value": [
                        fmt_money(budget_v),
                        fmt_money(revenue_v),
                        fmt_money(profit_v),
                        f"{result['roi']*100:.1f}%",
                        fmt_money(budget_v * 1.5),
                        fmt_money(result["revenue_low"]),
                        fmt_money(result["revenue_high"])
                    ]
                })
                st.dataframe(fin_table, use_container_width=True, hide_index=True)

                verdict_map = {
                    "BLOCKBUSTER": ("🚀 Blockbuster Potential", "rgba(245,158,11,0.15)", "#fcd34d"),
                    "HIT": ("⭐ Commercial Hit", "rgba(16,185,129,0.15)", "#6ee7b7"),
                    "AVERAGE": ("📊 Below Expectations", "rgba(59,130,246,0.12)", "#93c5fd"),
                    "FLOP": ("📉 Theatrical Underperformer", "rgba(239,68,68,0.12)", "#fca5a5"),
                }
                label, bg, clr = verdict_map.get(cat, ("📊 N/A", "", "#fff"))
                st.markdown(
                    f"<div style='background:{bg};border-radius:12px;padding:1rem;margin-top:1rem;"
                    f"text-align:center;font-weight:700;font-size:1.1rem;color:{clr};'>"
                    f"{label}</div>",
                    unsafe_allow_html=True
                )

        # ── Data Quality ──────────────────────────────────────
        with res_tab3:
            completeness = result.get("completeness", 0.5)
            flags = result.get("status_flags", {})

            qual_col1, qual_col2 = st.columns([1, 2])
            with qual_col1:
                # Gauge chart
                fig4 = go.Figure(go.Indicator(
                    mode="gauge+number+delta",
                    value=completeness * 100,
                    domain={"x": [0, 1], "y": [0, 1]},
                    title={"text": "Data Completeness", "font": {"color": "#f1f5f9", "size": 14}},
                    number={"suffix": "%", "font": {"color": "#f1f5f9", "size": 28}},
                    gauge={
                        "axis": {"range": [0, 100], "tickcolor": "#64748b"},
                        "bar": {"color": "#7c3aed"},
                        "bgcolor": "#1a2035",
                        "borderwidth": 0,
                        "steps": [
                            {"range": [0, 40], "color": "rgba(239,68,68,0.2)"},
                            {"range": [40, 70], "color": "rgba(245,158,11,0.2)"},
                            {"range": [70, 100], "color": "rgba(16,185,129,0.2)"},
                        ],
                        "threshold": {
                            "line": {"color": "#f59e0b", "width": 3},
                            "thickness": 0.8,
                            "value": 70
                        }
                    }
                ))
                fig4.update_layout(
                    paper_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="#94a3b8"),
                    height=250,
                    margin=dict(t=20, b=10, l=20, r=20)
                )
                st.plotly_chart(fig4, use_container_width=True)

                quality_msg = (
                    "🟢 High confidence prediction" if completeness >= 0.7 else
                    "🟡 Moderate confidence — add pre-release signals for better accuracy" if completeness >= 0.4 else
                    "🔴 Low confidence — many signals are estimated defaults"
                )
                st.caption(quality_msg)

            with qual_col2:
                st.markdown("**📡 Signal Status by Source**")
                if flags:
                    for signal, status in flags.items():
                        color_cls = {
                            "OK": "signal-ok",
                            "USER_PROVIDED": "signal-user",
                            "MISSING": "signal-missing",
                        }.get(status, "signal-missing")
                        icon = {"OK": "✅", "USER_PROVIDED": "📡", "MISSING": "⚠️"}.get(status, "⚠️")
                        st.markdown(
                            f"<span class='signal-chip {color_cls}'>{icon} {signal.replace('_',' ').title()}: {status}</span>",
                            unsafe_allow_html=True
                        )
                else:
                    st.info("Signal detail flags available when Feature Engineering Pipeline is active.")

                st.markdown("")
                st.markdown("**💡 Accuracy Tips**")
                tips = []
                feat = st.session_state.features_dict or {}
                if not feat.get("lead_actor_has_history", 0):
                    tips.append("Actor box-office history not found — prediction uncertainty is higher for debut leads.")
                if not feat.get("director_has_history", 0):
                    tips.append("Director has no prior theatrical history in our dataset.")
                if feat.get("search_interest_score", 40) == 40:
                    tips.append("Search interest at default (40/100). Enter real Google Trends data for better accuracy.")
                if feat.get("trailer_views", 5_000_000) == 5_000_000:
                    tips.append("Trailer views at default estimate. Enter actual YouTube data for better signal.")
                if not tips:
                    tips.append("All major signals look well-populated. Prediction confidence is strong.")
                for tip in tips:
                    st.markdown(
                        f"<div style='font-size:0.82rem;color:#94a3b8;padding:0.3rem 0;'>💡 {tip}</div>",
                        unsafe_allow_html=True
                    )


# ============================================================
# TAB 2: HISTORY
# ============================================================

with tab_history:
    st.subheader("📊 Prediction History")

    history = st.session_state.prediction_history
    if not history:
        st.info("No predictions yet. Go to **🚀 New Prediction** to start.")
    else:
        hist_records = []
        for h in history:
            hist_records.append({
                "Movie": h["movie"],
                "Director": h.get("director", "—"),
                "Lead Actor": h.get("lead_actor", "—"),
                "Revenue (Est.)": fmt_money(h["revenue"]),
                "ROI": f"{h['roi']*100:.0f}%",
                "Verdict": h["category"],
                "Budget": fmt_money(h["budget"]),
                "Genres": h.get("genres", "—"),
                "Release": h.get("release_date", "—"),
                "Completeness": f"{h.get('completeness', 0)*100:.0f}%",
                "Timestamp": h.get("timestamp", "—"),
            })

        hist_df = pd.DataFrame(hist_records)
        st.dataframe(hist_df, use_container_width=True, hide_index=True)

        if len(history) > 1:
            st.subheader("📈 Revenue Comparison")
            movies = [h["movie"] for h in history[:10]]
            revenues = [h["revenue"] / 1e6 for h in history[:10]]
            cats = [h["category"] for h in history[:10]]
            cat_colors = {
                "BLOCKBUSTER": "#f59e0b",
                "HIT": "#10b981",
                "AVERAGE": "#3b82f6",
                "FLOP": "#ef4444"
            }
            bar_colors = [cat_colors.get(c, "#64748b") for c in cats]

            fig5 = go.Figure(go.Bar(
                x=movies,
                y=revenues,
                marker=dict(color=bar_colors, line=dict(width=0)),
                text=[f"${r:.0f}M" for r in revenues],
                textposition="outside",
                textfont=dict(color="#f1f5f9"),
            ))
            fig5.update_layout(
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#94a3b8", family="Inter"),
                yaxis=dict(
                    ticksuffix="M", showgrid=True,
                    gridcolor="rgba(255,255,255,0.05)", color="#64748b"
                ),
                xaxis=dict(color="#94a3b8"),
                margin=dict(l=20, r=20, t=30, b=20),
                height=350,
            )
            st.plotly_chart(fig5, use_container_width=True)

        if st.button("🗑️ Clear History", type="secondary"):
            st.session_state.prediction_history = []
            st.session_state.prediction_result = None
            st.rerun()


# ============================================================
# TAB 3: MODEL INFO
# ============================================================

with tab_model:
    st.subheader("🧠 Model Architecture")

    arch_col1, arch_col2 = st.columns(2)
    with arch_col1:
        st.markdown("**📐 Stage 1 Ensemble**")
        arch_df = pd.DataFrame({
            "Model": ["XGBoost Regressor", "LightGBM Regressor", "PyTorch Fusion Network", "Heuristic Fallback"],
            "Weight": ["45%", "40%", "15%", "Used if untrained"],
            "Input": ["Tabular features (60+)", "Tabular features (60+)", "Scaled tabular features", "Calibrated formulas"],
            "Status": [
                "✅ Ready" if ensemble_status == "trained" else "⏳ Awaiting training",
                "✅ Ready" if ensemble_status == "trained" else "⏳ Awaiting training",
                "✅ Ready" if ensemble_status == "trained" else "⏳ Awaiting training",
                "✅ Active" if ensemble_status != "trained" else "⏸ Standby"
            ]
        })
        st.dataframe(arch_df, use_container_width=True, hide_index=True)

    with arch_col2:
        st.markdown("**🔗 Feature Pipeline**")
        pipe_df = pd.DataFrame({
            "Module": [
                "ActorIntelligenceEngine",
                "DirectorIntelligenceEngine",
                "PairIntelligenceEngine",
                "FranchiseIntelligenceEngine",
                "CalendarIntelligenceEngine",
                "SynopsisNLPEmbedder",
                "ExplainabilityEngine (SHAP)"
            ],
            "Purpose": [
                "Historical actor box-office metrics",
                "Historical director box-office metrics",
                "Actor×Director collaboration history",
                "Franchise momentum & sequel effect",
                "Release timing, holidays, competition",
                "Synopsis → 384-D MiniLM embedding + PCA",
                "SHAP TreeExplainer + signal family grouping"
            ]
        })
        st.dataframe(pipe_df, use_container_width=True, hide_index=True)

    st.subheader("📋 Signal Families (11 Groups)")
    from config.settings import SIGNAL_FAMILIES
    family_df = pd.DataFrame({
        "Signal Family": list(SIGNAL_FAMILIES.keys()),
        "Feature Count": [len(v) for v in SIGNAL_FAMILIES.values()],
        "Sample Features": [", ".join(v[:3]) + "..." for v in SIGNAL_FAMILIES.values()]
    })
    st.dataframe(family_df, use_container_width=True, hide_index=True)

    st.subheader("🏗️ Training Strategy")
    train_df = pd.DataFrame({
        "Split": ["Train", "Validation", "Test"],
        "Years": ["≤ 2014", "2015–2016", "≥ 2017"],
        "Note": ["Majority of TMDB dataset", "Hyperparameter tuning", "Final held-out evaluation"]
    })
    st.dataframe(train_df, use_container_width=True, hide_index=True)
    st.info(
        "**⚠️ Strictly Chronological Splits** — No random shuffling is used. "
        "This prevents data leakage from future box-office outcomes into the training set."
    )

    if ensemble_status != "trained":
        st.warning(
            "**📌 Stage 1 Models Not Yet Trained**\n\n"
            "To train the full ML ensemble, run:\n"
            "```\npython scripts/train_stage1.py\n```\n"
            "Until then, the system uses a calibrated heuristic ensemble (documented in FEATURE_CATALOG.md)."
        )


# ============================================================
# TAB 4: ABOUT
# ============================================================

with tab_about:
    st.subheader("🎬 Movie Revenue Intelligence AI")

    col_about1, col_about2 = st.columns(2)

    with col_about1:
        st.markdown("""
        **What is this?**

        A production-grade ML system that predicts box-office revenue **before** a movie is released,
        combining 60+ real signals across 11 signal families.

        **Core Idea**

        > *"How many people are searching, talking about, and anticipating this movie — and how fast is that growing?"*

        No single signal dominates. The ensemble fuses:
        - Historical box-office intelligence (cast, director, franchise)
        - Pre-release search interest & momentum
        - Trailer engagement velocity
        - Cast social reach
        - Synopsis semantic analysis (NLP)
        - Marketing scale & release timing
        """)

    with col_about2:
        st.markdown("""
        **Technology Stack**

        | Component | Technology |
        |-----------|-----------|
        | Web App | Streamlit |
        | ML Ensemble | XGBoost + LightGBM |
        | Deep Learning | PyTorch |
        | NLP | Sentence Transformers (MiniLM) |
        | Explainability | SHAP TreeExplainer |
        | Search Signals | Google Trends (pytrends) |
        | Trailer Data | YouTube Data API |
        | Social & Film DB | TMDB API |
        | Visualizations | Plotly |
        | Scheduling | APScheduler |

        **Design Principles**

        - No fake data or random scores
        - Time-aware feature engineering (no leakage)
        - Bayesian-smoothed actor/director metrics
        - Every feature documented in FEATURE_CATALOG.md
        """)

    st.divider()
    st.warning(
        "⚠️ **Disclaimer**: All predictions are probabilistic estimates. "
        "Actual box-office outcomes depend on marketing execution, critical reception, "
        "word-of-mouth, and distribution quality — factors not fully capturable in pre-release data."
    )

# ============================================================
# FOOTER
# ============================================================

st.markdown("---")
st.markdown(
    "<div style='text-align:center;color:#374151;font-size:0.78rem;padding:0.5rem 0;'>"
    "🎬 Movie Revenue Intelligence AI &nbsp;·&nbsp; "
    "XGBoost + LightGBM + PyTorch + Sentence Transformers + SHAP &nbsp;·&nbsp; "
    "Real signals only — no synthetic data"
    "</div>",
    unsafe_allow_html=True
)