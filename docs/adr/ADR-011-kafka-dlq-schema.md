# ADR-011: Kafka Ingestion Dead-Letter Queue Envelope Contract

- **Status**: Accepted
- **Context**: AgriCloud multi-tenant precision agriculture platform

## Decision

Standardize kafka ingestion dead-letter queue envelope contract across backend services, data pipelines, and operational tooling.

## Consequences

- Improves deterministic behavior and observability in production.
- Keeps unit and integration tests aligned with CI contracts.
