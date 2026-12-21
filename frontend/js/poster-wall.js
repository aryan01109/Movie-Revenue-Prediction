/**
 * ==========================================================================
 * MOVIE REVENUE INTELLIGENCE AI (MRIA)
 * poster-wall.js — Live Tilted 3D Movie Poster Wall Engine
 * ==========================================================================
 * - Builds a dense, overlapping collage of famous movie posters arranged in a
 *   tilted grid rotated -10deg with posters in different sizes.
 * - Famous posters included: The Godfather, Avengers: Infinity War, Forrest Gump,
 *   The Matrix, Alien: Romulus, Barbie, Top Gun: Maverick, The Green Mile, etc.
 * - Supports slow-drifting parallax animation and 1-second cross-fade swaps.
 * - Handles the "Pause Animations" pill button at the bottom-left.
 */

import { posterUrl } from './api.js';
import { get, set } from './store.js';

// Verified TMDB CDN poster images for famous cinematic blockbusters and classics
const FAMOUS_POSTERS = [
  // User explicitly highlighted movies:
  'https://image.tmdb.org/t/p/w342/3bhkrj58Vtu7enYsRolD1fZdja1.jpg', // The Godfather
  'https://image.tmdb.org/t/p/w342/7WsyChQLEftFiDOVTGkv3hFpyyt.jpg', // Avengers: Infinity War
  'https://image.tmdb.org/t/p/w342/arw2vcBveWOVZr6pxd9XTd1TdQa.jpg', // Forrest Gump
  'https://image.tmdb.org/t/p/w342/f89U3ADr1oiB1s9GkdPOEpXUk5H.jpg', // The Matrix
  'https://image.tmdb.org/t/p/w342/2uSWRTtCG336nuBiG8jOTEUKSy8.jpg', // Alien: Romulus
  'https://image.tmdb.org/t/p/w342/iuFNMS8U5cb6xfzi51Dbkovj7vM.jpg', // Barbie
  'https://image.tmdb.org/t/p/w342/62HCnUTziyWcpDaBO2i1DX17ljH.jpg', // Top Gun: Maverick
  'https://image.tmdb.org/t/p/w342/8VG8fDNiy50H4FedGwdSVUPoaJe.jpg', // The Green Mile

  // Iconic box office champions & critical masterpieces:
  'https://image.tmdb.org/t/p/w342/8Gxv8gSFCU0XGDykEGv7zR1n2ua.jpg', // Oppenheimer
  'https://image.tmdb.org/t/p/w342/gEU2QniE6E77NI6lCU6MxlNBvIx.jpg', // Interstellar
  'https://image.tmdb.org/t/p/w342/qJ2tW6WMUDux911r6m7haRef0WH.jpg', // The Dark Knight
  'https://image.tmdb.org/t/p/w342/edv5CZvWj09upOsy2Y6IwDhK8bt.jpg', // Inception
  'https://image.tmdb.org/t/p/w342/d5iIlFn5s0ImszYzBPb8JPIfbXD.jpg', // Pulp Fiction
  'https://image.tmdb.org/t/p/w342/pB8BM7pdSp6B6Ih7QZ4DrQ3PmJK.jpg', // Fight Club
  'https://image.tmdb.org/t/p/w342/ty8TGRuvJLPUmAR1H1nRIsgwvim.jpg', // Gladiator
  'https://image.tmdb.org/t/p/w342/1pdfLvkbY9ohJlCjQH2CZjjYVvJ.jpg', // Dune: Part Two
  'https://image.tmdb.org/t/p/w342/8Vt6mWEReuy4Of61Lnj5Xj704m8.jpg', // Spider-Man: Across the Spider-Verse
  'https://image.tmdb.org/t/p/w342/9xjZS2rlVxm8SFx8kPC3aIGCOYQ.jpg', // Titanic
  'https://image.tmdb.org/t/p/w342/t6HIqrRAclMCA60NsSmeqe9RmNV.jpg', // Avatar: The Way of Water
  'https://image.tmdb.org/t/p/w342/gajva2L0rPYkEWjzgFlBXCAVBE5.jpg', // Blade Runner 2049
  'https://image.tmdb.org/t/p/w342/6oom5QYQ2yQTMJIbnvbkBL9cDK6.jpg', // LOTR: Fellowship of the Ring
  'https://image.tmdb.org/t/p/w342/6FfCtAuVAW8XJjZ7eWeLibRLWTw.jpg', // Star Wars: A New Hope
  'https://image.tmdb.org/t/p/w342/oU7Oq2kFAAlGqbU4VoAE36g4hoI.jpg', // Jurassic Park
  'https://image.tmdb.org/t/p/w342/or06FN3Dka5tukK1e9sl16pB3iy.jpg', // Avengers: Endgame
  'https://image.tmdb.org/t/p/w342/saHP97rTPS5eLmrLQEcANmKrsFl.jpg', // Parasite
  'https://image.tmdb.org/t/p/w342/sF1U4EUQS8YHUYjNl3pMGNIQyr0.jpg', // Schindler's List
  'https://image.tmdb.org/t/p/w342/lyQVsEpRaKnRI005a7eTdufsmzG.jpg', // Whiplash
  'https://image.tmdb.org/t/p/w342/velWPhVMQeQKcxggNEU8YmIo52R.jpg', // The Prestige
  'https://image.tmdb.org/t/p/w342/9cqNxx0GxF0bflZmeSMuL5tnGzr.jpg', // The Shawshank Redemption
  'https://image.tmdb.org/t/p/w342/hek3koDUyRQk7FIhPXsa6mT2Zc3.jpg', // The Godfather Part II
  'https://image.tmdb.org/t/p/w342/ow3wq89wM8qd5X7hWKxiRfsFf9C.jpg', // 12 Angry Men
  'https://image.tmdb.org/t/p/w342/39wmItIWsg5sZMyRUHLkWBcuVCM.jpg', // Spirited Away
  'https://image.tmdb.org/t/p/w342/sKCr78MXSLixwmZ8DyJLrpMsd15.jpg', // The Lion King
  'https://image.tmdb.org/t/p/w342/fNOH9f1aA7XRTzl1sAOx9iF553Q.jpg', // Back to the Future
  'https://image.tmdb.org/t/p/w342/vfrQk5IPloGg1v9Rzbh2Eg3VGyM.jpg', // Alien
  'https://image.tmdb.org/t/p/w342/hbhFnRzzg6ZDmm8YAmxBnQpQIPh.jpg', // WALL-E
  'https://image.tmdb.org/t/p/w342/xazWoLealQwEgqZ89MLZklLZD3k.jpg', // The Shining
  'https://image.tmdb.org/t/p/w342/aKuFiU82s5ISJpGZp7YkIr3kCUd.jpg', // Goodfellas
  'https://image.tmdb.org/t/p/w342/2l05cFWJacyIsTpsqSgH0wQXe4V.jpg', // Star Wars: The Empire Strikes Back
  'https://image.tmdb.org/t/p/w342/8tZYtuWezp8JbcsvHYO0O46tFbo.jpg', // Mad Max: Fury Road
  'https://image.tmdb.org/t/p/w342/uS9m8OBk1A8eM9I042bx8XXpqAq.jpg', // The Silence of the Lambs
  'https://image.tmdb.org/t/p/w342/gGEsBPAijhVUFoiNpgZXqRVWJt2.jpg', // Coco
  'https://image.tmdb.org/t/p/w342/uqx37cS8cpHg8U35f9U5IBlrCV3.jpg', // Saving Private Ryan
];

