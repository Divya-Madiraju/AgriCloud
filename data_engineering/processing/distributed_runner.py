"""Chunked Multi-Worker Distributed Data Processing Engine."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, List


def chunk_records(records: List[Dict[str, Any]], num_partitions: int) -> List[List[Dict[str, Any]]]:
    """Partition records evenly into balanced shards for parallel worker execution."""
    if not records:
        return []
    k = max(1, min(num_partitions, len(records)))
    buckets: List[List[Dict[str, Any]]] = [[] for _ in range(k)]
    for idx, rec in enumerate(records):
        buckets[idx % k].append(rec)
    return [b for b in buckets if b]


def distributed_map_reduce(
    records: List[Dict[str, Any]],
    map_fn: Callable[[List[Dict[str, Any]]], Dict[str, Any]],
    reduce_fn: Callable[[List[Dict[str, Any]]], Dict[str, Any]],
    num_workers: int = 4,
) -> Dict[str, Any]:
    """Execute a partitioned map phase across a worker pool and deterministically reduce outputs."""
    shards = chunk_records(records, num_partitions=num_workers)
    if not shards:
        return {"partitions_processed": 0, "record_count": 0, "result": reduce_fn([])}

    with ThreadPoolExecutor(max_workers=len(shards)) as pool:
        partials = list(pool.map(map_fn, shards))

    reduced = reduce_fn(partials)
    return {
        "partitions_processed": len(shards),
        "record_count": len(records),
        "result": reduced,
    }


def distributed_sensor_aggregation(records: List[Dict[str, Any]], num_workers: int = 4) -> Dict[str, Any]:
    """Aggregate large sensor telemetry batches in parallel across partitioned workers."""

    def _map_shard(shard: List[Dict[str, Any]]) -> Dict[str, Any]:
        sums: Dict[str, float] = {}
        counts: Dict[str, int] = {}
        mins: Dict[str, float] = {}
        maxs: Dict[str, float] = {}
        anomalies = 0
        for row in shard:
            m = str(row.get("metric_name", "unknown"))
            v = float(row.get("metric_value", 0.0))
            sums[m] = sums.get(m, 0.0) + v
            counts[m] = counts.get(m, 0) + 1
            mins[m] = v if m not in mins else min(mins[m], v)
            maxs[m] = v if m not in maxs else max(maxs[m], v)
            if row.get("is_anomaly"):
                anomalies += 1
        return {"sums": sums, "counts": counts, "mins": mins, "maxs": maxs, "anomalies": anomalies}

    def _reduce_partials(partials: List[Dict[str, Any]]) -> Dict[str, Any]:
        if not partials:
            return {"metrics": {}, "anomalies": 0}
        tot_sum: Dict[str, float] = {}
        tot_cnt: Dict[str, int] = {}
        tot_min: Dict[str, float] = {}
        tot_max: Dict[str, float] = {}
        tot_anom = 0

        for part in partials:
            tot_anom += int(part["anomalies"])
            for m, cnt in part["counts"].items():
                tot_sum[m] = tot_sum.get(m, 0.0) + part["sums"][m]
                tot_cnt[m] = tot_cnt.get(m, 0) + cnt
                tot_min[m] = part["mins"][m] if m not in tot_min else min(tot_min[m], part["mins"][m])
                tot_max[m] = part["maxs"][m] if m not in tot_max else max(tot_max[m], part["maxs"][m])

        metrics = {
            m: {
                "count": tot_cnt[m],
                "min": round(tot_min[m], 3),
                "max": round(tot_max[m], 3),
                "mean": round(tot_sum[m] / tot_cnt[m], 3),
            }
            for m in sorted(tot_cnt.keys())
        }
        return {"metrics": metrics, "anomalies": tot_anom}

    return distributed_map_reduce(records, _map_shard, _reduce_partials, num_workers=num_workers)
