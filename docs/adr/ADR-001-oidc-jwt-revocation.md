# ADR-001: OIDC Token Verification and JTI Revocation Cache

- **Status**: Accepted
- **Context**: AgriCloud multi-tenant precision agriculture platform

## Decision

Standardize oidc token verification and jti revocation cache across backend services, data pipelines, and operational tooling.

## Consequences

- Improves deterministic behavior and observability in production.
- Keeps unit and integration tests aligned with CI contracts.
