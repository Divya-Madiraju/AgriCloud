# ADR-018: Kubernetes HPA Scaling on Request Latency and Queue Depth

- **Status**: Accepted
- **Context**: AgriCloud multi-tenant precision agriculture platform

## Decision

Standardize kubernetes hpa scaling on request latency and queue depth across backend services, data pipelines, and operational tooling.

## Consequences

- Improves deterministic behavior and observability in production.
- Keeps unit and integration tests aligned with CI contracts.
