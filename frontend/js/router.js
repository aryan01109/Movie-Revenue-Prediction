/**
 * router.js — Hash-based SPA router with fade transitions
 * =======================================================
 * Routes:
 *   #/predict
 *   #/actors
 *   #/directors
 *   #/search-trends
 *   #/social
 *   #/trailers
 *   #/forecast
 *   #/explain
 *   #/history
 *   #/lab (Box Office Lab)
 *
 * Default: #/predict (Home page removed)
 * Unknown routes automatically redirect to #/predict.
 * Dynamic module loading on first visit with in-memory caching.
 */

import { get, set } from './store.js';
import { showToast } from './ui.js';

const PAGE_MODULES = {
  predict: () => import('./pages/predict.js'),
};

// Aliases to gracefully resolve any route variation back to predict
const ROUTE_ALIASES = {
  '': 'predict',
  '/': 'predict',
  'prediction': 'predict',
  'home': 'predict',
};

// Cache of loaded page modules
const _loaded = new Map();

// ─── Init ─────────────────────────────────────────────────────────────────────
export function initRouter() {
  // Handle link clicks with data-page
  document.addEventListener('click', e => {
    const link = e.target.closest('[data-page]');
    if (!link) return;
    e.preventDefault();
    const page = link.dataset.page;
    if (page) navigate(page);
  });

  // Handle hash changes (browser back/forward)
  window.addEventListener('hashchange', () => {
    const page = hashToPage(window.location.hash);
    if (page && page !== get('currentPage')) {
      navigate(page, false);
    }
  });

  // Initial load — default to predict
  const initial = hashToPage(window.location.hash) || 'predict';
  navigate(initial, false);
}

// ─── Navigate ─────────────────────────────────────────────────────────────────
export async function navigate(rawPage, updateHash = true) {
  let page = (rawPage || '').toLowerCase().trim();

  // Check aliases
  if (ROUTE_ALIASES[page]) {
    page = ROUTE_ALIASES[page];
  }

  // Unknown routes → redirect to predict
  if (!PAGE_MODULES[page]) {
    console.warn(`[Router] Unknown route '${rawPage}' → redirecting to predict`);
    page = 'predict';
  }

  const prevPage = get('currentPage');
  if (page === prevPage && document.getElementById(`page-${page}`)?.classList.contains('active')) {
    return;
  }

  set('currentPage', page);

  // Update hash
  if (updateHash) {
    window.location.hash = `#/${page}`;
  }

  // Update nav links
  document.querySelectorAll('[data-page]').forEach(el => {
    el.classList.toggle('active', el.dataset.page === page);
  });

  // Map route alias to container ID
  const containerId = page === 'box-office-lab' ? 'page-lab' : `page-${page}`;
  const prevContainerId = prevPage === 'box-office-lab' ? 'page-lab' : `page-${prevPage}`;

  const prevEl = document.getElementById(prevContainerId);
  const nextEl = document.getElementById(containerId);

  if (!nextEl) {
    console.warn('[Router] Missing page container element for:', page);
    return;
  }

  // Fade out previous
  if (prevEl && prevEl !== nextEl) {
    prevEl.classList.remove('active');
    prevEl.setAttribute('aria-hidden', 'true');
    prevEl.style.opacity = '0';
    await new Promise(r => setTimeout(r, 200));
    prevEl.style.opacity = '';
  }

  // Hide any other active pages to avoid ghost overlays
  document.querySelectorAll('.page.active').forEach(p => {
    if (p !== nextEl) {
      p.classList.remove('active');
      p.setAttribute('aria-hidden', 'true');
    }
  });

  // Load page module if not yet loaded
  if (!_loaded.has(page)) {
    try {
      const mod = await PAGE_MODULES[page]();
      _loaded.set(page, mod);
      if (typeof mod.initPage === 'function') {
        await mod.initPage(nextEl);
      }
    } catch (err) {
      console.error('[Router] Failed to load page:', page, err);
      showToast(`Failed to load page: ${page}`, 'error');
    }
  } else {
    // Refresh if page has a refresh hook
    const mod = _loaded.get(page);
    if (typeof mod.refreshPage === 'function') {
      mod.refreshPage(nextEl);
    }
  }

  // Fade in next
  nextEl.classList.add('active');
  nextEl.setAttribute('aria-hidden', 'false');

  // Scroll to top
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

// ─── Global navigate hook ─────────────────────────────────────────────────────
window.__mria_navigate = navigate;

// ─── Helpers ──────────────────────────────────────────────────────────────────
function hashToPage(hash) {
  let cleaned = (hash || '').trim();
  if (cleaned.startsWith('#')) cleaned = cleaned.slice(1);
  if (cleaned.startsWith('/')) cleaned = cleaned.slice(1);
  if (cleaned.endsWith('/')) cleaned = cleaned.slice(0, -1);
  cleaned = cleaned.toLowerCase();

  if (!cleaned) return 'predict';
  if (ROUTE_ALIASES[cleaned]) return ROUTE_ALIASES[cleaned];
  return PAGE_MODULES[cleaned] ? cleaned : 'predict';
}
