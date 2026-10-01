# 📋 MOVIE REVENUE INTELLIGENCE AI — FEATURE CATALOG

This catalog formally defines every feature in the **Movie Revenue Intelligence AI** platform, documenting its mathematical definition, primary data source, time window, signal availability group, signal family, and missing-value protocol.

---

## 🧭 Signal Availability Classification (3-Tier Rule)

In strict accordance with ML engineering best practices for pre-release forecasting, every signal is classified into one of three availability tiers:

| Tier | Availability Group | Description | Handling in Pipeline |
|---|---|---|---|
| **A** | **HISTORICAL** | Historical movie metadata, cast/director records, release calendar, and franchise lineage. Available and verifiable for all historical titles. | Used in Stage 1 Base Model training. Strictly time-aware (filtered to $T < D$). |
| **B** | **BACK-FILLABLE PRE-RELEASE** | Pre-release interest signals whose historical values can be reconstructed via archival APIs (Google Trends weekly data, Wikipedia Pageviews API, GDELT event/news counts). | Used in Stage 1 Base Model training alongside Group A. |
| **C** | **SNAPSHOT-ONLY LIVE** | Live dynamic signals where platform APIs do not provide backdated daily history for past years (YouTube live trailer counters, live Reddit active comments, Instagram/X follower counts). | Used in Stage 2 Live Adjustment Model. History collected going forward via scheduled snapshots. |

---

## 🎯 Target Variable Definition

- **Primary Target**: Worldwide Box Office Revenue (`revenue_worldwide_adj`), measured in USD adjusted for inflation to base year 2026.
- **Secondary Target**: Domestic (North American) Box Office Revenue (`revenue_domestic_adj`).
- **Optimization Metric**: $\log(1 + \text{revenue})$.
- **Training Filter**: Movies with reported $\text{revenue} \le 0$ or $\text{budget} \le 0$ are treated as unverified/missing and dropped from supervised training sets. The count of dropped rows is strictly logged and reported.

---

## 📊 Comprehensive Feature Dictionary

### 1. Financial & Meta Features (Group A)

| Feature Name | Signal Family | Source | Time Window | Definition / Formula | Missing Value Protocol |
|---|---|---|---|---|---|
| `budget_adj` | Finance | TMDB / Box Office Mojo / The Numbers | At Announcement / Pre-production | Production budget adjusted for inflation to 2026 USD via US CPI | If missing or 0, dropped in training; in inference, flagged `budget_is_estimated` |
| `log_budget` | Finance | Derived | Pre-production | $\log_{10}(1 + \text{budget\_adj})$ | Inherited from `budget_adj` |
| `runtime` | Production | TMDB | Final Cut | Official runtime in minutes | Imputed with genre median; `runtime_is_missing` flag |
| `original_language` | Meta | TMDB | Production | ISO 639-1 language code (e.g. 'en', 'es', 'fr', 'hi', 'ja') | Category 'other' if unknown |
| `is_english` | Meta | Derived | Production | Binary: 1 if English, 0 otherwise | Default 0 |
| `genre_count` | Meta | TMDB | Production | Number of assigned genres | Value $\ge 1$ |
| `genre_*` (Action, Adventure, Drama, Sci-Fi, etc.) | Meta | TMDB | Production | Multi-hot binary indicator for top 18 genres | 0 if absent |

---

### 2. Temporal & Release Context (Group A)

| Feature Name | Signal Family | Source | Time Window | Definition / Formula | Missing Value Protocol |
|---|---|---|---|---|---|
| `release_month` | Timing | Theatrical Schedule | Pre-release | Month of release ($1 \dots 12$) | Mandatory input |
| `release_quarter` | Timing | Theatrical Schedule | Pre-release | Quarter of release ($1 \dots 4$) | Derived |
| `release_day_of_week` | Timing | Theatrical Schedule | Pre-release | Day of week ($0 = \text{Monday}, \dots, 6 = \text{Sunday}$) | Derived |
| `is_weekend_release` | Timing | Theatrical Schedule | Pre-release | 1 if release is Friday, Saturday, or Sunday | Derived |
| `is_summer_season` | Timing | Calendar | Pre-release | 1 if release month is May, June, July, or August | Derived |
| `is_holiday_window` | Timing | Holiday Calendar | Pre-release | 1 if release is within 7 days of Memorial Day, July 4, Thanksgiving, Christmas, or New Year | Derived |
| `days_to_nearest_holiday` | Timing | Holiday Calendar | Pre-release | $\min \| D - \text{Holiday} \|$ in calendar days | Derived |
| `competing_releases_2w_count` | Competition | TMDB Release Calendar | $[D - 14, D + 14]$ | Count of other theatrical releases in the same market within $\pm 2$ weeks | 0 if none found |
| `competing_releases_budget_sum` | Competition | TMDB Release Calendar | $[D - 14, D + 14]$ | Sum of production budgets of competing films in window | 0 if none |

