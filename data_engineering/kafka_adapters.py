"""Kafka streaming adapter and Airflow-compatible DAG definitions."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Deque, Dict, List


@dataclass
class StreamMessage:
    topic: str
    key: str
    payload: Dict[str, Any]
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class LocalKafkaBus:
    """Thread-safe local Kafka-compatible topic bus for dev/test when broker is offline."""

    def __init__(self, maxlen: int = 2000) -> None:
        self._topics: Dict[str, Deque[StreamMessage]] = {}
        self._maxlen = maxlen

    def publish(self, topic: str, key: str, payload: Dict[str, Any]) -> StreamMessage:
        msg = StreamMessage(topic=topic, key=key, payload=payload)
        q = self._topics.setdefault(topic, deque(maxlen=self._maxlen))
        q.append(msg)
        return msg

    def consume(self, topic: str, limit: int = 50) -> List[Dict[str, Any]]:
        q = self._topics.get(topic, deque())
        items = list(q)[-limit:]
        return [{"topic": m.topic, "key": m.key, "payload": m.payload, "timestamp": m.timestamp} for m in items]


STREAM_BUS = LocalKafkaBus()

AIRFLOW_DAG_REGISTRY = [
    {
        "dag_id": "agricloud_daily_satellite_ndvi_etl",
        "schedule": "0 3 * * *",
        "tasks": ["fetch_sentinel_scenes", "compute_ndvi_evi", "detect_crop_stress", "update_field_metrics"],
    },
    {
        "dag_id": "agricloud_hourly_weather_and_iot_aggregation",
        "schedule": "0 * * * *",
        "tasks": ["ingest_open_meteo", "validate_iot_stream", "compute_et0_schedules", "emit_alerts"],
    },
    {
        "dag_id": "agricloud_weekly_ml_drift_and_retrain",
        "schedule": "0 2 * * 0",
        "tasks": ["compute_psi_ks_drift", "retrain_if_drifted", "evaluate_holdout", "promote_model_registry"],
    },
]
