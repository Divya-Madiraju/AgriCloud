"""Background Job Orchestrator with Idempotency, Exponential Retries, Dead-Letter Queue, Backpressure & Parallel Scaling."""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List
from uuid import uuid4


class QueueBackpressureError(RuntimeError):
    """Raised when worker queue saturation exceeds configured max_queue_depth."""


@dataclass
class JobRecord:
    job_id: str
    task_name: str
    tenant_id: str
    status: str = "queued"
    payload: Dict[str, Any] = field(default_factory=dict)
    idempotency_key: str | None = None
    result: Dict[str, Any] | None = None
    error: str | None = None
    retries: int = 0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: str | None = None


class BackgroundTaskRegistry:
    """Manages registered background tasks, idempotency, retries, DLQ, backpressure, and parallel worker scaling."""

    def __init__(self, max_queue_depth: int = 200) -> None:
        self._handlers: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {}
        self._jobs: Dict[str, JobRecord] = {}
        self._idempotency_index: Dict[str, str] = {}
        self._dlq: List[JobRecord] = []
        self._active_count = 0
        self.max_queue_depth = max_queue_depth
        self._lock = threading.Lock()

    def register(self, task_name: str, handler: Callable[[Dict[str, Any]], Dict[str, Any]]) -> None:
        self._handlers[task_name] = handler

    def list_task_names(self) -> List[str]:
        return sorted(self._handlers.keys())

    def dispatch(
        self,
        task_name: str,
        tenant_id: str,
        payload: Dict[str, Any],
        max_retries: int = 2,
        idempotency_key: str | None = None,
        retry_backoff_s: float = 0.01,
    ) -> JobRecord:
        if task_name not in self._handlers:
            raise KeyError(f"Unknown background task '{task_name}'")

        with self._lock:
            if idempotency_key:
                idem_ref = f"{tenant_id}:{task_name}:{idempotency_key}"
                existing_id = self._idempotency_index.get(idem_ref)
                if existing_id and existing_id in self._jobs:
                    return self._jobs[existing_id]
            if self._active_count >= self.max_queue_depth:
                raise QueueBackpressureError(
                    f"Worker queue saturated ({self._active_count}/{self.max_queue_depth} active jobs)"
                )

            job = JobRecord(
                job_id=str(uuid4()),
                task_name=task_name,
                tenant_id=tenant_id,
                payload=payload,
                idempotency_key=idempotency_key,
            )
            self._jobs[job.job_id] = job
            if idempotency_key:
                self._idempotency_index[f"{tenant_id}:{task_name}:{idempotency_key}"] = job.job_id
            self._active_count += 1

        handler = self._handlers[task_name]
        attempt = 0
        try:
            while attempt <= max_retries:
                try:
                    job.status = "running"
                    job.result = handler(payload)
                    job.status = "succeeded"
                    job.completed_at = datetime.now(timezone.utc).isoformat()
                    return job
                except Exception as exc:
                    attempt += 1
                    job.retries = attempt
                    job.error = str(exc)
                    if attempt > max_retries:
                        job.status = "failed"
                        job.completed_at = datetime.now(timezone.utc).isoformat()
                        with self._lock:
                            self._dlq.append(job)
                        return job
                    time.sleep(retry_backoff_s * (2 ** (attempt - 1)))
        finally:
            with self._lock:
                self._active_count = max(0, self._active_count - 1)
        return job

    def dispatch_parallel_batch(
        self,
        task_name: str,
        tenant_id: str,
        payloads: List[Dict[str, Any]],
        max_workers: int = 4,
    ) -> List[JobRecord]:
        """Execute a batch of background tasks horizontally across a worker pool."""
        if not payloads:
            return []
        workers = max(1, min(max_workers, len(payloads)))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(self.dispatch, task_name, tenant_id, p) for p in payloads]
            return [f.result() for f in futs]

    def get_job(self, job_id: str, tenant_id: str) -> JobRecord | None:
        job = self._jobs.get(job_id)
        if not job or job.tenant_id != tenant_id:
            return None
        return job

    def list_jobs(self, tenant_id: str) -> List[JobRecord]:
        return [j for j in self._jobs.values() if j.tenant_id == tenant_id]

    def get_dlq(self, tenant_id: str) -> List[JobRecord]:
        with self._lock:
            return [j for j in self._dlq if j.tenant_id == tenant_id]

    def get_queue_stats(self) -> Dict[str, Any]:
        with self._lock:
            jobs = list(self._jobs.values())
            return {
                "active_jobs": self._active_count,
                "max_queue_depth": self.max_queue_depth,
                "total_jobs": len(jobs),
                "succeeded": sum(1 for j in jobs if j.status == "succeeded"),
                "failed": sum(1 for j in jobs if j.status == "failed"),
                "dlq_depth": len(self._dlq),
                "registered_tasks": sorted(self._handlers.keys()),
            }


TASK_REGISTRY = BackgroundTaskRegistry()


def _recompute_ndvi_batch(payload: Dict[str, Any]) -> Dict[str, Any]:
    from ml.pipelines.satellite_iot import compute_vegetation_indices

    red = float(payload.get("red_band", 0.08))
    nir = float(payload.get("nir_band", 0.48))
    blue = float(payload.get("blue_band", 0.05))
    swir = float(payload.get("swir_band", 0.22))
    return compute_vegetation_indices(red=red, nir=nir, blue=blue, swir=swir)


def _run_drift_audit(payload: Dict[str, Any]) -> Dict[str, Any]:
    from ml.mlops.drift import detect_feature_drift

    ref = [float(x) for x in payload.get("reference", [10, 11, 12, 13, 14])]
    cur = [float(x) for x in payload.get("current", [10, 11, 12, 13, 14])]
    return detect_feature_drift(ref, cur)


TASK_REGISTRY.register("satellite.recompute_ndvi", _recompute_ndvi_batch)
TASK_REGISTRY.register("mlops.drift_audit", _run_drift_audit)
