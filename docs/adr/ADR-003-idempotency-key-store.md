# ADR-003: Idempotency-Key Deduplication for Mutating Endpoints

- **Status**: Accepted
- **Context**: AgriCloud multi-tenant precision agriculture platform

## Decision

Standardize idempotency-key deduplication for mutating endpoints across backend services, data pipelines, and operational tooling.

## Consequences

- Improves deterministic behavior and observability in production.
- Keeps unit and integration tests aligned with CI contracts.
