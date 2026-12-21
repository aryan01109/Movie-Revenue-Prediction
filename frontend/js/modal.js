/**
 * modal.js — Movie detail modal with trailer player and AI forecast panel
 */

import { api, backdropUrl, posterUrl, profileUrl, GENRE_MAP } from './api.js';
import { get, set, toggleWatchlist } from './store.js';
import { showToast, updateWatchlistButtons } from './ui.js';

const overlay = document.getElementById('modal-overlay');
const box     = document.getElementById('modal-box');
const closeBtn= document.getElementById('modal-close');

// ─── Init ─────────────────────────────────────────────────────────────────────
export function initModal() {
  closeBtn?.addEventListener('click', closeModal);

  overlay?.addEventListener('click', e => {
    if (e.target === overlay) closeModal();
  });

  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && overlay?.classList.contains('open')) closeModal();
  });

  // Global hooks
  window.__mria_openModal  = openModal;
  window.__mria_openTrailer = openTrailer;
  window.__mria_toggleWatchlist = (id) => {
    toggleWatchlist(id);
    const inList = get('watchlist').has(id);
    updateWatchlistButtons(id, inList);
    showToast(inList ? 'Added to watchlist' : 'Removed from watchlist', 'success');
  };
}

// ─── Open Modal ───────────────────────────────────────────────────────────────
export async function openModal(movieId) {
  if (!overlay || !box) return;

  // Show loading state
  set('modalOpen', true);
  overlay.classList.add('open');
  overlay.setAttribute('aria-hidden', 'false');

  box.innerHTML = `
    <button class="modal-close" id="modal-close" aria-label="Close movie details">✕</button>
    <div style="height:300px;background:var(--clr-surface);display:flex;
                align-items:center;justify-content:center;flex-direction:column;gap:12px;">
      <div class="skeleton" style="width:60px;height:60px;border-radius:50%"></div>
      <div style="color:var(--clr-text-muted);font-size:13px;">Loading movie details…</div>
    </div>
  `;
  box.querySelector('#modal-close')?.addEventListener('click', closeModal);

  // Trap focus
  overlay.focus();

  try {
    const movie = await api.movieDetail(movieId);

    box.innerHTML = buildModalHTML(movie);
    box.querySelector('#modal-close')?.addEventListener('click', closeModal);

    // Wire buttons
    wireModalButtons(box, movie);

    // Load forecast panel asynchronously
    loadForecastPanel(box, movie);

  } catch (err) {
    console.error('[Modal] Failed:', err);
    box.innerHTML = `
      <button class="modal-close" aria-label="Close">✕</button>
      <div style="padding:40px;text-align:center;color:var(--clr-text-muted);">
        <div style="font-size:48px;margin-bottom:16px;">⚠</div>
        <div>Could not load movie details.</div>
        <button class="btn btn-primary" style="margin-top:16px"
                onclick="window.__mria_openModal(${movieId})">Retry</button>
      </div>`;
    box.querySelector('.modal-close')?.addEventListener('click', closeModal);
    showToast('Could not load movie details', 'error');
  }
}

// ─── Close Modal ──────────────────────────────────────────────────────────────
export function closeModal() {
  overlay?.classList.remove('open');
  overlay?.setAttribute('aria-hidden', 'true');
  set('modalOpen', false);

  // Stop any playing YouTube iframe
  const iframe = box?.querySelector('iframe');
  if (iframe) iframe.src = iframe.src;  // reload stops playback
}

