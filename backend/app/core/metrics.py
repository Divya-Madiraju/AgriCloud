"""Prometheus observability metrics for API latency, DB, cache, workers, Kafka, ML inference, and IoT."""

from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram

HTTP_REQUESTS_TOTAL = Counter(
    "agricloud_http_requests_total",
    "Total HTTP requests handled by AgriCloud API",
    ["method", "path", "status"],
)

HTTP_REQUEST_LATENCY_SECONDS = Histogram(
    "agricloud_http_request_latency_seconds",
    "HTTP request latency distribution in seconds",
    ["method", "path"],
)

ML_INFERENCE_TOTAL = Counter(
    "agricloud_ml_inference_total",
    "Total ML model inference calls",
    ["model_name", "status"],
)

IOT_READINGS_INGESTED_TOTAL = Counter(
    "agricloud_iot_readings_ingested_total",
    "Total IoT telemetry readings ingested",
    ["sensor_type"],
)

DB_QUERY_LATENCY_SECONDS = Histogram(
    "agricloud_db_query_latency_seconds",
    "Database operation latency distribution in seconds",
    ["operation"],
)

CACHE_EVENTS_TOTAL = Counter(
    "agricloud_cache_events_total",
    "Cache lookups by result (hit or miss)",
    ["result"],
)

WORKER_QUEUE_DEPTH = Gauge(
    "agricloud_worker_queue_depth",
    "Current background worker queue active/DLQ depth",
    ["state"],
)

KAFKA_CONSUMER_LAG = Gauge(
    "agricloud_kafka_consumer_lag",
    "Observed Kafka/stream consumer group lag",
    ["topic", "consumer_group"],
)
