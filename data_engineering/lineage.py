"""Data Lineage DAG Graph Builder with Cycle Guard & Impact Analysis."""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Dict, Iterable, List, Set, Tuple


class LineageCycleError(ValueError):
    """Raised when adding a lineage edge would create a cyclic dependency."""


class LineageGraph:
    """In-memory directed acyclic graph for dataset provenance and impact tracing."""

    def __init__(self, edges: Iterable[Tuple[str, str]] = ()) -> None:
        self._forward: Dict[str, Set[str]] = defaultdict(set)
        self._reverse: Dict[str, Set[str]] = defaultdict(set)
        for src, dst in edges:
            self.add_edge(src, dst)

    def add_edge(self, source_id: str, target_id: str) -> None:
        if source_id == target_id:
            raise LineageCycleError(f"Self-loop lineage edge rejected for '{source_id}'")
        if source_id in self.get_downstream(target_id):
            raise LineageCycleError(f"Edge '{source_id}' -> '{target_id}' would create a cycle")
        self._forward[source_id].add(target_id)
        self._reverse[target_id].add(source_id)

    def get_downstream(self, node_id: str) -> List[str]:
        return self._bfs(self._forward, node_id)

    def get_upstream(self, node_id: str) -> List[str]:
        return self._bfs(self._reverse, node_id)

    @staticmethod
    def _bfs(adj: Dict[str, Set[str]], start: str) -> List[str]:
        visited: List[str] = []
        seen: Set[str] = {start}
        queue: deque[str] = deque([start])
        while queue:
            curr = queue.popleft()
            for nxt in sorted(adj.get(curr, set())):
                if nxt not in seen:
                    seen.add(nxt)
                    visited.append(nxt)
                    queue.append(nxt)
        return visited