// ─── Open Trailer (shortcut) ──────────────────────────────────────────────────
export async function openTrailer(movieId) {
  try {
    const movie = await api.movieDetail(movieId);
    const key   = movie.trailer_key ||
      movie.videos?.results?.find(v => v.site === 'YouTube' && v.type === 'Trailer')?.key;

    if (!key) { showToast('Trailer not available', 'warn'); return; }

    set('modalOpen', true);
    overlay?.classList.add('open');
    overlay?.setAttribute('aria-hidden', 'false');

    box.innerHTML = `
      <button class="modal-close" id="modal-close" aria-label="Close trailer">✕</button>
      <div style="position:relative;width:100%;aspect-ratio:16/9;background:#000;">
        <iframe
          src="https://www.youtube-nocookie.com/embed/${key}?autoplay=1&modestbranding=1"
          allow="autoplay; fullscreen; encrypted-media"
          allowfullscreen
          title="${escHtml(movie.title || movie.name)} — Official Trailer"
          style="position:absolute;inset:0;width:100%;height:100%;border:none;">
        </iframe>
      </div>
      <div style="padding:16px 24px;font-family:var(--font-display);font-size:1.4rem;color:var(--clr-text);">
        ${escHtml(movie.title || movie.name)} — Official Trailer
      </div>
    `;
    box.querySelector('#modal-close')?.addEventListener('click', closeModal);

  } catch (err) {
    showToast('Could not load trailer', 'error');
  }
}

