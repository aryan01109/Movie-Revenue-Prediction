/**
 * api.js — Backend bridge + TMDB image helpers
 *
 * All network calls route through the FastAPI server defined in api_server.py.
 * Images always come from TMDB CDN (poster_path / backdrop_path).
 * An in-memory cache prevents duplicate requests; stale entries expire after
 * CACHE_TTL ms.  Every fetch has a REQUEST_TIMEOUT.
 */

// ─── Config ──────────────────────────────────────────────────────────────────

const BASE_URL = (
  window.location.hostname === 'localhost' ||
  window.location.hostname === '127.0.0.1'
)
  ? (window.location.port === '8000' ? '' : 'http://localhost:8000')   // FastAPI server
  : '';

const TMDB_IMG  = 'https://image.tmdb.org/t/p';
const CACHE_TTL = 5 * 60 * 1000;     // 5 minutes client-side
const TIMEOUT   = 25_000;            // 25 seconds per request (pipeline can be slow)

// ─── In-memory cache ─────────────────────────────────────────────────────────
const _cache = new Map(); // url → { data, ts }

function _fromCache(url) {
  const entry = _cache.get(url);
  if (!entry) return null;
  if (Date.now() - entry.ts > CACHE_TTL) { _cache.delete(url); return null; }
  return entry.data;
}

function _toCache(url, data) {
  _cache.set(url, { data, ts: Date.now() });
}

// ─── Core fetch wrapper ───────────────────────────────────────────────────────
async function apiFetch(path, options = {}) {
  const url = `${BASE_URL}${path}`;

  // Return cached result
  if (!options.method || options.method === 'GET') {
    const cached = _fromCache(url);
    if (cached) return cached;
  }

  const controller = new AbortController();
  const tid = setTimeout(() => controller.abort(), TIMEOUT);

  try {
    const res = await fetch(url, {
      ...options,
      signal: controller.signal,
      headers: {
        'Content-Type': 'application/json',
        ...(options.headers || {}),
      },
    });
    clearTimeout(tid);

    if (!res.ok) {
      throw new Error(`HTTP ${res.status} — ${res.statusText}`);
    }

    const data = await res.json();
    if (!options.method || options.method === 'GET') {
      _toCache(url, data);
    }
    return data;
  } catch (err) {
    clearTimeout(tid);
    if (err.name === 'AbortError') {
      throw new Error('Request timed out');
    }
    throw err;
  }
}

// ─── TMDB image URL helpers ───────────────────────────────────────────────────

/** Poster image URL (default w342) */
export function posterUrl(path, size = 'w342') {
  if (!path) return null;
  return `${TMDB_IMG}/${size}${path}`;
}

/** Backdrop image URL (default w1280) */
export function backdropUrl(path, size = 'w1280') {
  if (!path) return null;
  return `${TMDB_IMG}/${size}${path}`;
}

/** Profile photo URL */
export function profileUrl(path, size = 'w185') {
  if (!path) return null;
  return `${TMDB_IMG}/${size}${path}`;
}

// ─── Movie Endpoints ──────────────────────────────────────────────────────────

export const api = {

  /** GET /backgrounds (returns 40-60 posters) */
  posters: (size = 'w342') => apiFetch(`/backgrounds?size=${size}`),

  /** GET /health */
  health: () => apiFetch('/health'),

  /** GET /movies/trending */
  trending: () => apiFetch('/movies/trending'),

  /** GET /movies/popular */
  popular: () => apiFetch('/movies/popular'),

  /** GET /movies/top-rated */
  topRated: () => apiFetch('/movies/top-rated'),

  /** GET /movies/upcoming */
  upcoming: () => apiFetch('/movies/upcoming'),

  /** GET /movies/genre/{id} */
  byGenre: (id) => apiFetch(`/movies/genre/${id}`),

  /** GET /movies/search?q=<query> */
  search: (q) => apiFetch(`/movies/search?q=${encodeURIComponent(q)}`),

  /** GET /movies/{id} — full details with cast, crew, trailer key */
  movieDetail: (id) => apiFetch(`/movies/${id}`),

  /** POST /predict — { movie_id, budget, release_date, … } */
  predict: (payload) => apiFetch('/predict', {
    method: 'POST',
    body: JSON.stringify(payload),
  }),

  /** GET /actor/{id} */
  actor: (id) => apiFetch(`/actor/${id}`),

  /** GET /director/{id} */
  director: (id) => apiFetch(`/director/${id}`),

  /** GET /search-interest?movie_id=&movie_title= */
  searchInterest: (movieId, title) =>
    apiFetch(`/search-interest?movie_id=${movieId}&movie_title=${encodeURIComponent(title)}`),

  /** GET /social?movie_id= */
  social: (movieId, title) => apiFetch(`/social?movie_id=${movieId}&movie_title=${encodeURIComponent(title || '')}`),

  /** GET /trailer */
  trailer: (title) => apiFetch(`/trailer?title=${encodeURIComponent(title || '')}`),

  /** GET /marketing */
  marketing: (title) => apiFetch(`/marketing?title=${encodeURIComponent(title || '')}`),

  /** GET /forecast-history */
  forecastHistory: () => apiFetch('/forecast-history'),

  /** GET /explain?index=0 */
  explain: (index = 0) => apiFetch(`/explain/${index}`),

  /** Clear client-side cache */
  clearCache: () => _cache.clear(),
};

// ─── Image preloader ──────────────────────────────────────────────────────────

/**
 * Preload an image and resolve with the decoded HTMLImageElement.
 * Returns null on failure (never rejects).
 */
export async function preloadImage(url) {
  if (!url) return null;
  return new Promise((resolve) => {
    const img = new Image();
    img.onload  = () => resolve(img);
    img.onerror = () => resolve(null);
    img.src = url;
  });
}

/**
 * Preload multiple images in parallel (max concurrency = limit).
 */
export async function preloadImages(urls, limit = 4) {
  const results = [];
  for (let i = 0; i < urls.length; i += limit) {
    const batch = urls.slice(i, i + limit).map(url => preloadImage(url));
    results.push(...await Promise.all(batch));
  }
  return results;
}

// ─── TMDB genre map ───────────────────────────────────────────────────────────
export const GENRE_MAP = {
  28:    'Action',
  12:    'Adventure',
  16:    'Animation',
  35:    'Comedy',
  80:    'Crime',
  99:    'Documentary',
  18:    'Drama',
  10751: 'Family',
  14:    'Fantasy',
  36:    'History',
  27:    'Horror',
  10402: 'Music',
  9648:  'Mystery',
  10749: 'Romance',
  878:   'Sci-Fi',
  10770: 'TV Movie',
  53:    'Thriller',
  10752: 'War',
  37:    'Western',
};

export const GENRE_ROWS = [
  { id: 28,    label: 'Action 💥',    icon: '💥' },
  { id: 878,   label: 'Sci-Fi 🚀',   icon: '🚀' },
  { id: 18,    label: 'Drama 🎭',    icon: '🎭' },
  { id: 35,    label: 'Comedy 😂',   icon: '😂' },
  { id: 27,    label: 'Horror 👻',   icon: '👻' },
  { id: 10749, label: 'Romance 💕',  icon: '💕' },
];