---

### 3. Franchise & Lineage Intelligence (Group A)

| Feature Name | Signal Family | Source | Time Window | Definition / Formula | Missing Value Protocol |
|---|---|---|---|---|---|
| `is_franchise` | Franchise | TMDB Collections | Production | 1 if movie belongs to an established IP or collection | 0 if original |
| `franchise_installment_no` | Franchise | TMDB Collections | Strictly $< D$ | Sequential order in the franchise (1 = first) | 1 for original IP |
| `franchise_prior_avg_rev` | Franchise | Historical DB | Strictly $< D$ | Historical average inflation-adjusted revenue of past installments | Missing flag `franchise_history_missing=1`; imputed with global median |
| `franchise_prev_movie_rev` | Franchise | Historical DB | Strictly $< D$ | Inflation-adjusted revenue of the immediate predecessor film | Missing flag `franchise_history_missing=1` |
| `franchise_hit_rate` | Franchise | Historical DB | Strictly $< D$ | Proportion of previous franchise installments with $\text{ROI} \ge 2.0$ | Bayesian smoothed rate |
| `franchise_momentum` | Franchise | Historical DB | Strictly $< D$ | $\text{franchise\_prev\_movie\_rev} / \text{franchise\_prior\_avg\_rev}$ | 1.0 if no prior history |

---

### 4. Cast Intelligence (Lead & Supporting) (Group A - Strictly Time-Aware)

All actor features are computed strictly using films released before date $D - 21\text{ days}$ to prevent lookahead and revenue-settlement leakage.

| Feature Name | Signal Family | Source | Time Window | Definition / Formula | Missing Value Protocol |
|---|---|---|---|---|---|
| `lead_actor_movie_count` | Cast | TMDB Credits / DB | Strictly $< D$ | Total prior theatrical feature films starring the lead actor | 0 if debut film; never imputed |
| `lead_actor_has_history` | Cast | Derived | Strictly $< D$ | Binary flag: 1 if `lead_actor_movie_count` $> 0$, else 0 | 0 for debut |
| `lead_actor_mean_revenue` | Cast | Historical DB | Strictly $< D$ | Bayesian smoothed mean revenue: $\frac{N \cdot \bar{R} + M \cdot R_{\text{global}}}{N + M}$ ($M=3$) | Global mean if debut; `lead_actor_has_history=0` |
| `lead_actor_median_revenue`| Cast | Historical DB | Strictly $< D$ | Historical median revenue of prior films | Global median if debut |
| `lead_actor_max_revenue` | Cast | Historical DB | Strictly $< D$ | Highest revenue achieved in past filmography | 0 if debut |
| `lead_actor_avg_roi` | Cast | Historical DB | Strictly $< D$ | Average historical $\text{Revenue} / \text{Budget}$ | 1.0 if debut |
| `lead_actor_hit_count` | Cast | Historical DB | Strictly $< D$ | Count of past movies with $\text{ROI} \ge 2.0$ | 0 if debut |
| `lead_actor_flop_count` | Cast | Historical DB | Strictly $< D$ | Count of past movies with $\text{ROI} < 0.8$ | 0 if debut |
| `lead_actor_hit_rate` | Cast | Historical DB | Strictly $< D$ | Bayesian smoothed hit rate: $\frac{\text{hits} + 1.0}{\text{total} + 3.0}$ | $\approx 0.33$ prior if debut |
| `lead_actor_recent_3_avg_rev`| Cast | Historical DB | Strictly $< D$ | Mean revenue of actor's 3 most recent films before $D$ | Global mean if debut |
| `lead_actor_career_trend` | Cast | Derived | Strictly $< D$ | $\text{recent\_3\_avg\_rev} / \max(\text{mean\_revenue}, 1)$ | 1.0 if debut |
| `lead_actor_genre_hit_rate`| Cast | Historical DB | Strictly $< D$ | Hit rate restricted to the movie's primary genre | Overall hit rate fallback |
| `supporting_cast_strength` | Cast | Historical DB | Strictly $< D$ | Weighted average historical revenue of cast billing positions 2 through 5 | Global median if unknown |
| `cast_avg_success` | Cast | Historical DB | Strictly $< D$ | Mean hit rate across all top 5 billed actors | Global mean |

---

### 5. Director Intelligence (Group A - Strictly Time-Aware)

