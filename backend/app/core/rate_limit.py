"""In-memory sliding-window rate limiter middleware (Redis-ready interface)."""

from __future__ import annotations

import hashlib
import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, List, Tuple

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from backend.app.core.config import get_settings
from backend.app.core.exceptions import build_error_payload

ACTIVE_LIMITERS: List["InMemoryRateLimiter"] = []


class InMemoryRateLimiter:
    """Thread-safe sliding window rate limiter keyed by client identifier."""

    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        ACTIVE_LIMITERS.append(self)

    def clear(self) -> None:
        """Reset all tracked sliding-window buckets."""
        with self._lock:
            self._buckets.clear()

    def allow(self, key: str) -> Tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._buckets[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - q[0])))
                return False, retry_after
            q.append(now)
            return True, 0


def _apply_security_headers(response: Response, path: str) -> Response:
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Cache-Control"] = "no-store" if path.startswith("/api/v1/auth") else "private, max-age=0"
    return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Apply rate limiting and attach standard security headers to every response."""

    def __init__(self, app, max_requests: int | None = None, window_seconds: int | None = None) -> None:
        super().__init__(app)
        settings = get_settings()
        self.limiter = InMemoryRateLimiter(
            max_requests=max_requests or settings.rate_limit_requests,
            window_seconds=window_seconds or settings.rate_limit_window_seconds,
        )

    async def dispatch(self, request: Request, call_next) -> Response:
        client_ip = request.client.host if request.client else "unknown"
        auth_header = request.headers.get("Authorization", "")
        rate_key = (
            f"{client_ip}:{hashlib.sha256(auth_header.encode('utf-8')).hexdigest()[:12]}"
            if auth_header
            else client_ip
        )
        if request.url.path not in {"/health", "/health/ready", "/metrics"}:
            allowed, retry_after = self.limiter.allow(rate_key)
            if not allowed:
                err_res = JSONResponse(
                    status_code=429,
                    content=build_error_payload(
                        "Rate limit exceeded",
                        "rate_limit_exceeded",
                        retry_after_seconds=retry_after,
                    ),
                    headers={"Retry-After": str(retry_after)},
                )
                return _apply_security_headers(err_res, request.url.path)
        response = await call_next(request)
        return _apply_security_headers(response, request.url.path)
