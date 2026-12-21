/**
 * main.js — Application entry point
 * =================================
 * Boot order:
 *  1. Init debug panel logger (press 'D' key to toggle)
 *  2. Detect online/offline
 *  3. Init navbar (scroll + hamburger)
 *  4. Init settings panel
 *  5. Init pause button
 *  6. Init router (loads default #/predict)
 *  7. Init search
 *  8. Init modal
 *  9. Init poster wall background
 *  10. Init health status dot (reads /health every 60s)
 *  11. Mount global event hooks
 */

import { initNavbar, initSettings, initPauseButton, initOfflineDetection } from './ui.js';
import { initRouter } from './router.js';
import { initSearch } from './search.js';
import { initModal } from './modal.js';
import { initPosterWall } from './poster-wall.js';

// Global debug stores for the 'D' key debug panel
const _debugLogs = {
  errors: [],
  failedRequests: [],
};

// Capture console errors
const _origConsoleError = console.error;
console.error = function(...args) {
  _debugLogs.errors.unshift({
    time: new Date().toLocaleTimeString(),
    message: args.map(a => (typeof a === 'object' ? JSON.stringify(a) : String(a))).join(' ')
  });
  if (_debugLogs.errors.length > 20) _debugLogs.errors.pop();
  _origConsoleError.apply(console, args);
};

// Intercept window.fetch to track failed network requests
const _origFetch = window.fetch;
window.fetch = async function(...args) {
  try {
    const res = await _origFetch.apply(this, args);
    if (!res.ok) {
      const url = typeof args[0] === 'string' ? args[0] : (args[0]?.url || 'unknown');
      _debugLogs.failedRequests.unshift({
        time: new Date().toLocaleTimeString(),
        url,
        status: `${res.status} ${res.statusText}`,
      });
      if (_debugLogs.failedRequests.length > 20) _debugLogs.failedRequests.pop();
    }
    return res;
  } catch (err) {
    const url = typeof args[0] === 'string' ? args[0] : (args[0]?.url || 'unknown');
    _debugLogs.failedRequests.unshift({
      time: new Date().toLocaleTimeString(),
      url,
      status: `Network Error: ${err.message}`,
    });
    if (_debugLogs.failedRequests.length > 20) _debugLogs.failedRequests.pop();
    throw err;
  }
};

(async function boot() {
  // ── 1. Debug panel key listener ('D') ─────────────────
  initDebugPanel();

  // ── 2. Offline detection ──────────────────────────────
  initOfflineDetection();

  // ── 3. Navbar ─────────────────────────────────────────
  initNavbar();

  // ── 4. Settings ───────────────────────────────────────
  initSettings();

  // ── 5. Pause button ───────────────────────────────────
  initPauseButton();

  // ── 6. Router (triggers default #/predict load) ───────
  initRouter();

  // ── 7. Search ─────────────────────────────────────────
  initSearch();

  // ── 8. Modal ──────────────────────────────────────────
  initModal();

  // ── 9. Poster Wall Background ─────────────────────────
  initPosterWall();

  // ── 10. Health status dot ─────────────────────────────
  initHealthDot();

  // ── 11. Global hooks ──────────────────────────────────
  window.__mria_openPredict = (movieId) => {
    window.__mria_navigate?.('predict');
    setTimeout(() => {
      window.__mria_prefillPredict?.(movieId);
    }, 400);
  };

  console.info('[MRIA] Boot complete ✓ Default route: #/predict');
})();

// ── Health Status Dot ───────────────────────────────────
function initHealthDot() {
  let dot = document.getElementById('api-health-dot') || document.getElementById('health-dot');
  if (!dot) {
    dot = document.createElement('span');
    dot.id = 'api-health-dot';
    const logoEl = document.querySelector('.nav-left') || document.querySelector('.nav-logo');
    if (logoEl) logoEl.appendChild(dot);
  }

  dot.title = 'MRIA Core Active (Checking /health...)';
  dot.setAttribute('role', 'status');
  dot.setAttribute('aria-label', 'System health status');
  dot.className = 'nav-status-dot';

  async function checkHealth() {
    try {
      // First try /health, fallback to /api/health
      let res;
      try {
        res = await fetch('/health', { signal: AbortSignal.timeout(6000) });
      } catch (_) {
        res = await fetch('/api/health', { signal: AbortSignal.timeout(6000) });
      }

      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      const tmdbOk = data.tmdb_key_loaded === true;
      const dbOk = data.db_ok === true;
      const modelOk = data.model_loaded === true;
      const ytOk = data.youtube_key_loaded === true;

      if (tmdbOk && dbOk && modelOk) {
        dot.style.background = '#22c55e'; // Green
        dot.style.boxShadow = '0 0 8px rgba(34, 197, 94, 0.6)';
        dot.title = `All systems OK (TMDB key loaded, DB ok, Model loaded) — ${new Date().toLocaleTimeString()}`;
      } else {
        dot.style.background = '#facc15'; // Yellow
        dot.style.boxShadow = '0 0 8px rgba(250, 204, 21, 0.6)';
        const missing = [];
        if (!tmdbOk) missing.push('TMDB key missing (offline poster cache active)');
        if (!ytOk) missing.push('YouTube key missing');
        if (!dbOk) missing.push('Historical DB missing');
        if (!modelOk) missing.push('ML model not loaded');
        dot.title = `Partial functionality: ${missing.join('; ')} — ${new Date().toLocaleTimeString()}`;
      }
    } catch (e) {
      dot.style.background = '#ef4444'; // Red
      dot.style.boxShadow = '0 0 8px rgba(239, 68, 68, 0.7)';
      dot.title = `Backend connection error: ${e.message} — ${new Date().toLocaleTimeString()}`;
    }
  }

  checkHealth();
  setInterval(checkHealth, 60_000);
}

