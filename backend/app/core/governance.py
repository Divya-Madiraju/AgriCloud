"""API Governance Middleware: Payload Size Limits, Idempotency Keys, Abuse Detection, Versioning & Tracing Headers."""

from __future__ import annotations

import hashlib
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Deque, Dict, List, Optional, Tuple

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from backend.app.core.config import get_settings
from backend.app.core.exceptions import build_error_payload

ACTIVE_ABUSE_DETECTORS: List["AbuseDetector"] = []
ACTIVE_IDEMPOTENCY_STORES: List["IdempotencyStore"] = []


@dataclass
class CachedIdempotentResponse:
    body_hash: str
    status_code: int
    body: bytes
    content_type: str
    created_at: float


class IdempotencyStore:
    """Thread-safe idempotency key store preventing duplicate POST mutations."""

    def __init__(self, ttl_seconds: int = 3600) -> None:
        self.ttl_seconds = ttl_seconds
        self._entries: Dict[str, CachedIdempotentResponse] = {}
        self._lock = threading.Lock()
        ACTIVE_IDEMPOTENCY_STORES.append(self)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()

    def get(self, key: str) -> Optional[CachedIdempotentResponse]:
        now = time.monotonic()
        with self._lock:
            item = self._entries.get(key)
            if not item:
                return None
            if now - item.created_at > self.ttl_seconds:
                self._entries.pop(key, None)
                return None
            return item

    def set(self, key: str, entry: CachedIdempotentResponse) -> None:
        with self._lock:
            self._entries[key] = entry


class AbuseDetector:
    """Detects sustained unauthorized/forbidden probing bursts and enforces cooldown throttling."""

    def __init__(self, threshold_4xx: int = 40, window_seconds: int = 60, block_seconds: int = 60) -> None:
        self.threshold_4xx = threshold_4xx
        self.window_seconds = window_seconds
        self.block_seconds = block_seconds
        self._failures: Dict[str, Deque[float]] = defaultdict(deque)
        self._blocked_until: Dict[str, float] = {}
        self._total_blocked_events = 0
        self._lock = threading.Lock()
        ACTIVE_ABUSE_DETECTORS.append(self)

    def clear(self) -> None:
        with self._lock:
            self._failures.clear()
            self._blocked_until.clear()
            self._total_blocked_events = 0

    def is_blocked(self, actor_key: str) -> Tuple[bool, int]:
        now = time.monotonic()
        with self._lock:
            until = self._blocked_until.get(actor_key)
            if until is None:
                return False, 0
            if now >= until:
                self._blocked_until.pop(actor_key, None)
                return False, 0
            return True, max(1, int(until - now))

    def record_status(self, actor_key: str, status_code: int) -> None:
        if status_code not in {401, 403, 404}:
            return
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._failures[actor_key]
            while q and q[0] < cutoff:
                q.popleft()
            q.append(now)
            if len(q) >= self.threshold_4xx:
                self._blocked_until[actor_key] = now + self.block_seconds
                self._total_blocked_events += 1

    def get_stats(self) -> Dict[str, int]:
        now = time.monotonic()
        with self._lock:
            active = sum(1 for until in self._blocked_until.values() if until > now)
            return {
                "active_blocked_actors": active,
                "total_abuse_blocks": self._total_blocked_events,
                "threshold_4xx_per_window": self.threshold_4xx,
            }


GLOBAL_IDEMPOTENCY = IdempotencyStore()
GLOBAL_ABUSE_DETECTOR = AbuseDetector(threshold_4xx=get_settings().abuse_threshold_4xx)


class ApiGovernanceMiddleware(BaseHTTPMiddleware):
    """Enforces request size limits, abuse detection, Idempotency-Key semantics, and API governance headers."""

    def __init__(self, app) -> None:
        super().__init__(app)
        self.settings = get_settings()

    async def dispatch(self, request: Request, call_next) -> Response:
        actor_ip = request.client.host if request.client else "unknown"
        auth_sig = hashlib.sha256(request.headers.get("Authorization", "").encode("utf-8")).hexdigest()[:12]
        actor_key = f"{actor_ip}:{auth_sig}"

        blocked, retry_after = GLOBAL_ABUSE_DETECTOR.is_blocked(actor_key)
        if blocked:
            return JSONResponse(
                status_code=429,
                content=build_error_payload(
                    "Suspicious API abuse spike detected; temporary cooldown active",
                    "abuse_detected",
                ),
                headers={"Retry-After": str(retry_after), "X-API-Version": "v1"},
            )

        # Payload size guard for non-multipart JSON / form submissions
        content_type = request.headers.get("content-type", "")
        raw_cl = request.headers.get("content-length")
        if raw_cl and not content_type.startswith("multipart/form-data"):
            try:
                if int(raw_cl) > self.settings.max_json_body_bytes:
                    return JSONResponse(
                        status_code=413,
                        content=build_error_payload(
                            "JSON request payload exceeds maximum allowed bytes",
                            "payload_too_large",
                        ),
                        headers={"X-API-Version": "v1"},
                    )
            except ValueError:
                pass

        idem_key = request.headers.get("Idempotency-Key")
        if idem_key and request.method.upper() in {"POST", "PUT", "PATCH"}:
            body_bytes = await request.body()
            if len(body_bytes) > self.settings.max_json_body_bytes and not content_type.startswith("multipart/form-data"):
                return JSONResponse(
                    status_code=413,
                    content=build_error_payload(
                        "JSON request payload exceeds maximum allowed bytes",
                        "payload_too_large",
                    ),
                    headers={"X-API-Version": "v1"},
                )
            body_hash = hashlib.sha256(body_bytes).hexdigest()
            cache_key = f"{actor_key}:{request.method}:{request.url.path}:{idem_key}"
            existing = GLOBAL_IDEMPOTENCY.get(cache_key)
            if existing:
                if existing.body_hash != body_hash:
                    return JSONResponse(
                        status_code=409,
                        content=build_error_payload(
                            "Idempotency-Key reused with different request payload",
                            "idempotency_conflict",
                        ),
                        headers={"X-API-Version": "v1"},
                    )
                return Response(
                    content=existing.body,
                    status_code=existing.status_code,
                    media_type=existing.content_type,
                    headers={"X-Idempotency-Replayed": "true", "X-API-Version": "v1"},
                )

            response = await call_next(request)
            resp_body = b""
            async for chunk in response.body_iterator:
                resp_body += chunk
            if 200 <= response.status_code < 300:
                GLOBAL_IDEMPOTENCY.set(
                    cache_key,
                    CachedIdempotentResponse(
                        body_hash=body_hash,
                        status_code=response.status_code,
                        body=resp_body,
                        content_type=response.media_type or "application/json",
                        created_at=time.monotonic(),
                    ),
                )
            new_headers = dict(response.headers)
            new_headers["X-API-Version"] = "v1"
            new_headers["X-Idempotency-Replayed"] = "false"
            return Response(
                content=resp_body,
                status_code=response.status_code,
                headers=new_headers,
                media_type=response.media_type,
            )

        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            GLOBAL_ABUSE_DETECTOR.record_status(actor_key, response.status_code)
        response.headers["X-API-Version"] = "v1"
        return response
