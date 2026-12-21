/**
 * search.js — Smart instant search with debounce, keyboard nav,
 *             recent searches, and live poster results
 */

import { api, posterUrl } from './api.js';
import { get, addRecentSearch } from './store.js';

const DEBOUNCE_MS = 300;

let _debounceTimer = null;
let _kbIndex       = -1;
let _results       = [];

// ─── Init ─────────────────────────────────────────────────────────────────────
export function initSearch() {
  const toggleBtn  = document.getElementById('search-toggle');
  const inputWrap  = document.getElementById('search-input-wrap');
  const input      = document.getElementById('search-input');
  const clearBtn   = document.getElementById('search-clear');
  const resultsEl  = document.getElementById('search-results');

  if (!input || !resultsEl) return;

  // Toggle open/close
  toggleBtn?.addEventListener('click', () => {
    const isOpen = inputWrap?.classList.toggle('open');
    toggleBtn.setAttribute('aria-expanded', isOpen);
    inputWrap?.setAttribute('aria-expanded', isOpen);
    if (isOpen) {
      input.focus();
      showRecent(resultsEl);
    } else {
      closeResults(resultsEl);
      input.value = '';
    }
  });

  // Input debounce
  input.addEventListener('input', () => {
    const q = input.value.trim();
    clearTimeout(_debounceTimer);

    if (!q) {
      showRecent(resultsEl);
      return;
    }

    _debounceTimer = setTimeout(() => runSearch(q, resultsEl), DEBOUNCE_MS);
  });

  // Clear button
  clearBtn?.addEventListener('click', () => {
    input.value = '';
    input.focus();
    showRecent(resultsEl);
  });

  // Keyboard navigation
  input.addEventListener('keydown', e => {
    const items = resultsEl.querySelectorAll('.search-result-item');

    if (e.key === 'ArrowDown') {
      e.preventDefault();
      _kbIndex = Math.min(_kbIndex + 1, items.length - 1);
      updateKeyboardFocus(items);
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      _kbIndex = Math.max(_kbIndex - 1, -1);
      updateKeyboardFocus(items);
      if (_kbIndex === -1) input.focus();
    } else if (e.key === 'Enter') {
      if (_kbIndex >= 0) {
        items[_kbIndex]?.click();
      } else {
        const q = input.value.trim();
        if (q) navigateToSearch(q);
      }
    } else if (e.key === 'Escape') {
      closeResults(resultsEl);
      toggleBtn?.click();  // close search bar
    }
  });

  // Click outside to close
  document.addEventListener('click', e => {
    if (!e.target.closest('#search-wrapper')) {
      closeResults(resultsEl);
    }
  });

  // Global search trigger from poster wall
  window.__mria_triggerSearch = (q) => {
    const wrap = document.getElementById('search-input-wrap');
    wrap?.classList.add('open');
    if (input) {
      input.value = q;
      input.focus();
      runSearch(q, resultsEl);
    }
  };
}

// ─── Run Search ───────────────────────────────────────────────────────────────
async function runSearch(q, resultsEl) {
  openResults(resultsEl);
  resultsEl.innerHTML = `
    <div style="padding:12px 16px;color:var(--clr-text-muted);font-size:13px;">
      Searching…
    </div>`;

  try {
    const data = await api.search(q);
    _results   = (data.results || data || []).slice(0, 8);
    _kbIndex   = -1;

    if (!_results.length) {
      resultsEl.innerHTML = `
        <div style="padding:12px 16px;color:var(--clr-text-muted);font-size:13px;">
          No results for "<strong>${escHtml(q)}</strong>"
        </div>`;
      return;
    }

    renderResults(_results, resultsEl, q);
    addRecentSearch(q);

  } catch (err) {
    resultsEl.innerHTML = `
      <div style="padding:12px 16px;color:var(--clr-error);font-size:13px;">
        Search failed. Check your connection.
      </div>`;
  }
}

