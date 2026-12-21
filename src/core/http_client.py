"""
src/core/http_client.py
======================
Async HTTP client module providing a single shared httpx.AsyncClient instance
with connection pooling, bounded timeouts (connect 3s, read 8s), and lifecycle hooks.
"""

import httpx
from typing import Optional

_client: Optional[httpx.AsyncClient] = None

def get_http_client() -> httpx.AsyncClient:
    """Return the global shared AsyncClient instance with connection pooling."""
    global _client
    if _client is None or _client.is_closed:
        timeout = httpx.Timeout(connect=3.0, read=8.0, write=5.0, pool=10.0)
        limits = httpx.Limits(max_keepalive_connections=20, max_connections=50)
        _client = httpx.AsyncClient(timeout=timeout, limits=limits, follow_redirects=True)
    return _client

async def close_http_client() -> None:
    """Close the global AsyncClient on application shutdown."""
    global _client
    if _client is not None and not _client.is_closed:
        await _client.aclose()
        _client = None
