"""
src/core/cache.py
================
Two-tier caching engine:
1. In-memory TTL/LRU cache for microsecond reads.
2. Persistent SQLite cache (`cache_entries`) with WAL mode support.
3. Stale-While-Revalidate support for non-blocking latency.
"""

import time
import json
import sqlite3
import asyncio
import logging
from typing import Any, Optional, Tuple, Callable
from collections import OrderedDict
from config.settings import DB_PATH

logger = logging.getLogger("mria.cache")

class MemoryLRU:
    def __init__(self, maxsize: int = 500):
        self.maxsize = maxsize
        self._store = OrderedDict()

    def get(self, key: str) -> Optional[Tuple[Any, float]]:
        """Returns (value, expires_at) or None."""
        if key not in self._store:
            return None
        self._store.move_to_end(key)
        return self._store[key]

    def set(self, key: str, value: Any, expires_at: float) -> None:
        if key in self._store:
            self._store.move_to_end(key)
        self._store[key] = (value, expires_at)
        if len(self._store) > self.maxsize:
            self._store.popitem(last=False)

    def delete(self, key: str) -> None:
        self._store.pop(key, None)

_mem_cache = MemoryLRU(maxsize=500)

def init_cache_table() -> None:
    """Ensure cache_entries table exists with indices in SQLite."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS cache_entries (
            key TEXT PRIMARY KEY,
            value_json TEXT NOT NULL,
            created_at REAL NOT NULL,
            expires_at REAL NOT NULL
        );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_cache_expires ON cache_entries(expires_at);")
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"Failed to initialize SQLite cache table: {e}")

def get_cached(key: str) -> Tuple[Optional[Any], str]:
    """
    Look up key in memory then SQLite.
    Returns: (value, status) where status is 'FRESH', 'STALE', or 'MISSING'.
    """
    now = time.time()
    
    # 1. Check in-memory LRU
    mem_hit = _mem_cache.get(key)
    if mem_hit:
        val, exp = mem_hit
        if now < exp:
            return val, "FRESH"
        return val, "STALE"

    # 2. Check SQLite persistent cache
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT value_json, expires_at FROM cache_entries WHERE key = ?", (key,))
        row = cursor.fetchone()
        conn.close()
        if row:
            value_json, expires_at = row
            val = json.loads(value_json)
            # Hydrate memory cache
            _mem_cache.set(key, val, expires_at)
            if now < expires_at:
                return val, "FRESH"
            return val, "STALE"
    except Exception as e:
        logger.warning(f"Cache read error for key {key}: {e}")

    return None, "MISSING"

def set_cached(key: str, value: Any, ttl_seconds: int) -> None:
    """Store value in both memory LRU and SQLite persistent cache."""
    now = time.time()
    expires_at = now + ttl_seconds
    _mem_cache.set(key, value, expires_at)
    
    try:
        val_json = json.dumps(value)
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("""
        INSERT INTO cache_entries (key, value_json, created_at, expires_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(key) DO UPDATE SET
            value_json = excluded.value_json,
            created_at = excluded.created_at,
            expires_at = excluded.expires_at;
        """, (key, val_json, now, expires_at))
        conn.commit()
        conn.close()
    except Exception as e:
        logger.warning(f"Cache write error for key {key}: {e}")

async def get_or_set_cached(
    key: str,
    ttl_seconds: int,
    fetch_coroutine: Callable,
    allow_stale: bool = True
) -> Any:
    """
    Two-tier caching with stale-while-revalidate pattern.
    """
    val, status = get_cached(key)
    if status == "FRESH":
        return val
    
    if status == "STALE" and allow_stale and val is not None:
        # Trigger background refresh without blocking
        async def _refresh():
            try:
                new_val = await fetch_coroutine()
                if new_val is not None:
                    set_cached(key, new_val, ttl_seconds)
            except Exception as ex:
                logger.warning(f"Background cache refresh failed for {key}: {ex}")
        asyncio.create_task(_refresh())
        return val

    # Must fetch synchronously
    new_val = await fetch_coroutine()
    if new_val is not None:
        set_cached(key, new_val, ttl_seconds)
    return new_val
