/**
 * poster-rotator.js — Live poster rotation engine + Poster Wall mode
 *
 * Key design decisions:
 *  - Fisher-Yates shuffle queue per tile ensures no immediate repeats
 *  - Staggered timers: tiles in the same row never all change simultaneously
 *  - requestAnimationFrame-gated swap: only happens between frames
 *  - Pre-decodes the next image before it appears (zero blank frames)
 *  - Pauses automatically: tab hidden | modal open | user paused | reduced-motion
 *  - Memory budget: store.js cacheImage() enforces max 60 decoded images
 *  - Flip or cross-fade animation selectable via CSS classes
 *  - WCAG 2.2.2: never flashes > 3 times/second (min 333ms per swap)
 */

import { posterUrl, preloadImage } from './api.js';
import { get, set, subscribe, isPaused, cacheImage, getCachedImage } from './store.js';

// ─── Rotation Registry ────────────────────────────────────────────────────────
// Each entry: { card, movies, currentIdx, queue, timerId, nextImg }
const _tiles = new Map();   // card element → tile state

// Wall mode
let _wallActive   = false;
let _wallCells    = [];
let _wallMovies   = [];
let _wallTimers   = [];
const WALL_COLS   = 8;
const WALL_ROWS   = 5;

// ─── Register a live tile ─────────────────────────────────────────────────────
/**
 * @param {HTMLElement} card      — the .poster-card element
 * @param {Array}       moviePool — all movies in this row (for queue)
 * @param {number}      initIdx   — index of the currently displayed movie
 */
export function registerLiveTile(card, moviePool, initIdx) {
  if (!moviePool.length) return;

  const queue = buildQueue(moviePool, initIdx);
  const state = {
    card,
    movies:  moviePool,
    current: initIdx,
    queue,
    timerId: null,
    nextImg: null,
  };

  _tiles.set(card, state);
  scheduleNext(state);
}

/** Unregister (called when card leaves DOM) */
export function unregisterTile(card) {
  const state = _tiles.get(card);
  if (!state) return;
  clearTimeout(state.timerId);
  _tiles.delete(card);
}

// ─── Schedule Next Swap ───────────────────────────────────────────────────────
function scheduleNext(state) {
  if (!get('liveTilesEnabled')) return;

  const speed = get('rotationSpeed');
  if (!speed) return;  // 0 = off

  // Stagger: spread tiles across a ±50% window of the interval
  const jitter = (Math.random() - 0.5) * speed;
  const delay  = Math.max(333, speed + jitter);  // never < 333ms (WCAG)

  state.timerId = setTimeout(() => {
    requestAnimationFrame(() => performSwap(state));
  }, delay);
}

// ─── Perform Swap ─────────────────────────────────────────────────────────────
async function performSwap(state) {
  if (isPaused() || !get('liveTilesEnabled')) {
    // Reschedule when unpaused (handled by resume hook)
    return;
  }

  const { card, queue } = state;

  // Advance queue
  if (!queue.length) Object.assign(state, { queue: buildQueue(state.movies, state.current) });
  const nextIdx   = state.queue.shift();
  const nextMovie = state.movies[nextIdx];
  if (!nextMovie?.poster_path) { scheduleNext(state); return; }

  const nextUrl = posterUrl(nextMovie.poster_path, 'w342');
  const img     = card.querySelector('.poster-img');
  if (!img) return;

  // Pre-decode
  let decoded = getCachedImage(nextUrl);
  if (!decoded) {
    decoded = await preloadImage(nextUrl);
    if (decoded) cacheImage(nextUrl, decoded);
  }

  if (!decoded) { scheduleNext(state); return; }  // fallback: skip

  // Choose animation (flip or xfade)
  const useFlip = !get('reducedMotion') && Math.random() > 0.5;
  const outClass = useFlip ? 'flip-out' : 'xfade-out';
  const inClass  = useFlip ? 'flip-in'  : 'xfade-in';

  // Play out-animation
  img.classList.add(outClass);
  const dur = get('reducedMotion') ? 0 : 500;

  await delay(dur);

  // Swap source
  img.src = nextUrl;
  img.alt = `${nextMovie.title || nextMovie.name}`;
  img.classList.remove(outClass);
  img.classList.add(inClass);

  // Update card data
  card.dataset.movieId = nextMovie.id;
  card.setAttribute('aria-label', `${nextMovie.title || nextMovie.name}, Rating ${nextMovie.vote_average || 'N/A'}`);

  // Update preview panel title
  const previewTitle = card.querySelector('.preview-title');
  if (previewTitle) previewTitle.textContent = nextMovie.title || nextMovie.name;

  // Clean up
  await delay(dur);
  img.classList.remove(inClass);
  state.current = nextIdx;

  scheduleNext(state);
}

