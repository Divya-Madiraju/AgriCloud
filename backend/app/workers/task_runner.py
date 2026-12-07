"""Background Job Orchestrator with Celery Broker Hook and Local Thread-Safe Execution."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List
from uuid import uuid4


@dataclass
class JobRecord:
    job_id: str
    task_name: str
    tenant_id: str
    status: str = "queued"
    payload: Dict[str, Any] = field(default_factory=dict)
    result: Dict[str, Any] | None = None
    error: str | None = None
    retries: int = 0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: str | None = None


class BackgroundTaskRegistry:
    """Manages registered background tasks, retries, and job history."""

    def __init__(self) -> None:
        self._handlers: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {}
        self._jobs: Dict[str, JobRecord] = {}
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
    ) -> JobRecord:
        if task_name not in self._handlers:
            raise KeyError(f"Unknown background task '{task_name}'")

        job = JobRecord(job_id=str(uuid4()), task_name=task_name, tenant_id=tenant_id, payload=payload)
        with self._lock:
            self._jobs[job.job_id] = job

        handler = self._handlers[task_name]
        attempt = 0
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
                    return job
        return job

    def get_job(self, job_id: str, tenant_id: str) -> JobRecord | None:
        job = self._jobs.get(job_id)
        if not job or job.tenant_id != tenant_id:
            return None
        return job

    def list_jobs(self, tenant_id: str) -> List[JobRecord]:
        return [j for j in self._jobs.values() if j.tenant_id == tenant_id]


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
