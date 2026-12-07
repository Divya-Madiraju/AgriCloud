"""Topological DAG Execution Engine with Retries, Upstream Failure Guards & Recovery."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Set


class DagValidationError(ValueError):
    """Raised when a workflow DAG contains missing dependencies or cycles."""


@dataclass
class TaskNode:
    task_id: str
    callable_fn: Callable[[Dict[str, Any]], Dict[str, Any]]
    upstream_ids: List[str] = field(default_factory=list)
    retries: int = 1


@dataclass
class TaskExecutionResult:
    task_id: str
    status: str  # success | failed | upstream_failed
    attempts: int
    duration_ms: float
    output: Dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class WorkflowDag:
    """Directed Acyclic Graph pipeline with topological execution and recovery."""

    def __init__(self, dag_id: str, schedule: str = "@daily") -> None:
        self.dag_id = dag_id
        self.schedule = schedule
        self.nodes: Dict[str, TaskNode] = {}

    def add_task(
        self,
        task_id: str,
        callable_fn: Callable[[Dict[str, Any]], Dict[str, Any]],
        upstream_ids: List[str] | None = None,
        retries: int = 1,
    ) -> None:
        self.nodes[task_id] = TaskNode(
            task_id=task_id,
            callable_fn=callable_fn,
            upstream_ids=list(upstream_ids or []),
            retries=max(0, retries),
        )

    def topological_order(self) -> List[str]:
        """Validate DAG acyclicity via Kahn's algorithm and return execution order."""
        in_degree: Dict[str, int] = {tid: 0 for tid in self.nodes}
        children: Dict[str, Set[str]] = defaultdict(set)

        for tid, node in self.nodes.items():
            for up in node.upstream_ids:
                if up not in self.nodes:
                    raise DagValidationError(f"Task '{tid}' references unknown upstream '{up}'")
                if tid not in children[up]:
                    children[up].add(tid)
                    in_degree[tid] += 1

        queue: deque[str] = deque(sorted(tid for tid, deg in in_degree.items() if deg == 0))
        order: List[str] = []
        while queue:
            curr = queue.popleft()
            order.append(curr)
            for nxt in sorted(children[curr]):
                in_degree[nxt] -= 1
                if in_degree[nxt] == 0:
                    queue.append(nxt)

        if len(order) != len(self.nodes):
            raise DagValidationError(f"Cycle detected in DAG '{self.dag_id}'")
        return order

    def execute(self, context: Dict[str, Any] | None = None) -> Dict[str, Any]:
        """Run all tasks in topological order with retry & upstream failure handling."""
        order = self.topological_order()
        shared_ctx: Dict[str, Any] = dict(context or {})
        results: Dict[str, TaskExecutionResult] = {}
        started_at = datetime.now(timezone.utc).isoformat()
        overall_status = "succeeded"

        for tid in order:
            node = self.nodes[tid]
            failed_upstreams = [u for u in node.upstream_ids if results[u].status != "success"]
            if failed_upstreams:
                overall_status = "failed"
                results[tid] = TaskExecutionResult(
                    task_id=tid,
                    status="upstream_failed",
                    attempts=0,
                    duration_ms=0.0,
                    error=f"Blocked by failed upstream tasks: {failed_upstreams}",
                )
                continue

            t0 = time.perf_counter()
            attempts = 0
            last_err: str | None = None
            task_out: Dict[str, Any] = {}
            succeeded = False

            while attempts <= node.retries:
                attempts += 1
                try:
                    task_out = node.callable_fn(shared_ctx) or {}
                    shared_ctx[tid] = task_out
                    succeeded = True
                    break
                except Exception as exc:
                    last_err = str(exc)

            elapsed = round((time.perf_counter() - t0) * 1000.0, 2)
            if succeeded:
                results[tid] = TaskExecutionResult(
                    task_id=tid,
                    status="success",
                    attempts=attempts,
                    duration_ms=elapsed,
                    output=task_out,
                )
            else:
                overall_status = "failed"
                results[tid] = TaskExecutionResult(
                    task_id=tid,
                    status="failed",
                    attempts=attempts,
                    duration_ms=elapsed,
                    error=last_err,
                )

        return {
            "dag_id": self.dag_id,
            "schedule": self.schedule,
            "status": overall_status,
            "started_at": started_at,
            "completed_at": datetime.now(timezone.utc).isoformat(),
            "execution_order": order,
            "tasks": {
                tid: {
                    "status": r.status,
                    "attempts": r.attempts,
                    "duration_ms": r.duration_ms,
                    "output": r.output,
                    "error": r.error,
                }
                for tid, r in results.items()
            },
        }