// ─── Build Modal HTML ─────────────────────────────────────────────────────────
function buildModalHTML(movie) {
  const title    = movie.title || movie.name || '';
  const year     = (movie.release_date || '').slice(0, 4);
  const rating   = movie.vote_average ? Number(movie.vote_average).toFixed(1) : 'N/A';
  const runtime  = movie.runtime ? `${movie.runtime} min` : '';
  const overview = movie.overview || '';
  const genres   = (movie.genres || []).map(g => `<span class="genre-tag">${escHtml(g.name)}</span>`).join('');
  const inList   = get('watchlist').has(movie.id);

  // Cast (top 8)
  const cast = (movie.credits?.cast || []).slice(0, 8);
  const castHTML = cast.map(a => `
    <div style="text-align:center;flex-shrink:0;width:80px;cursor:pointer"
         onclick="window.__mria_navigate('actors');window.__mria_loadActor?.(${a.id})">
      <img src="${profileUrl(a.profile_path, 'w185') || ''}"
           alt="${escAttr(a.name)}"
           loading="lazy"
           onerror="this.src=''"
           style="width:60px;height:60px;border-radius:50%;object-fit:cover;
                  background:var(--clr-surface-2);margin:0 auto;" />
      <div style="font-size:11px;color:var(--clr-text);margin-top:4px;white-space:nowrap;
                  overflow:hidden;text-overflow:ellipsis;">${escHtml(a.name)}</div>
      <div style="font-size:10px;color:var(--clr-text-muted);white-space:nowrap;
                  overflow:hidden;text-overflow:ellipsis;">${escHtml(a.character || '')}</div>
    </div>
  `).join('');

  // Director
  const director = movie.credits?.crew?.find(c => c.job === 'Director');
  const dirHTML  = director ? `
    <div style="display:flex;align-items:center;gap:10px;
                cursor:pointer;padding:8px 0;border-top:1px solid var(--clr-border);"
         onclick="window.__mria_navigate('directors')">
      <img src="${profileUrl(director.profile_path, 'w185') || ''}"
           alt="${escAttr(director.name)}"
           onerror="this.src=''"
           style="width:40px;height:40px;border-radius:50%;object-fit:cover;background:var(--clr-surface-2);" />
      <div>
        <div style="font-size:13px;font-weight:600;color:var(--clr-text);">${escHtml(director.name)}</div>
        <div style="font-size:11px;color:var(--clr-text-muted);">Director</div>
      </div>
    </div>
  ` : '';

  const trailerKey = movie.trailer_key ||
    movie.videos?.results?.find(v => v.site === 'YouTube' && v.type === 'Trailer')?.key;

  return `
    <button class="modal-close" id="modal-close" aria-label="Close movie details">✕</button>

    <!-- Backdrop -->
    <div style="position:relative;width:100%;aspect-ratio:16/9;overflow:hidden;">
      ${trailerKey ? `
        <button id="modal-play-trailer"
                style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center;
                       background:rgba(0,0,0,0.4);z-index:1;border:none;cursor:pointer;font-size:64px;
                       color:#fff;text-shadow:0 2px 12px rgba(0,0,0,0.8);transition:background 0.2s"
                aria-label="Play trailer"
                onmouseover="this.style.background='rgba(0,0,0,0.2)'"
                onmouseout="this.style.background='rgba(0,0,0,0.4)'">
          ▶
        </button>
      ` : ''}
      <img
        src="${backdropUrl(movie.backdrop_path, 'w1280') || ''}"
        alt="${escAttr(title)} backdrop"
        style="width:100%;height:100%;object-fit:cover;"
        loading="lazy"
        onerror="this.style.display='none'"
      />
      <div style="position:absolute;inset:0;background:linear-gradient(to top,var(--clr-surface),transparent 60%)"></div>
    </div>

    <!-- Body -->
    <div class="modal-body">
      <div style="display:flex;gap:20px;align-items:flex-start;flex-wrap:wrap;">

        <!-- Poster -->
        <img src="${posterUrl(movie.poster_path, 'w342') || ''}"
             alt="${escAttr(title)} poster"
             loading="lazy"
             onerror="this.style.display='none'"
             style="width:120px;flex-shrink:0;border-radius:var(--radius-md);
                    box-shadow:var(--shadow-card);margin-top:-60px;position:relative;z-index:1;" />

        <!-- Info -->
        <div style="flex:1;min-width:200px;">
          <h2 style="font-family:var(--font-display);font-size:2rem;letter-spacing:0.03em;
                     color:var(--clr-text);margin-bottom:8px;">${escHtml(title)}</h2>
          <div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap;
                      font-size:13px;color:var(--clr-text-muted);margin-bottom:12px;">
            ${year ? `<span>${year}</span>` : ''}
            ${runtime ? `<span>${runtime}</span>` : ''}
            <span style="color:var(--clr-gold);">★ ${rating}</span>
            ${movie.vote_count ? `<span>${Number(movie.vote_count).toLocaleString()} votes</span>` : ''}
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px;">${genres}</div>
        </div>

        <!-- Action buttons -->
        <div style="display:flex;flex-direction:column;gap:8px;flex-shrink:0;">
          <button class="btn btn-primary" id="modal-predict-btn"
                  aria-label="Predict revenue for ${escAttr(title)}">
            🎯 Predict Revenue
          </button>
          <button class="btn btn-${inList ? 'primary' : 'secondary'}" id="modal-watchlist-btn"
                  aria-label="${inList ? 'Remove from' : 'Add to'} watchlist"
                  aria-pressed="${inList}">
            ${inList ? '✓ In Watchlist' : '+ Watchlist'}
          </button>
          ${trailerKey ? `
            <button class="btn btn-ghost" id="modal-trailer-btn"
                    aria-label="Watch trailer for ${escAttr(title)}">
              ▶ Watch Trailer
            </button>
          ` : ''}
        </div>
      </div>

      <!-- Synopsis -->
      ${overview ? `
        <div style="margin-top:20px;">
          <h3 style="font-size:13px;color:var(--clr-text-muted);text-transform:uppercase;
                     letter-spacing:0.1em;margin-bottom:8px;">Synopsis</h3>
          <p style="font-size:14px;line-height:1.7;color:rgba(240,240,245,0.85);">${escHtml(overview)}</p>
        </div>
      ` : ''}

      <!-- Director -->
      ${dirHTML ? `
        <div style="margin-top:20px;">
          <h3 style="font-size:13px;color:var(--clr-text-muted);text-transform:uppercase;
                     letter-spacing:0.1em;margin-bottom:8px;">Director</h3>
          ${dirHTML}
        </div>
      ` : ''}

      <!-- Cast -->
      ${castHTML ? `
        <div style="margin-top:20px;">
          <h3 style="font-size:13px;color:var(--clr-text-muted);text-transform:uppercase;
                     letter-spacing:0.1em;margin-bottom:12px;">Cast</h3>
          <div style="display:flex;gap:12px;overflow-x:auto;padding-bottom:8px;scrollbar-width:none;">
            ${castHTML}
          </div>
        </div>
      ` : ''}

      <!-- AI Revenue Forecast Panel (placeholder, filled async) -->
      <div id="modal-forecast-panel" style="margin-top:24px;">
        <div style="display:flex;align-items:center;gap:10px;margin-bottom:12px;">
          <h3 style="font-family:var(--font-display);font-size:1.3rem;letter-spacing:0.05em;
                     color:var(--clr-text);">🤖 AI Revenue Forecast</h3>
          <div class="skeleton" style="width:80px;height:20px;border-radius:6px;"></div>
        </div>
        <div class="skeleton" style="height:120px;border-radius:12px;"></div>
      </div>
    </div>
  `;
}

