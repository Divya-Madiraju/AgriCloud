"""Redis-Ready Multi-Tenant Cache with TTL, Prefix Invalidation & Hit/Miss Metrics."""

from __future__ import annotations

import json
import threading
import time
from typing import Any, Callable, Dict, Optional

from backend.app.core.config import get_settings


class TenantCacheBackend:
    """TTL cache supporting Redis when reachable and thread-safe in-memory fallback locally."""

    def __init__(self, redis_url: Optional[str] = None) -> None:
        url = redis_url or get_settings().redis_url
        self._redis = None
        self._backend_name = "memory"
        if url:
            try:
                import redis  # type: ignore

                client = redis.Redis.from_url(url, socket_connect_timeout=0.5, socket_timeout=0.5)
                client.ping()
                self._redis = client
                self._backend_name = "redis"
            except Exception:
                self._redis = None
                self._backend_name = "memory"

        self._store: Dict[str, tuple[float, Any]] = {}
        self._hits = 0
        self._misses = 0
        self._lock = threading.Lock()

    def clear(self) -> None:
        with self._lock:
            self._store.clear()
            self._hits = 0
            self._misses = 0

    def get(self, key: str) -> Any | None:
        if self._redis is not None:
            try:
                raw = self._redis.get(key)
                if raw is not None:
                    with self._lock:
                        self._hits += 1
                    return json.loads(raw)
                with self._lock:
                    self._misses += 1
                return None
            except Exception:
                pass

        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if not entry:
                self._misses += 1
                return None
            exp, val = entry
            if now >= exp:
                self._store.pop(key, None)
                self._misses += 1
                return None
            self._hits += 1
            return val

    def set(self, key: str, value: Any, ttl_seconds: int = 30) -> None:
        if self._redis is not None:
            try:
                self._redis.setex(key, ttl_seconds, json.dumps(value, default=str))
                return
            except Exception:
                pass
        with self._lock:
            self._store[key] = (time.monotonic() + ttl_seconds, value)

    def get_or_set(self, key: str, loader_fn: Callable[[], Any], ttl_seconds: int = 30) -> Any:
        cached = self.get(key)
        if cached is not None:
            return cached
        val = loader_fn()
        self.set(key, val, ttl_seconds=ttl_seconds)
        return val

    def invalidate_prefix(self, prefix: str) -> int:
        removed = 0
        with self._lock:
            keys = [k for k in self._store.keys() if k.startswith(prefix)]
            for k in keys:
                self._store.pop(k, None)
                removed += 1
        return removed

    def get_stats(self) -> Dict[str, Any]:
        with self._lock:
            total = self._hits + self._misses
            return {
                "backend": self._backend_name,
                "hits": self._hits,
                "misses": self._misses,
                "hit_ratio": round(self._hits / total, 4) if total > 0 else 0.0,
                "cached_keys": len(self._store),
            }


GLOBAL_CACHE = TenantCacheBackend()