// ── Debug Panel (Toggle with 'D' key) ───────────────────
function initDebugPanel() {
  const panel = document.createElement('div');
  panel.id = 'debug-panel';
  panel.style.cssText = `
    display: none;
    position: fixed;
    bottom: 20px;
    right: 20px;
    width: 480px;
    max-width: 90vw;
    max-height: 400px;
    background: rgba(14, 14, 20, 0.95);
    border: 1px solid rgba(255, 46, 77, 0.4);
    box-shadow: 0 10px 30px rgba(0,0,0,0.8);
    border-radius: 8px;
    z-index: 999999;
    font-family: monospace;
    font-size: 12px;
    color: #e0e0e0;
    overflow: hidden;
    backdrop-filter: blur(12px);
  `;

  panel.innerHTML = `
    <div style="background: #181824; padding: 8px 12px; display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #2a2a3a;">
      <span style="font-weight: bold; color: #ff2e4d;">🛠 MRIA Diagnostics Panel (Press 'D' to close)</span>
      <button id="debug-close-btn" style="color: #aaa; cursor: pointer; font-size: 14px; background: none; border: none;">✕</button>
    </div>
    <div id="debug-content" style="padding: 12px; max-height: 350px; overflow-y: auto;">
      <!-- Populated on open -->
    </div>
  `;

  document.body.appendChild(panel);

  const closeBtn = panel.querySelector('#debug-close-btn');
  closeBtn?.addEventListener('click', () => {
    panel.style.display = 'none';
  });

  function renderDebugInfo() {
    const content = panel.querySelector('#debug-content');
    if (!content) return;

    let html = `
      <div style="margin-bottom: 12px;">
        <strong style="color: #f5c518;">📡 Recent Failed Network Requests:</strong>
    `;

    if (_debugLogs.failedRequests.length === 0) {
      html += `<div style="color: #22c55e; margin-top: 4px;">✓ None. All fetch requests succeeded.</div>`;
    } else {
      html += `<ul style="margin: 4px 0 0 16px; padding: 0;">`;
      _debugLogs.failedRequests.slice(0, 10).forEach(req => {
        html += `<li style="margin-bottom: 4px; color: #ef4444;">[${req.time}] <strong>${req.status}</strong> — <code>${req.url}</code></li>`;
      });
      html += `</ul>`;
    }

    html += `
      </div>
      <div>
        <strong style="color: #f5c518;">⚠️ Last 10 Console Errors:</strong>
    `;

    if (_debugLogs.errors.length === 0) {
      html += `<div style="color: #22c55e; margin-top: 4px;">✓ Zero console errors recorded.</div>`;
    } else {
      html += `<ul style="margin: 4px 0 0 16px; padding: 0;">`;
      _debugLogs.errors.slice(0, 10).forEach(err => {
        html += `<li style="margin-bottom: 4px; color: #ff6b6b;">[${err.time}] ${err.message}</li>`;
      });
      html += `</ul>`;
    }

    html += `</div>`;
    content.innerHTML = html;
  }

  window.addEventListener('keydown', (e) => {
    // Only toggle if not actively typing in an input or textarea
    const tag = document.activeElement?.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || document.activeElement?.isContentEditable) {
      return;
    }

    if (e.key === 'd' || e.key === 'D') {
      const isVisible = panel.style.display === 'block';
      if (isVisible) {
        panel.style.display = 'none';
      } else {
        renderDebugInfo();
        panel.style.display = 'block';
      }
    }
  });
}