// ─── Wire Modal Buttons ───────────────────────────────────────────────────────
function wireModalButtons(box, movie) {
  const predictBtn   = box.querySelector('#modal-predict-btn');
  const watchlistBtn = box.querySelector('#modal-watchlist-btn');
  const trailerBtn   = box.querySelector('#modal-trailer-btn');
  const playBtn      = box.querySelector('#modal-play-trailer');

  predictBtn?.addEventListener('click', () => {
    closeModal();
    window.__mria_openPredict?.(movie.id);
  });

  watchlistBtn?.addEventListener('click', () => {
    toggleWatchlist(movie.id);
    const inList = get('watchlist').has(movie.id);
    watchlistBtn.textContent = inList ? '✓ In Watchlist' : '+ Watchlist';
    watchlistBtn.setAttribute('aria-pressed', inList);
    updateWatchlistButtons(movie.id, inList);
    showToast(inList ? 'Added to watchlist ✓' : 'Removed from watchlist', 'info');
  });

  const trailerKey = movie.trailer_key ||
    movie.videos?.results?.find(v => v.site === 'YouTube' && v.type === 'Trailer')?.key;

  const playTrailer = () => {
    if (!trailerKey) return;
    const backdropWrap = box.querySelector('[style*="aspect-ratio:16/9"]');
    if (!backdropWrap) return;
    backdropWrap.innerHTML = `
      <iframe
        src="https://www.youtube-nocookie.com/embed/${trailerKey}?autoplay=1&modestbranding=1"
        allow="autoplay; fullscreen; encrypted-media"
        allowfullscreen
        title="${escHtml(movie.title || movie.name)} trailer"
        style="position:absolute;inset:0;width:100%;height:100%;border:none;">
      </iframe>
    `;
    backdropWrap.style.position = 'relative';
  };

  trailerBtn?.addEventListener('click', playTrailer);
  playBtn?.addEventListener('click', playTrailer);
}

// ─── Load Forecast Panel (async) ──────────────────────────────────────────────
async function loadForecastPanel(box, movie) {
  const panel = box.querySelector('#modal-forecast-panel');
  if (!panel) return;

  try {
    // Try to get a cached prediction
    const predictions = get('predictions');
    const cached = predictions.find(p => p.movie_id === movie.id);

    const forecast = cached || await api.predict({
      movie_id:     movie.id,
      title:        movie.title || movie.name,
      budget:       movie.budget,
      release_date: movie.release_date,
      genres:       (movie.genres || []).map(g => g.name),
    }).catch(() => null);

    if (!forecast) {
      panel.innerHTML = buildForecastEmpty(movie);
      return;
    }

    panel.innerHTML = buildForecastHTML(forecast, movie);

    // Animate bars
    requestAnimationFrame(() => animateForecastBars(panel));

  } catch (err) {
    panel.innerHTML = buildForecastEmpty(movie);
  }
}

