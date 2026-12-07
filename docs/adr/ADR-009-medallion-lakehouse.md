# ADR-009: Bronze-Silver-Gold Medallion Partitioning Strategy

- **Status**: Accepted
- **Context**: AgriCloud multi-tenant precision agriculture platform

## Decision

Standardize bronze-silver-gold medallion partitioning strategy across backend services, data pipelines, and operational tooling.

## Consequences

- Improves deterministic behavior and observability in production.
- Keeps unit and integration tests aligned with CI contracts.
