"""Partitioned Kafka-Compatible Stream Engine with Persistent WAL, Offsets, Lag & DLQ."""

from __future__ import annotations

import hashlib
import json
import os
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


@dataclass
class PartitionedRecord:
    topic: str
    partition: int
    offset: int
    key: str
    value: Dict[str, Any]
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class PartitionedStreamBroker:
    """Disk-backed partitioned stream engine with consumer-group offsets, lag, and DLQ routing.

    Uses confluent_kafka Producer when `KAFKA_BOOTSTRAP_SERVERS` is configured and the
    driver is installed; always maintains deterministic local WAL/offset persistence for
    reproducible testing, replay, and local single-node deployments.
    """

    def __init__(self, storage_dir: str | Path = "./data/streams", default_partitions: int = 4) -> None:
        self.storage_dir = Path(storage_dir)
        self.default_partitions = max(1, default_partitions)
        self._lock = threading.Lock()
        self._topics: Dict[str, int] = {}
        self._kafka_producer = self._maybe_init_kafka_producer()

    @staticmethod
    def _maybe_init_kafka_producer():
        bootstrap = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "").strip()
        if not bootstrap:
            return None
        try:
            from confluent_kafka import Producer  # type: ignore

            return Producer({"bootstrap.servers": bootstrap})
        except Exception:
            return None

    def _topic_dir(self, topic: str) -> Path:
        safe = "".join(ch if ch.isalnum() or ch in {".", "-", "_"} else "_" for ch in topic)
        d = self.storage_dir / safe
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _partition_file(self, topic: str, partition: int) -> Path:
        return self._topic_dir(topic) / f"part-{partition}.jsonl"

    def _offset_file(self, topic: str, consumer_group: str) -> Path:
        safe_grp = "".join(ch if ch.isalnum() or ch in {".", "-", "_"} else "_" for ch in consumer_group)
        return self._topic_dir(topic) / f"offsets-{safe_grp}.json"

    def ensure_topic(self, topic: str, num_partitions: Optional[int] = None) -> int:
        parts = num_partitions or self._topics.get(topic, self.default_partitions)
        self._topics[topic] = parts
        self._topic_dir(topic)
        return parts

    def _route_partition(self, key: str, num_partitions: int) -> int:
        digest = hashlib.sha256(key.encode("utf-8")).digest()
        return int.from_bytes(digest[:4], "big") % num_partitions

    def produce(self, topic: str, key: str, value: Dict[str, Any]) -> PartitionedRecord:
        """Append a record to its deterministic hash partition and flush to WAL."""
        with self._lock:
            n_parts = self.ensure_topic(topic)
            part = self._route_partition(key, n_parts)
            pfile = self._partition_file(topic, part)

            offset = 0
            if pfile.exists():
                with pfile.open("r", encoding="utf-8") as fh:
                    for _ in fh:
                        offset += 1

            record = PartitionedRecord(topic=topic, partition=part, offset=offset, key=key, value=value)
            line = json.dumps(
                {
                    "topic": record.topic,
                    "partition": record.partition,
                    "offset": record.offset,
                    "key": record.key,
                    "value": record.value,
                    "timestamp": record.timestamp,
                },
                sort_keys=True,
            )
            with pfile.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")

            if self._kafka_producer is not None:
                try:
                    self._kafka_producer.produce(topic, key=key.encode("utf-8"), value=line.encode("utf-8"))
                    self._kafka_producer.poll(0)
                except Exception:
                    pass

            return record

    def _read_offsets(self, topic: str, consumer_group: str) -> Dict[str, int]:
        ofile = self._offset_file(topic, consumer_group)
        if not ofile.exists():
            return {}
        return json.loads(ofile.read_text(encoding="utf-8"))

    def _write_offsets(self, topic: str, consumer_group: str, offsets: Dict[str, int]) -> None:
        ofile = self._offset_file(topic, consumer_group)
        ofile.write_text(json.dumps(offsets, indent=2), encoding="utf-8")

    def consume_group(
        self,
        topic: str,
        consumer_group: str = "agricloud-default",
        max_records: int = 100,
        commit: bool = True,
        processor: Optional[Callable[[PartitionedRecord], None]] = None,
    ) -> Dict[str, Any]:
        """Consume uncommitted records for a consumer group with optional DLQ on processor failure."""
        with self._lock:
            n_parts = self.ensure_topic(topic)
            committed = self._read_offsets(topic, consumer_group)
            records: List[Dict[str, Any]] = []
            dlq_routed = 0

            for part in range(n_parts):
                pfile = self._partition_file(topic, part)
                if not pfile.exists():
                    continue
                next_offset = int(committed.get(str(part), 0))
                with pfile.open("r", encoding="utf-8") as fh:
                    for raw_line in fh:
                        if len(records) >= max_records:
                            break
                        data = json.loads(raw_line)
                        if data["offset"] < next_offset:
                            continue
                        rec = PartitionedRecord(
                            topic=data["topic"],
                            partition=data["partition"],
                            offset=data["offset"],
                            key=data["key"],
                            value=data["value"],
                            timestamp=data["timestamp"],
                        )
                        if processor is not None:
                            try:
                                processor(rec)
                            except Exception as exc:
                                dlq_routed += 1
                                self._append_dlq(topic, rec, str(exc))
                        records.append(data)
                        committed[str(part)] = rec.offset + 1

            if commit and records:
                self._write_offsets(topic, consumer_group, committed)

            return {
                "topic": topic,
                "consumer_group": consumer_group,
                "consumed_count": len(records),
                "dlq_routed": dlq_routed,
                "records": records,
            }

    def _append_dlq(self, topic: str, rec: PartitionedRecord, error: str) -> None:
        dlq_file = self._partition_file(f"{topic}.dlq", 0)
        entry = {
            "source_topic": topic,
            "source_partition": rec.partition,
            "source_offset": rec.offset,
            "key": rec.key,
            "value": rec.value,
            "error": error,
            "failed_at": datetime.now(timezone.utc).isoformat(),
        }
        with dlq_file.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")

    def get_topic_metrics(self, topic: str, consumer_group: str = "agricloud-default") -> Dict[str, Any]:
        """Compute high-watermark offsets, committed offsets, consumer lag, and DLQ count."""
        with self._lock:
            n_parts = self.ensure_topic(topic)
            committed = self._read_offsets(topic, consumer_group)
            total_messages = 0
            total_lag = 0
            partition_stats = []

            for part in range(n_parts):
                pfile = self._partition_file(topic, part)
                hwm = 0
                if pfile.exists():
                    with pfile.open("r", encoding="utf-8") as fh:
                        for _ in fh:
                            hwm += 1
                comm = int(committed.get(str(part), 0))
                lag = max(0, hwm - comm)
                total_messages += hwm
                total_lag += lag
                partition_stats.append({"partition": part, "high_watermark": hwm, "committed_offset": comm, "lag": lag})

            dlq_file = self._partition_file(f"{topic}.dlq", 0)
            dlq_count = 0
            if dlq_file.exists():
                with dlq_file.open("r", encoding="utf-8") as fh:
                    for _ in fh:
                        dlq_count += 1

            return {
                "topic": topic,
                "partitions": n_parts,
                "total_messages": total_messages,
                "total_lag": total_lag,
                "dlq_messages": dlq_count,
                "partition_stats": partition_stats,
            }