// ─── Resume all tiles after unpause ───────────────────────────────────────────
function resumeAllTiles() {
  _tiles.forEach(state => {
    clearTimeout(state.timerId);
    if (get('liveTilesEnabled') && !isPaused()) {
      scheduleNext(state);
    }
  });
}

// Subscribe to pause/resume
subscribe('globalPaused', v => { if (!v) resumeAllTiles(); });
subscribe('modalOpen',    v => { if (!v) resumeAllTiles(); });
subscribe('tabVisible',   v => { if (v) resumeAllTiles(); });
subscribe('liveTilesEnabled', v => { if (v) resumeAllTiles(); });
subscribe('rotationSpeed', () => resumeAllTiles());

// ─── Fisher-Yates Queue ───────────────────────────────────────────────────────
/**
 * Build a shuffled queue of indices, excluding the current one.
 * Refills automatically when exhausted.
 */
function buildQueue(movies, excludeIdx) {
  const indices = movies
    .map((_, i) => i)
    .filter(i => i !== excludeIdx);
  return fisherYates(indices);
}

function fisherYates(arr) {
  const a = [...arr];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

// ─── POSTER WALL MODE ─────────────────────────────────────────────────────────
export function initPosterWall() {
  const wallEl   = document.getElementById('poster-wall');
  const gridEl   = document.getElementById('wall-grid');
  const openBtn  = document.getElementById('wall-toggle-btn');
  const closeBtn = document.getElementById('wall-close-btn');
  const exitBtn  = document.getElementById('wall-exit-btn');

  openBtn?.addEventListener('click',  openWall);
  closeBtn?.addEventListener('click', closeWall);
  exitBtn?.addEventListener('click',  closeWall);

  // ESC closes wall
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && _wallActive) closeWall();
  });

  // Wall search
  const wallInput = document.getElementById('wall-search-input');
  wallInput?.addEventListener('keydown', e => {
    if (e.key === 'Enter') {
      const q = wallInput.value.trim();
      if (q) {
        closeWall();
        window.__mria_triggerSearch?.(q);
      }
    }
  });

  function openWall() {
    _wallActive = true;
    wallEl.classList.add('active');
    wallEl.setAttribute('aria-hidden', 'false');
    set('modalOpen', true);
    buildWallGrid(gridEl);

    // Focus wall search
    const input = document.getElementById('wall-search-input');
    setTimeout(() => input?.focus(), 150);
  }

  function closeWall() {
    _wallActive = false;
    wallEl.classList.remove('active');
    wallEl.setAttribute('aria-hidden', 'true');
    set('modalOpen', false);
    clearWallTimers();
    document.getElementById('wall-toggle-btn')?.focus();
  }
}

