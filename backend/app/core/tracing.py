"""Distributed W3C Traceparent Propagation & Thread-Safe Span Telemetry Recorder."""

from __future__ import annotations

import contextvars
import threading
import time
from collections import deque
from contextlib import contextmanager
from typing import Any, Deque, Dict, Generator, List, Optional
from uuid import uuid4

trace_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("trace_id", default="-")
span_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("span_id", default="-")


def _new_trace_id() -> str:
    return uuid4().hex


def _new_span_id() -> str:
    return uuid4().hex[:16]


def parse_traceparent(header: Optional[str]) -> tuple[str, Optional[str]]:
    """Parse W3C traceparent `00-<32hex>-<16hex>-<2hex>` or generate a fresh trace ID."""
    if header:
        parts = header.strip().split("-")
        if len(parts) == 4 and len(parts[1]) == 32 and len(parts[2]) == 16:
            return parts[1], parts[2]
    return _new_trace_id(), None


class SpanRecorder:
    """In-memory ring buffer capturing recent request/service spans and p95 latency."""

    def __init__(self, maxlen: int = 200) -> None:
        self._spans: Deque[Dict[str, Any]] = deque(maxlen=maxlen)
        self._lock = threading.Lock()

    def clear(self) -> None:
        with self._lock:
            self._spans.clear()

    @contextmanager
    def start_span(
        self,
        name: str,
        trace_id: Optional[str] = None,
        parent_span_id: Optional[str] = None,
        attributes: Optional[Dict[str, Any]] = None,
    ) -> Generator[Dict[str, Any], None, None]:
        tid = trace_id or trace_id_ctx.get()
        if not tid or tid == "-":
            tid = _new_trace_id()
        sid = _new_span_id()
        t_tok = trace_id_ctx.set(tid)
        s_tok = span_id_ctx.set(sid)
        t0 = time.perf_counter()
        span_rec: Dict[str, Any] = {
            "trace_id": tid,
            "span_id": sid,
            "parent_span_id": parent_span_id,
            "operation": name,
            "attributes": dict(attributes or {}),
            "status": "ok",
            "duration_ms": 0.0,
        }
        try:
            yield span_rec
        except Exception as exc:
            span_rec["status"] = f"error:{type(exc).__name__}"
            raise
        finally:
            span_rec["duration_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
            with self._lock:
                self._spans.append(span_rec)
            span_id_ctx.reset(s_tok)
            trace_id_ctx.reset(t_tok)

    def summary(self, limit: int = 15) -> Dict[str, Any]:
        with self._lock:
            items: List[Dict[str, Any]] = list(self._spans)
        durations = sorted(s["duration_ms"] for s in items)
        p95 = durations[int(0.95 * (len(durations) - 1))] if durations else 0.0
        avg = round(sum(durations) / len(durations), 2) if durations else 0.0
        return {
            "recorded_spans": len(items),
            "avg_latency_ms": avg,
            "p95_latency_ms": p95,
            "recent_spans": items[-limit:][::-1],
        }


GLOBAL_TRACER = SpanRecorder()
