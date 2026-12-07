"""Prometheus observability metrics for API latency, ML inference, and IoT ingestion."""

from __future__ import annotations

from prometheus_client import Counter, Histogram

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
