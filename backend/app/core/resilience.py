"""Resilience Primitives: Circuit Breaker, Exponential Backoff Retry, and Timeout Enforcement."""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from typing import Any, Callable, Dict, Optional, TypeVar

T = TypeVar("T")


class CircuitOpenError(RuntimeError):
    """Raised when a circuit breaker is open and no fallback was supplied."""


class CircuitBreaker:
    """Thread-safe three-state circuit breaker (closed -> open -> half_open)."""

    def __init__(
        self,
        name: str,
        failure_threshold: int = 3,
        recovery_timeout_s: float = 15.0,
    ) -> None:
        self.name = name
        self.failure_threshold = max(1, failure_threshold)
        self.recovery_timeout_s = max(0.1, recovery_timeout_s)
        self._state = "closed"
        self._failure_count = 0
        self._opened_at: Optional[float] = None
        self._success_count = 0
        self._lock = threading.Lock()
        GLOBAL_BREAKERS[name] = self

    @property
    def state(self) -> str:
        with self._lock:
            if self._state == "open" and self._opened_at is not None:
                if time.monotonic() - self._opened_at >= self.recovery_timeout_s:
                    self._state = "half_open"
            return self._state

    def call(
        self,
        fn: Callable[..., T],
        *args: Any,
        fallback: Optional[Callable[[], T]] = None,
        **kwargs: Any,
    ) -> T:
        curr_state = self.state
        if curr_state == "open":
            if fallback is not None:
                return fallback()
            raise CircuitOpenError(f"Circuit breaker '{self.name}' is open")

        try:
            res = fn(*args, **kwargs)
        except Exception as exc:
            with self._lock:
                self._failure_count += 1
                if self._failure_count >= self.failure_threshold or self._state == "half_open":
                    self._state = "open"
                    self._opened_at = time.monotonic()
            if fallback is not None:
                return fallback()
            raise exc

        with self._lock:
            self._failure_count = 0
            self._state = "closed"
            self._opened_at = None
            self._success_count += 1
        return res

    def status_dict(self) -> Dict[str, Any]:
        st = self.state
        with self._lock:
            return {
                "name": self.name,
                "state": st,
                "failure_count": self._failure_count,
                "success_count": self._success_count,
                "failure_threshold": self.failure_threshold,
            }


GLOBAL_BREAKERS: Dict[str, CircuitBreaker] = {}
DEFAULT_EXTERNAL_BREAKER = CircuitBreaker("external_connectors", failure_threshold=3, recovery_timeout_s=15.0)
DEFAULT_ML_BREAKER = CircuitBreaker("ml_inference", failure_threshold=5, recovery_timeout_s=10.0)


def retry_with_backoff(
    fn: Callable[[], T],
    max_retries: int = 2,
    base_delay_s: float = 0.02,
    timeout_s: Optional[float] = None,
) -> T:
    """Execute callable with bounded timeout and exponential backoff retries."""
    attempt = 0
    last_exc: Exception | None = None
    while attempt <= max_retries:
        try:
            if timeout_s is not None:
                with ThreadPoolExecutor(max_workers=1) as pool:
                    fut = pool.submit(fn)
                    return fut.result(timeout=timeout_s)
            return fn()
        except (Exception, FuturesTimeoutError) as exc:
            last_exc = exc
            if attempt >= max_retries:
                raise
            time.sleep(base_delay_s * (2**attempt))
            attempt += 1
    assert last_exc is not None
    raise last_exc
