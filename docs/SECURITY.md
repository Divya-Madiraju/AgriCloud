# Security Architecture & Verification

## Implemented Controls
1. **Password Hashing**: `bcrypt` with 12-round per-password salt and SHA-256 pre-normalization (`backend/app/core/security.py`).
2. **JWT & Refresh Token Rotation**: Short-lived access tokens (`HS256`) paired with server-tracked refresh tokens (`refresh_tokens` table storing SHA-256 token digests and `family_id`). Reusing a revoked refresh token triggers automatic family-wide revocation.
3. **RBAC & Tenant Isolation**: 8 system roles (`admin`, `farmer`, `agronomist`, `researcher`, `supplier`, `business`, `gov_official`, `analyst`) enforced via `require_roles(...)` and tenant-scoped queries.
4. **Input & Upload Sanitization**: Path-traversal stripping (`sanitize_filename`), upload byte-size cap (`10 MB`), and Pillow image decoding verification prior to PyTorch inference.
5. **Security Headers & Rate Limiting**: Sliding-window per-IP rate limiter (`RateLimitMiddleware`) attaching `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `X-XSS-Protection`, `Referrer-Policy`, and auth `Cache-Control: no-store`.
6. **Immutable Audit Trail**: `audit_logs` records registrations, logins, role changes, farm/field creation, and administrative actions.

## Verification
- Verified in `tests/test_auth_security.py` and `tests/test_security_and_ratelimit.py`.
