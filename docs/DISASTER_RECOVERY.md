# AgriCloud Backup, Restore & Disaster Recovery Runbook (Phase 8)

## 1. Recovery Objectives
- **RPO (Recovery Point Objective)**: `<= 15 minutes` via continuous WAL archiving & Kafka/Data Lake partition sync.
- **RTO (Recovery Time Objective)**: `<= 30 minutes` via automated Helm/K8s stateless API rollout (`agricloud-backend-hpa`) and PostgreSQL snapshot restore.

## 2. Automated Integrity Verification
- Live runtime probe: `GET /health/ready` checks PostgreSQL/SQLite connectivity, cache availability, and worker backpressure bounds.
- Security & Backup Verification API: `POST /api/v1/admin/resilience/backup-verify` checks live DB connectivity, verifies SHA-256 digests of every tenant `DataLakePartition` gzipped object and `MLExperimentRun` serialized model artifact on disk, and records an immutable `AuditLog`.

## 3. PostgreSQL + PostGIS Backup & Restore
- **Logical Backup**: `pg_dump -Fc -U agricloud agricloud > backups/agricloud_$(date +%F_%H%M).dump`
- **Restore**: `pg_restore -c -U agricloud -d agricloud backups/agricloud_<timestamp>.dump`
- **Alembic Verification**: `alembic -c backend/alembic.ini upgrade head`