function buildWallGrid(gridEl) {
  const cols = Math.min(WALL_COLS, Math.floor(window.innerWidth / 120));
  const rows = Math.min(WALL_ROWS, Math.floor(window.innerHeight / 100));
  const total = cols * rows;

  gridEl.style.gridTemplateColumns = `repeat(${cols}, 1fr)`;
  gridEl.style.gridTemplateRows    = `repeat(${rows}, 1fr)`;

  // Gather all available movies from store
  const storeMovies = get('movies');
  _wallMovies = Object.values(storeMovies).filter(m => m.poster_path);

  if (!_wallMovies.length) {
    gridEl.innerHTML = '<div style="color:var(--clr-text-muted);padding:40px;text-align:center;">Load some movies first to see the wall.</div>';
    return;
  }

  // Shuffle movie pool
  const pool = fisherYates([..._wallMovies]);

  gridEl.innerHTML = '';
  _wallCells = [];

  for (let i = 0; i < total; i++) {
    const movie  = pool[i % pool.length];
    const cell   = document.createElement('div');
    cell.className = 'wall-cell';
    cell.setAttribute('aria-hidden', 'true');

    const img    = document.createElement('img');
    img.src      = posterUrl(movie.poster_path, 'w342') || '';
    img.alt      = '';
    img.loading  = 'lazy';
    img.decoding = 'async';

    cell.appendChild(img);
    gridEl.appendChild(cell);
    _wallCells.push({ cell, img, current: i % pool.length, pool });
  }

  // Start staggered wall rotation
  startWallRotation(pool);
}

function startWallRotation(pool) {
  clearWallTimers();

  _wallCells.forEach((cellState, i) => {
    const queue = fisherYates(pool.map((_, idx) => idx).filter(j => j !== cellState.current));
    cellState.queue = queue;

    // Stagger start so all cells don't swap at once
    const initialDelay = (i / _wallCells.length) * 3000 + Math.random() * 500;

    const timer = setTimeout(() => rotateWallCell(cellState, pool), initialDelay);
    _wallTimers.push(timer);
  });
}

async function rotateWallCell(cellState, pool) {
  if (!_wallActive || isPaused()) return;

  const { cell, img } = cellState;
  if (!cellState.queue?.length) {
    cellState.queue = fisherYates(pool.map((_, idx) => idx).filter(j => j !== cellState.current));
  }

  const nextIdx   = cellState.queue.shift();
  const nextMovie = pool[nextIdx];
  const nextUrl   = posterUrl(nextMovie?.poster_path, 'w342');
  if (!nextUrl) { scheduleWallCell(cellState, pool); return; }

  // Preload
  let decoded = getCachedImage(nextUrl) || await preloadImage(nextUrl);
  if (decoded) cacheImage(nextUrl, decoded);

  // Animate
  cell.classList.add('updating');
  img.style.opacity = '0';

  await delay(get('reducedMotion') ? 0 : 300);

  img.src = nextUrl;
  img.style.opacity = '1';
  cell.classList.remove('updating');
  cellState.current = nextIdx;

  scheduleWallCell(cellState, pool);
}

function scheduleWallCell(cellState, pool) {
  if (!_wallActive) return;
  const speed = get('rotationSpeed') || 2000;
  const jitter = (Math.random() - 0.5) * 500;
  const timer  = setTimeout(() => {
    requestAnimationFrame(() => rotateWallCell(cellState, pool));
  }, Math.max(333, speed + jitter));
  _wallTimers.push(timer);
}

function clearWallTimers() {
  _wallTimers.forEach(t => clearTimeout(t));
  _wallTimers = [];
}

// ─── Page Visibility API ──────────────────────────────────────────────────────
document.addEventListener('visibilitychange', () => {
  const visible = !document.hidden;
  set('tabVisible', visible);
});

// ─── Settings integration ─────────────────────────────────────────────────────
export function applyRotationSettings({ speed, enabled }) {
  if (speed !== undefined) set('rotationSpeed', Number(speed));
  if (enabled !== undefined) set('liveTilesEnabled', enabled);
}

// ─── Utility ──────────────────────────────────────────────────────────────────
function delay(ms) {
  return new Promise(resolve => setTimeout(resolve, ms || 0));
}
