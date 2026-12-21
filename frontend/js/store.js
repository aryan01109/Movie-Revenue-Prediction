/**
 * store.js — Centralised reactive state store
 * All modules read/write here; listeners are notified on change.
 */

const _state = {
  // Settings
  rotationSpeed:   3000,   // ms between poster swaps; 0 = paused
  liveTilesEnabled: true,
  reducedMotion:   window.matchMedia('(prefers-reduced-motion: reduce)').matches,
  trailerAutoplay: true,
  gridDensity:     'normal',

  // Global pause (tab hidden | modal open | user pressed pause | reduced-motion)
  globalPaused:    false,
  modalOpen:       false,
  tabVisible:      !document.hidden,

  // Data cache
  movies:        {},        // id → movie object
  heroMovies:    [],        // currently showing in hero
  rows:          {},        // rowKey → [ movieId ]
  watchlist:     new Set(JSON.parse(localStorage.getItem('mria_watchlist') || '[]')),
  predictions:   JSON.parse(localStorage.getItem('mria_predictions') || '[]'),
  recentSearches: JSON.parse(localStorage.getItem('mria_recent_searches') || '[]'),

  // Router
  currentPage:   'home',

  // Image memory budget
  decodedImages: new Map(),  // url → HTMLImageElement
  maxImages:     60,

  // Compare mode
  compareList:   [],
};

const _listeners = {};

/** Read a state value */
export function get(key) {
  return _state[key];
}

/** Write a state value and notify listeners */
export function set(key, value) {
  const prev = _state[key];
  _state[key] = value;
  if (_listeners[key]) {
    _listeners[key].forEach(cb => cb(value, prev));
  }
}

/** Subscribe to state changes */
export function subscribe(key, callback) {
  if (!_listeners[key]) _listeners[key] = new Set();
  _listeners[key].add(callback);
  return () => _listeners[key].delete(callback); // unsubscribe function
}

/** Derived: is animation globally paused? */
export function isPaused() {
  const s = _state;
  return s.globalPaused || s.modalOpen || !s.tabVisible || s.reducedMotion;
}

/** Persist watchlist to localStorage */
export function saveWatchlist() {
  localStorage.setItem('mria_watchlist', JSON.stringify([..._state.watchlist]));
}

/** Toggle watchlist */
export function toggleWatchlist(movieId) {
  const wl = _state.watchlist;
  if (wl.has(movieId)) {
    wl.delete(movieId);
  } else {
    wl.add(movieId);
  }
  saveWatchlist();
  set('watchlist', wl);
}

/** Cache a decoded image (evicts oldest if over budget) */
export function cacheImage(url, img) {
  const cache = _state.decodedImages;
  if (!cache.has(url)) {
    if (cache.size >= _state.maxImages) {
      // Evict oldest entry
      const firstKey = cache.keys().next().value;
      cache.delete(firstKey);
    }
    cache.set(url, img);
  }
}

/** Get a cached image element or null */
export function getCachedImage(url) {
  return _state.decodedImages.get(url) || null;
}

/** Persist predictions */
export function savePredictions() {
  localStorage.setItem('mria_predictions', JSON.stringify(_state.predictions));
}

/** Add recent search term */
export function addRecentSearch(term) {
  const arr = _state.recentSearches.filter(s => s !== term);
  arr.unshift(term);
  const trimmed = arr.slice(0, 8);
  _state.recentSearches = trimmed;
  localStorage.setItem('mria_recent_searches', JSON.stringify(trimmed));
}
