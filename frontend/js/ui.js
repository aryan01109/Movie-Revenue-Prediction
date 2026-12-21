/**
 * ui.js — Shared UI utilities: toasts, navbar scroll, offline detection,
 *         settings panel, pause button, preview trailer loader
 */

import { get, set, subscribe } from './store.js';
import { applyRotationSettings } from './poster-rotator.js';
import { api } from './api.js';

// ─── Navbar Scroll ────────────────────────────────────────────────────────────
export function initNavbar() {
  const nav = document.getElementById('navbar');
  if (!nav) return;

  const onScroll = () => {
    nav.classList.toggle('scrolled', window.scrollY > 10);
  };

  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  // Hamburger
  const burger  = document.getElementById('hamburger');
  const mobileNav = document.getElementById('mobile-nav');

  burger?.addEventListener('click', () => {
    const open = burger.classList.toggle('open');
    burger.setAttribute('aria-expanded', open);
    mobileNav?.classList.toggle('open', open);
    mobileNav?.setAttribute('aria-hidden', !open);
    set('modalOpen', open);
  });

  // Close mobile nav on link click
  mobileNav?.querySelectorAll('.nav-link').forEach(link => {
    link.addEventListener('click', () => {
      burger?.classList.remove('open');
      burger?.setAttribute('aria-expanded', 'false');
      mobileNav.classList.remove('open');
      mobileNav.setAttribute('aria-hidden', 'true');
      set('modalOpen', false);
    });
  });
}

// ─── Settings Panel ───────────────────────────────────────────────────────────
export function initSettings() {
  const btn   = document.getElementById('settings-btn');
  const panel = document.getElementById('settings-panel');
  if (!btn || !panel) return;

  btn.addEventListener('click', e => {
    e.stopPropagation();
    const open = panel.classList.toggle('open');
    btn.setAttribute('aria-expanded', open);
    panel.setAttribute('aria-hidden', !open);
  });

  document.addEventListener('click', e => {
    if (!panel.contains(e.target) && e.target !== btn) {
      panel.classList.remove('open');
      btn.setAttribute('aria-expanded', 'false');
      panel.setAttribute('aria-hidden', 'true');
    }
  });

  // Rotation speed
  const speedSel = document.getElementById('rotation-speed');
  speedSel?.addEventListener('change', () => {
    applyRotationSettings({ speed: Number(speedSel.value) });
  });

  // Live tiles toggle
  const liveTog = document.getElementById('live-tiles-toggle');
  liveTog?.addEventListener('change', () => {
    applyRotationSettings({ enabled: liveTog.checked });
  });

  // Reduced motion
  const rmTog = document.getElementById('reduced-motion-toggle');
  rmTog?.addEventListener('change', () => {
    set('reducedMotion', rmTog.checked);
    document.documentElement.style.setProperty(
      '--dur-normal', rmTog.checked ? '0ms' : '300ms'
    );
  });

  // Sync reduced motion toggle to OS preference
  const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
  if (rmTog) rmTog.checked = mq.matches;

  // Trailer autoplay
  const trailTog = document.getElementById('trailer-autoplay-toggle');
  trailTog?.addEventListener('change', () => {
    set('trailerAutoplay', trailTog.checked);
  });

  // Grid density
  const densitySel = document.getElementById('grid-density');
  densitySel?.addEventListener('change', () => {
    set('gridDensity', densitySel.value);
    applyGridDensity(densitySel.value);
  });
}

function applyGridDensity(density) {
  const map = { compact: '140px', normal: '180px', wide: '220px' };
  document.documentElement.style.setProperty(
    '--card-w', map[density] || '180px'
  );
}

// ─── Global Pause Button ──────────────────────────────────────────────────────
export function initPauseButton() {
  const btn = document.getElementById('pause-animations-btn') || document.getElementById('pause-btn');
  if (!btn) return;

  const updateLabel = (paused) => {
    btn.classList.toggle('is-paused', paused);
    btn.setAttribute('aria-pressed', paused);
    const textEl = btn.querySelector('.pill-text');
    if (textEl) {
      textEl.textContent = paused ? 'Resume Animations' : 'Pause Animations';
    } else {
      btn.textContent = paused ? '▶ Resume Animations' : '⏸ Pause Animations';
    }
    document.body.classList.toggle('animations-paused', paused);
  };

  btn.addEventListener('click', () => {
    const paused = !get('globalPaused');
    set('globalPaused', paused);
    localStorage.setItem('mria_animations_paused', String(paused));
    updateLabel(paused);
  });

  subscribe('globalPaused', paused => {
    updateLabel(paused);
  });
}

// ─── Toast System ─────────────────────────────────────────────────────────────
const ICONS = { info: 'ℹ', success: '✓', error: '⚠', warn: '⚡' };

export function showToast(message, type = 'info', duration = 4000) {
  const container = document.getElementById('toast-container');
  if (!container) return;

  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.setAttribute('role', 'alert');
  toast.setAttribute('aria-live', 'assertive');
  toast.innerHTML = `
    <span class="toast-icon" aria-hidden="true">${ICONS[type] || 'ℹ'}</span>
    <span>${escHtml(message)}</span>
    <button style="margin-left:auto;background:none;border:none;color:var(--clr-text-muted);cursor:pointer;font-size:16px"
            aria-label="Dismiss notification" onclick="this.closest('.toast').remove()">✕</button>
  `;

  container.appendChild(toast);

  setTimeout(() => {
    toast.classList.add('out');
    toast.addEventListener('animationend', () => toast.remove(), { once: true });
  }, duration);
}

// ─── Offline Detection ────────────────────────────────────────────────────────
export function initOfflineDetection() {
  const update = () => document.body.classList.toggle('offline', !navigator.onLine);
  window.addEventListener('online',  update);
  window.addEventListener('offline', update);
  update();
}

// ─── Preview Trailer Loader ───────────────────────────────────────────────────
export async function loadPreviewTrailer(card, movieId) {
  if (!get('trailerAutoplay')) return;

  const wrap = card.querySelector('.preview-trailer');
  if (!wrap || wrap.querySelector('iframe')) return;  // already loaded

  try {
    const detail = await api.movieDetail(movieId);
    const key    = detail.trailer_key || detail.videos?.results?.find(
      v => v.site === 'YouTube' && v.type === 'Trailer'
    )?.key;

    if (!key) return;

    const thumb = wrap.querySelector('.preview-trailer-thumb');
    const play  = wrap.querySelector('.preview-trailer-play');
    if (thumb) thumb.style.display = 'none';
    if (play)  play.style.display  = 'none';

    const iframe      = document.createElement('iframe');
    iframe.src        = `https://www.youtube-nocookie.com/embed/${key}?autoplay=1&mute=1&controls=0&modestbranding=1`;
    iframe.allow      = 'autoplay; encrypted-media';
    iframe.title      = 'Movie trailer preview';
    iframe.setAttribute('loading', 'lazy');
    wrap.appendChild(iframe);

  } catch { /* silently ignore */ }
}

// ─── Watchlist UI feedback ────────────────────────────────────────────────────
export function updateWatchlistButtons(movieId, inList) {
  document.querySelectorAll(`[data-movie-id="${movieId}"] .preview-watchlist`).forEach(btn => {
    btn.textContent = inList ? '✓ Listed' : '+ List';
    btn.classList.toggle('btn-primary', inList);
    btn.classList.toggle('btn-ghost', !inList);
  });
}

// ─── Helpers ──────────────────────────────────────────────────────────────────
function escHtml(s) {
  return String(s || '')
    .replace(/&/g,'&amp;').replace(/</g,'&lt;')
    .replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