let _container = null;
let _grid = null;
let _tiles = [];
let _posterUrls = [...FAMOUS_POSTERS];
let _swapTimer = null;
let _isPaused = false;
let _swapInterval = 2000;

/**
 * Fisher-Yates array shuffle helper
 */
function shuffle(array) {
  const arr = [...array];
  for (let i = arr.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [arr[i], arr[j]] = [arr[j], arr[i]];
  }
  return arr;
}

/**
 * Initialize the dense tilted movie poster collage
 */
export async function initPosterWall() {
  _container = document.getElementById('bg-poster-wall');
  if (!_container) {
    createWallDOM();
  } else {
    _grid = _container.querySelector('.bg-wall-grid');
  }

  // Restore saved pause preference
  const savedPaused = localStorage.getItem('mria_animations_paused');
  if (savedPaused === 'true') {
    _isPaused = true;
    document.body.classList.add('animations-paused');
  }

  // Try fetching extra trending posters from backend API
  await loadAdditionalPosters();

  // Build grid and populate
  buildCollageGrid();
  populateInitialTiles();

  // Start rotation timer if not paused
  if (!_isPaused) {
    startTimer();
  }

  // Wire up the Pause Animations pill button
  setupPauseButton();

  // Pause on background tab to save GPU/CPU cycles
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
      stopTimer();
    } else if (!_isPaused) {
      startTimer();
    }
  });
}

function createWallDOM() {
  _container = document.createElement('div');
  _container.id = 'bg-poster-wall';
  _container.setAttribute('aria-hidden', 'true');

  _container.innerHTML = `
    <div class="bg-wall-viewport">
      <div class="bg-wall-grid"></div>
    </div>
    <div class="bg-wall-overlay">
      <div class="bg-overlay-dark"></div>
      <div class="bg-overlay-vignette"></div>
      <div class="bg-overlay-bottom"></div>
    </div>
    <div class="bg-wall-grain"></div>
  `;

  document.body.prepend(_container);
  _grid = _container.querySelector('.bg-wall-grid');
}

async function loadAdditionalPosters() {
  try {
    const res = await fetch('/api/backgrounds', { signal: AbortSignal.timeout(4000) });
    if (res.ok) {
      const data = await res.json();
      if (Array.isArray(data.posters) && data.posters.length > 0) {
        const setUrls = new Set(_posterUrls);
        data.posters.forEach(p => {
          if (p && !setUrls.has(p)) {
            setUrls.add(p);
            _posterUrls.push(p);
          }
        });
      }
    }
  } catch (_) {
    // Graceful fallback to verified FAMOUS_POSTERS
  }
}