// ─── Render Results ───────────────────────────────────────────────────────────
function renderResults(movies, container, query) {
  container.innerHTML = `
    <div style="padding:8px 16px 4px;font-size:11px;color:var(--clr-text-dim);
                text-transform:uppercase;letter-spacing:0.1em;">
      Results for "${escHtml(query)}"
    </div>
    ${movies.map(m => renderResultItem(m)).join('')}
    <div style="border-top:1px solid var(--clr-border);padding:8px 16px;">
      <button onclick="window.__mria_navigate('predict')" 
              style="background:none;border:none;color:var(--clr-accent);
                     font-size:12px;cursor:pointer;font-family:var(--font-body)">
        → See full search results
      </button>
    </div>
  `;

  container.querySelectorAll('.search-result-item').forEach((item, i) => {
    item.addEventListener('click', () => {
      const id = Number(item.dataset.movieId);
      window.__mria_openModal?.(id);
      document.getElementById('search-input').value = '';
      closeResults(container);
    });
  });
}

function renderResultItem(m) {
  const thumb = posterUrl(m.poster_path, 'w92');
  const year  = (m.release_date || '').slice(0, 4);
  const rating = m.vote_average ? `★ ${Number(m.vote_average).toFixed(1)}` : '';

  return `
    <div class="search-result-item" 
         role="option"
         data-movie-id="${m.id}"
         aria-label="${escAttr(m.title || m.name)}, ${year}"
         tabindex="-1">
      <img class="search-result-thumb"
           src="${thumb || ''}"
           alt="${escAttr(m.title || m.name)}"
           onerror="this.style.display='none'"
           loading="lazy" />
      <div class="search-result-info">
        <div class="search-result-title">${escHtml(m.title || m.name)}</div>
        <div class="search-result-meta">${year}${rating ? ' · ' + rating : ''}</div>
      </div>
      <button class="btn btn-ghost" style="font-size:11px;padding:4px 8px;flex-shrink:0"
              onclick="event.stopPropagation();window.__mria_openPredict?.(${m.id})"
              aria-label="Predict revenue for ${escAttr(m.title || m.name)}">
        🎯
      </button>
    </div>
  `;
}

// ─── Recent Searches ──────────────────────────────────────────────────────────
function showRecent(container) {
  const recent = get('recentSearches') || [];
  if (!recent.length) {
    closeResults(container);
    return;
  }

  openResults(container);
  container.innerHTML = `
    <div style="padding:8px 16px 4px;font-size:11px;color:var(--clr-text-dim);
                text-transform:uppercase;letter-spacing:0.1em;">Recent searches</div>
    ${recent.map(s => `
      <div class="search-result-item" 
           role="option"
           style="cursor:pointer"
           onclick="document.getElementById('search-input').value='${escAttr(s)}';
                    window.__mria_triggerSearch('${escAttr(s)}')">
        <span style="font-size:16px;flex-shrink:0;">🕐</span>
        <div class="search-result-info">
          <div class="search-result-title">${escHtml(s)}</div>
        </div>
      </div>
    `).join('')}
  `;
}

// ─── Open/Close Helpers ───────────────────────────────────────────────────────
function openResults(container) {
  container.classList.add('open');
  container.setAttribute('aria-expanded', 'true');
}

function closeResults(container) {
  container.classList.remove('open');
  container.setAttribute('aria-expanded', 'false');
  _kbIndex = -1;
}

function updateKeyboardFocus(items) {
  items.forEach((item, i) => {
    item.classList.toggle('keyboard-focus', i === _kbIndex);
    if (i === _kbIndex) item.scrollIntoView({ block: 'nearest' });
  });
}

function navigateToSearch(q) {
  window.__mria_navigate?.('predict');
}

// ─── Helpers ──────────────────────────────────────────────────────────────────
function escHtml(s) {
  return String(s||'')
    .replace(/&/g,'&amp;').replace(/</g,'&lt;')
    .replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

function escAttr(s) { return String(s||'').replace(/"/g,'&quot;'); }