function buildForecastHTML(f, movie) {
  const predicted    = f.predicted_revenue || f.predicted || 0;
  const conservative = f.conservative || predicted * 0.7;
  const high         = f.high || predicted * 1.4;
  const confidence   = f.confidence || 0;
  const completeness = f.data_completeness || 0;

  const fmt = v => '$' + (v >= 1e9
    ? (v/1e9).toFixed(2) + 'B'
    : v >= 1e6
      ? (v/1e6).toFixed(1) + 'M'
      : v.toLocaleString());

  const badgeClass = completeness >= 0.8 ? 'ok' : completeness >= 0.5 ? 'user' : 'unavail';
  const badgeText  = completeness >= 0.8 ? '✓ OK' : completeness >= 0.5 ? 'Partial' : 'Low Data';

  return `
    <div style="margin-top:24px;">
      <div style="display:flex;align-items:center;gap:10px;margin-bottom:16px;flex-wrap:wrap;">
        <h3 style="font-family:var(--font-display);font-size:1.3rem;letter-spacing:0.05em;color:var(--clr-text);">
          🤖 AI Revenue Forecast
        </h3>
        <span class="data-badge ${badgeClass}">${badgeText}</span>
        <span style="font-size:11px;color:var(--clr-text-muted);">
          Confidence: ${Math.round(confidence * 100)}%
        </span>
      </div>

      <!-- Main predicted value -->
      <div style="text-align:center;padding:20px;background:var(--clr-bg-3);
                  border-radius:var(--radius-lg);margin-bottom:16px;border:1px solid var(--clr-border);">
        <div style="font-size:11px;color:var(--clr-text-muted);text-transform:uppercase;letter-spacing:0.1em;">
          Predicted Box Office Revenue
        </div>
        <div class="counter-value" style="font-family:var(--font-display);font-size:2.5rem;
                                          color:var(--clr-accent);letter-spacing:0.05em;margin:8px 0;">
          ${fmt(predicted)}
        </div>
        <div style="font-size:12px;color:var(--clr-text-muted);">
          Range: ${fmt(conservative)} — ${fmt(high)}
        </div>
      </div>

      <!-- Range bars -->
      <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;margin-bottom:16px;">
        ${buildRangeBar('Conservative', fmt(conservative), conservative, high, 'var(--clr-info)')}
        ${buildRangeBar('Predicted',    fmt(predicted),    conservative, high, 'var(--clr-accent)')}
        ${buildRangeBar('Optimistic',   fmt(high),         conservative, high, 'var(--clr-success)')}
      </div>

      <!-- Confidence bar -->
      <div style="margin-bottom:8px;">
        <div style="display:flex;justify-content:space-between;font-size:12px;
                    color:var(--clr-text-muted);margin-bottom:4px;">
          <span>Model Confidence</span>
          <span>${Math.round(confidence * 100)}%</span>
        </div>
        <div style="height:6px;background:var(--clr-surface-2);border-radius:6px;overflow:hidden;">
          <div class="forecast-bar" data-target="${confidence * 100}"
               style="height:100%;width:0%;background:linear-gradient(90deg,var(--clr-accent),var(--clr-gold));
                      border-radius:6px;transition:width 1.2s var(--ease-out);"></div>
        </div>
      </div>

      <button class="btn btn-primary" style="width:100%;margin-top:8px;"
              onclick="window.__mria_openPredict(${movie.id})">
        See Full Analysis →
      </button>
    </div>
  `;
}

function buildRangeBar(label, value, min, max, color) {
  const pct = max > min ? Math.round(((value === min ? min : value === max ? max : (min+max)/2) - min) / (max - min) * 100) : 50;
  return `
    <div style="text-align:center;padding:12px;background:var(--clr-bg-3);
                border-radius:var(--radius-md);border:1px solid var(--clr-border);">
      <div style="font-size:10px;color:var(--clr-text-muted);text-transform:uppercase;
                  letter-spacing:0.08em;margin-bottom:4px;">${label}</div>
      <div style="font-size:1rem;font-weight:700;color:${color};">${value}</div>
    </div>
  `;
}

function buildForecastEmpty(movie) {
  return `
    <div style="margin-top:24px;padding:20px;background:var(--clr-bg-3);
                border-radius:var(--radius-lg);border:1px solid var(--clr-border);text-align:center;">
      <div style="font-size:11px;color:var(--clr-text-muted);margin-bottom:12px;">
        No forecast yet for this movie.
      </div>
      <button class="btn btn-primary" onclick="window.__mria_openPredict(${movie.id})">
        🎯 Generate AI Forecast
      </button>
    </div>
  `;
}

function animateForecastBars(panel) {
  panel.querySelectorAll('.forecast-bar').forEach(bar => {
    const target = parseFloat(bar.dataset.target || 0);
    setTimeout(() => { bar.style.width = target + '%'; }, 100);
  });
}

// ─── Helpers ──────────────────────────────────────────────────────────────────
function escHtml(s) {
  return String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;')
                      .replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
function escAttr(s) { return String(s||'').replace(/"/g,'&quot;'); }