/**
 * Builds a dense grid of tiles with size variations (large, tall, wide, overlapping)
 */
function buildCollageGrid() {
  if (!_grid) return;
  _grid.innerHTML = '';
  _tiles = [];

  const totalTiles = 44;
  const frag = document.createDocumentFragment();

  // Pre-determined size distribution patterns for organic collage feel
  const sizeClasses = [
    '', '', 'size-lg', '', 'size-tall', '', '', 'size-wide',
    '', 'size-overlap', '', '', 'size-lg', '', '', 'size-tall',
    'size-wide', '', '', 'size-overlap', '', 'size-lg', '', '',
    '', 'size-tall', '', 'size-wide', '', '', 'size-overlap', '',
    'size-lg', '', '', 'size-tall', '', 'size-wide', '', '',
    'size-overlap', '', '', ''
  ];

  for (let i = 0; i < totalTiles; i++) {
    const tile = document.createElement('div');
    tile.className = 'bg-tile';
    
    // Add varying size classes for dense collage effect
    const size = sizeClasses[i % sizeClasses.length];
    if (size) tile.classList.add(size);
    tile.dataset.tileIndex = i;

    const imgCurrent = document.createElement('img');
    imgCurrent.className = 'bg-tile-img current';
    imgCurrent.alt = '';
    imgCurrent.loading = 'eager';
    imgCurrent.decoding = 'async';

    const imgNext = document.createElement('img');
    imgNext.className = 'bg-tile-img next';
    imgNext.alt = '';
    imgNext.loading = 'eager';
    imgNext.decoding = 'async';

    tile.appendChild(imgCurrent);
    tile.appendChild(imgNext);
    frag.appendChild(tile);

    _tiles.push({
      el: tile,
      imgCurrent,
      imgNext,
      currentUrl: '',
      isSwapping: false,
    });
  }

  _grid.appendChild(frag);
}

function populateInitialTiles() {
  const shuffled = shuffle(_posterUrls);
  let idx = 0;

  _tiles.forEach((t) => {
    const url = shuffled[idx % shuffled.length];
    idx++;
    t.currentUrl = url;
    t.imgCurrent.src = url;
  });
}

function startTimer() {
  stopTimer();
  _swapTimer = setInterval(swapRandomTile, _swapInterval);
}

function stopTimer() {
  if (_swapTimer) {
    clearInterval(_swapTimer);
    _swapTimer = null;
  }
}

/**
 * Preloads image before swapping so cross-fade is 100% glitch-free
 */
async function swapRandomTile() {
  if (_tiles.length === 0 || _isPaused) return;

  const idleTiles = _tiles.filter(t => !t.isSwapping);
  if (idleTiles.length === 0) return;

  const tileObj = idleTiles[Math.floor(Math.random() * idleTiles.length)];
  const currentSet = new Set(_tiles.map(t => t.currentUrl));
  const available = _posterUrls.filter(u => !currentSet.has(u));
  const newUrl = available.length > 0
    ? available[Math.floor(Math.random() * available.length)]
    : _posterUrls[Math.floor(Math.random() * _posterUrls.length)];

  if (newUrl === tileObj.currentUrl) return;

  tileObj.isSwapping = true;
  tileObj.imgNext.src = newUrl;

  try {
    if (tileObj.imgNext.decode) {
      await tileObj.imgNext.decode();
    }
  } catch (_) {
    // fallback if decode not supported
  }

  tileObj.el.classList.add('swapping');

  setTimeout(() => {
    tileObj.imgCurrent.src = newUrl;
    tileObj.currentUrl = newUrl;
    tileObj.el.classList.remove('swapping');
    tileObj.imgNext.src = '';
    tileObj.isSwapping = false;
  }, 750);
}

/**
 * Wire the "Pause Animations" pill button at the bottom-left
 */
function setupPauseButton() {
  let pauseBtn = document.getElementById('pause-animations-btn');
  if (!pauseBtn) {
    pauseBtn = document.createElement('button');
    pauseBtn.id = 'pause-animations-btn';
    pauseBtn.className = 'pause-animations-pill';
    pauseBtn.setAttribute('aria-label', 'Pause Animations');
    pauseBtn.innerHTML = `
      <span class="pill-dot"></span>
      <span class="pill-text">Pause Animations</span>
    `;
    document.body.appendChild(pauseBtn);
  }

  function updateButtonState() {
    const textEl = pauseBtn.querySelector('.pill-text');
    if (_isPaused) {
      pauseBtn.classList.add('is-paused');
      if (textEl) textEl.textContent = 'Resume Animations';
      document.body.classList.add('animations-paused');
    } else {
      pauseBtn.classList.remove('is-paused');
      if (textEl) textEl.textContent = 'Pause Animations';
      document.body.classList.remove('animations-paused');
    }
  }

  updateButtonState();

  pauseBtn.addEventListener('click', () => {
    _isPaused = !_isPaused;
    localStorage.setItem('mria_animations_paused', String(_isPaused));
    updateButtonState();

    if (_isPaused) {
      stopTimer();
    } else {
      startTimer();
    }
  });
}