| Feature Name | Signal Family | Source | Time Window | Definition / Formula | Missing Value Protocol |
|---|---|---|---|---|---|
| `director_movie_count` | Director | TMDB Credits / DB | Strictly $< D$ | Total prior feature films directed before $D$ | 0 if debut |
| `director_has_history` | Director | Derived | Strictly $< D$ | Binary flag: 1 if `director_movie_count` $> 0$, else 0 | 0 for debut |
| `director_mean_revenue` | Director | Historical DB | Strictly $< D$ | Bayesian smoothed mean revenue of director's past films | Global director mean if debut |
| `director_max_revenue` | Director | Historical DB | Strictly $< D$ | Career peak historical box office | 0 if debut |
| `director_avg_roi` | Director | Historical DB | Strictly $< D$ | Average historical ROI before $D$ | 1.0 if debut |
| `director_hit_rate` | Director | Historical DB | Strictly $< D$ | Bayesian smoothed hit rate: $\frac{\text{hits} + 1.0}{\text{total} + 3.0}$ | Global prior if debut |
| `director_recent_3_avg_rev` | Director | Historical DB | Strictly $< D$ | Average revenue of director's last 3 films | Global mean if debut |
| `director_career_trend` | Director | Derived | Strictly $< D$ | $\text{recent\_3\_avg\_rev} / \max(\text{mean\_revenue}, 1)$ | 1.0 if debut |
| `director_genre_hit_rate` | Director | Historical DB | Strictly $< D$ | Director's hit rate within the current genre | Director overall hit rate |
| `director_franchise_exp` | Director | Historical DB | Strictly $< D$ | Count of prior franchise installments directed | 0 if none |

---

### 6. Actor-Director Pair Intelligence (Group A - Strictly Time-Aware)

| Feature Name | Signal Family | Source | Time Window | Definition / Formula | Missing Value Protocol |
|---|---|---|---|---|---|
| `pair_movies_together` | Pair | Historical DB | Strictly $< D$ | Number of prior feature collaborations between lead actor & director | 0 if never worked together |
| `pair_has_prior_collab` | Pair | Derived | Strictly $< D$ | Binary: 1 if `pair_movies_together` $> 0$, else 0 | 0 if never worked |
| `pair_avg_revenue` | Pair | Historical DB | Strictly $< D$ | Historical mean revenue of their joint films | Marked missing (`pair_history_missing=1`); imputed with neutral fallback |
| `pair_avg_roi` | Pair | Historical DB | Strictly $< D$ | Historical mean ROI of joint films | Neutral fallback |
| `pair_hit_rate` | Pair | Historical DB | Strictly $< D$ | Ratio of joint films that were hits ($\text{ROI} \ge 2.0$) | Neutral fallback |
| `pair_last_collab_revenue` | Pair | Historical DB | Strictly $< D$ | Revenue of their most recent prior collaboration | Neutral fallback |

---

### 7. Synopsis NLP Intelligence (Group A)

