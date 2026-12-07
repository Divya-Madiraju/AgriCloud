# Runbook: Medallion Lakehouse Schema Skew Quarantine

- **Primary Component**: `data_engineering/lake/medallion_lake.py`
- **Severity**: SEV-2 / Operational

## Triage Steps

1. Inspect Prometheus metrics and structured JSON logs with `request_id` / `traceparent`.
2. Verify configuration, dependency health (`/readyz`), and queue backpressure.
3. Apply documented mitigation and confirm recovery via `/metrics`.
