# ADR-012: Idempotent Airflow DAG Execution and Watermarking

- **Status**: Accepted
- **Context**: AgriCloud multi-tenant precision agriculture platform

## Decision

Standardize idempotent airflow dag execution and watermarking across backend services, data pipelines, and operational tooling.

## Consequences

- Improves deterministic behavior and observability in production.
- Keeps unit and integration tests aligned with CI contracts.
