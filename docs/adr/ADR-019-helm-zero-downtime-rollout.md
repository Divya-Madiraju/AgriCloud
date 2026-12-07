# ADR-019: Helm Chart RollingUpdate and Readiness Probe Gates

- **Status**: Accepted
- **Context**: AgriCloud multi-tenant precision agriculture platform

## Decision

Standardize helm chart rollingupdate and readiness probe gates across backend services, data pipelines, and operational tooling.

## Consequences

- Improves deterministic behavior and observability in production.
- Keeps unit and integration tests aligned with CI contracts.