| Feature Name | Signal Family | Source | Time Window | Definition / Formula | Missing Value Protocol |
|---|---|---|---|---|---|
| `synopsis_char_length` | NLP | Synopsis Text | Pre-release | Character length of the official plot summary | 0 if missing |
| `synopsis_word_count` | NLP | Synopsis Text | Pre-release | Word count of the official plot summary | 0 if missing |
| `synopsis_sentiment_score` | NLP | TextBlob / VADER | Pre-release | Polarity score of synopsis text $[-1.0 \dots +1.0]$ | 0.0 (neutral) |
| `synopsis_subjectivity` | NLP | TextBlob / VADER | Pre-release | Subjectivity score of synopsis $[0.0 \dots 1.0]$ | 0.5 (average) |
| `synopsis_story_archetype` | NLP | Sentence Similarity | Pre-release | Cosine match against archetype anchors (Hero's Journey, Heist, Revenge, Underdog, Franchise Epic) | 'General' |
| `synopsis_pca_1` to `synopsis_pca_16` | NLP | SentenceTransformers `all-MiniLM-L6-v2` + PCA | Pre-release | 16-dimensional PCA projection of 384-dimensional dense sentence embeddings | Zero vector if synopsis missing |

---

### 8. Search Interest & Attention (Group B - Back-fillable)

| Feature Name | Signal Family | Source | Time Window | Definition / Formula | Missing Value Protocol |
|---|---|---|---|---|---|
| `search_interest_score` | Search | Google Trends API / Pytrends | $[D - 12\text{w}, D]$ | 0-100 relative search interest for "{Title} movie", anchored to reference benchmark | Wikipedia Pageviews fallback |
| `search_interest_growth` | Search | Google Trends / Wiki | $[D - 4\text{w}, D]$ vs $[D - 8\text{w}, D - 4\text{w}]$ | Percentage change: $\frac{S_{t} - S_{t-1}}{\max(S_{t-1}, 1)}$ | 0.0 if flat/missing |
| `search_interest_momentum`| Search | Google Trends / Wiki | Derivatives over 3 windows | Acceleration: $(\Delta S_{t} - \Delta S_{t-1})$ | 0.0 if missing |
| `search_actor_interest` | Search | Google Trends / Wiki | $[D - 12\text{w}, D]$ | Mean pre-release search index of lead actor | Cast popularity fallback |
| `search_director_interest`| Search | Google Trends / Wiki | $[D - 12\text{w}, D]$ | Mean pre-release search index of director | Director popularity fallback |
| `wiki_pageviews_90d_sum` | Search / Web | Wikimedia REST API | $[D - 90\text{d}, D]$ | Cumulative desktop+mobile views of Wikipedia movie article | Marked missing if page doesn't exist |
| `wiki_pageviews_growth` | Search / Web | Wikimedia REST API | Last 30d vs Prior 60d | Velocity ratio of Wikipedia reading traffic | 0.0 if missing |

---

### 9. Web Buzz & News Media (Group B - Back-fillable)

| Feature Name | Signal Family | Source | Time Window | Definition / Formula | Missing Value Protocol |
|---|---|---|---|---|---|
| `news_article_count_90d` | News Buzz | GDELT Project / NewsAPI | $[D - 90\text{d}, D]$ | Verified news articles citing movie title & key talent | 0 if none found |
| `news_mention_growth` | News Buzz | GDELT / NewsAPI | Last 14d vs Prior 45d | Velocity of press coverage ramp-up | 0.0 if missing |
| `news_sentiment_score` | News Buzz | GDELT / NewsAPI | $[D - 90\text{d}, D]$ | Average tone / sentiment score across news coverage | 0.0 (neutral) |
| `reddit_discussion_volume`| Community | Reddit Official API | $[D - 60\text{d}, D]$ | Combined comment & post count across r/movies, r/boxoffice | 0 if none |
| `community_buzz_momentum`| Community | Reddit Official API | Last 14d vs Prior 30d | Discussion acceleration in the home stretch | 0.0 if missing |

---

### 10. Social Media & Trailer Intelligence (Group C - Snapshot-Only Live)

| Feature Name | Signal Family | Source | Time Window | Definition / Formula | Missing Value Protocol |
|---|---|---|---|---|---|
| `trailer_views` | Trailer | YouTube Data API v3 | Live Snapshot | Cumulative view count on official trailer release | Marked `trailer_data_missing=1` |
| `trailer_likes` | Trailer | YouTube Data API v3 | Live Snapshot | Total like count on official trailer video | 0 if missing |
| `trailer_comments` | Trailer | YouTube Data API v3 | Live Snapshot | Total comment count on trailer | 0 if missing |
| `trailer_engagement_rate`| Trailer | Derived | Live Snapshot | $(\text{likes} + \text{comments}) / \max(\text{views}, 100)$ | 0.0 if missing |
| `trailer_views_per_day` | Trailer | Derived | Live Snapshot | $\text{views} / \max(\text{days\_since\_upload}, 1)$ | 0.0 if missing |
| `trailer_snapshot_growth`| Trailer | Snapshot History | Inter-snapshot | $\frac{\text{views}_{t} - \text{views}_{t-1}}{\text{views}_{t-1}}$ | 0.0 if first snapshot |
| `actor_social_followers_log`| Social | Official APIs / Verified Input | Live Snapshot | $\log_{10}(1 + \text{total verified followers across IG, X, TikTok})$ | User-provided flag if manual |
| `director_social_followers_log`| Social | Official APIs / Verified Input | Live Snapshot | $\log_{10}(1 + \text{director verified followers})$ | 0 if none |
| `social_data_status` | Quality | Audit System | Live Snapshot | Categorical: 'VERIFIED_API', 'USER_PROVIDED', 'MISSING' | Required metadata |

---

### 11. Marketing & Campaign Intelligence (Group A/C)

| Feature Name | Signal Family | Source | Time Window | Definition / Formula | Missing Value Protocol |
|---|---|---|---|---|---|
| `marketing_budget` | Marketing | Studio Disclosure / User Input | Pre-release | Estimated print & advertising (P&A) budget in USD | Marked `marketing_budget_missing=1` |
| `marketing_ratio` | Marketing | Derived | Pre-release | $\text{marketing\_budget} / \max(\text{production\_budget}, 1)$ | NaN/imputed with cohort median |
| `trailer_launch_days_before`| Marketing | YouTube Upload Date | Launch to $D$ | Days between first trailer launch and theatrical release date | 90 days default |
| `marketing_score` | Marketing | Composite Formula | Pre-release | $\min(100, 20 \cdot \log_{10}(1 + \frac{\text{marketing\_budget}}{\text{budget}}) + 15 \cdot \text{trailer\_views\_per\_day\_pctile})$ | Explicitly documented heuristic |