def compute_windowed_iot_aggregates(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute per-metric streaming summary (count, min, max, mean, anomaly_rate)."""
    if not records:
        return {"record_count": 0, "metrics": {}}
    grouped: Dict[str, List[float]] = {}
    anomalies: Dict[str, int] = {}

    for rec in records:
        val_obj = rec.get("value", rec)
        metric = str(val_obj.get("metric_name") or val_obj.get("metric") or "unknown")
        raw_val = val_obj.get("metric_value", val_obj.get("value"))
        if raw_val is None:
            continue
        grouped.setdefault(metric, []).append(float(raw_val))
        if val_obj.get("is_anomaly") or val_obj.get("anomaly"):
            anomalies[metric] = anomalies.get(metric, 0) + 1

    summary: Dict[str, Any] = {}
    for metric, vals in grouped.items():
        n = len(vals)
        anom = anomalies.get(metric, 0)
        summary[metric] = {
            "count": n,
            "min": round(min(vals), 3),
            "max": round(max(vals), 3),
            "mean": round(sum(vals) / n, 3),
            "anomaly_count": anom,
            "anomaly_rate": round(anom / n, 4),
        }
    return {"record_count": len(records), "metrics": summary}


GLOBAL_STREAM_BROKER = PartitionedStreamBroker()
