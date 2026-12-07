# ADR-007: Cache-Aside TTLs and Tenant-Scoped Invalidation

- **Status**: Accepted
- **Context**: AgriCloud multi-tenant precision agriculture platform

## Decision

Standardize cache-aside ttls and tenant-scoped invalidation across backend services, data pipelines, and operational tooling.

## Consequences

- Improves deterministic behavior and observability in production.
- Keeps unit and integration tests aligned with CI contracts.
