"""Bronze / Silver / Gold Medallion Data Lake with Gzip Partitioning, Checksums & Versioning."""

from __future__ import annotations

import gzip
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.app.db.models.platform import DataLineageEdge, DatasetRecord
from backend.app.db.models.warehouse import DataLakePartition
from data_engineering.quality.expectations import run_and_persist_quality_check
from data_engineering.validation import validate_tabular_records


class MedallionDataLake:
    """Partitioned object-storage data lake (Bronze raw, Silver curated, Gold aggregated)."""

    def __init__(self, root_dir: str | Path = "./data/lake") -> None:
        self.root_dir = Path(root_dir)

    def _write_gzip_partition(
        self,
        tenant_id: str,
        zone: str,
        domain: str,
        version: str,
        records: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        part_key = f"year={now.year:04d}/month={now.month:02d}/day={now.day:02d}"
        payload_text = "\n".join(json.dumps(r, sort_keys=True, default=str) for r in records)
        payload_bytes = payload_text.encode("utf-8")
        checksum = hashlib.sha256(payload_bytes).hexdigest()

        rel_dir = Path(zone) / tenant_id / domain / part_key
        target_dir = self.root_dir / rel_dir
        target_dir.mkdir(parents=True, exist_ok=True)
        fname = f"{version}_{checksum[:12]}.jsonl.gz"
        fpath = target_dir / fname

        with gzip.open(fpath, "wb") as gz:
            gz.write(payload_bytes)

        return {
            "partition_key": part_key,
            "storage_uri": fpath.as_posix(),
            "checksum_sha256": checksum,
            "row_count": len(records),
            "size_bytes": fpath.stat().st_size,
        }

    def read_partition(self, storage_uri: str, expected_checksum: Optional[str] = None) -> List[Dict[str, Any]]:
        """Read gzipped JSONL partition and verify SHA-256 integrity if provided."""
        fpath = Path(storage_uri)
        with gzip.open(fpath, "rb") as gz:
            raw = gz.read()
        if expected_checksum:
            actual = hashlib.sha256(raw).hexdigest()
            if actual != expected_checksum:
                raise ValueError(f"Checksum mismatch for {storage_uri}: {actual} != {expected_checksum}")
        text = raw.decode("utf-8").strip()
        if not text:
            return []
        return [json.loads(line) for line in text.splitlines()]

    def ingest_bronze(
        self,
        db: Session,
        tenant_id: str,
        domain: str,
        records: List[Dict[str, Any]],
        version: Optional[str] = None,
    ) -> DataLakePartition:
        """Persist raw immutable records to Bronze zone and catalog partition."""
        existing_cnt = (
            db.query(DataLakePartition)
            .filter(
                DataLakePartition.tenant_id == tenant_id,
                DataLakePartition.zone == "bronze",
                DataLakePartition.domain == domain,
            )
            .count()
        )
        ver = version or f"v{existing_cnt + 1}"
        meta = self._write_gzip_partition(tenant_id, "bronze", domain, ver, records)

        part = DataLakePartition(
            tenant_id=tenant_id,
            zone="bronze",
            domain=domain,
            version=ver,
            **meta,
        )
        db.add(part)
        db.add(
            DatasetRecord(
                tenant_id=tenant_id,
                name=f"lake.bronze.{domain}",
                domain=domain,
                version=ver,
                row_count=meta["row_count"],
                quality_score=1.0,
                provenance_type="lake_bronze",
                schema_metadata={"storage_uri": meta["storage_uri"], "checksum": meta["checksum_sha256"]},
            )
        )
        db.commit()
        db.refresh(part)
        return part

    def promote_bronze_to_silver(
        self,
        db: Session,
        tenant_id: str,
        bronze_partition: DataLakePartition,
        required_fields: List[str],
        quality_rules: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Validate Bronze partition, enforce data quality expectations, and write Silver partition."""
        raw_rows = self.read_partition(bronze_partition.storage_uri, bronze_partition.checksum_sha256)
        val_res = validate_tabular_records(raw_rows, required_fields=required_fields)
        q_report = run_and_persist_quality_check(
            db=db,
            tenant_id=tenant_id,
            dataset_name=f"lake.silver.{bronze_partition.domain}",
            domain=bronze_partition.domain,
            rows=val_res.valid_rows,
            rules=quality_rules,
        )
        if not q_report.passed or not val_res.valid_rows:
            return {
                "promoted": False,
                "reason": "Quality expectations failed or zero valid rows",
                "quality_report_id": q_report.id,
                "quality_score": q_report.quality_score,
            }

        meta = self._write_gzip_partition(
            tenant_id,
            "silver",
            bronze_partition.domain,
            bronze_partition.version,
            val_res.valid_rows,
        )
        silver = DataLakePartition(
            tenant_id=tenant_id,
            zone="silver",
            domain=bronze_partition.domain,
            version=bronze_partition.version,
            **meta,
        )
        db.add(silver)
        db.add(
            DataLineageEdge(
                tenant_id=tenant_id,
                source_dataset_id=f"lake.bronze.{bronze_partition.domain}.{bronze_partition.version}",
                target_dataset_id=f"lake.silver.{bronze_partition.domain}.{bronze_partition.version}",
                transformation_name="dedup_validate_quality_gate",
                pipeline_run_id=q_report.id,
            )
        )
        db.commit()
        db.refresh(silver)
        return {
            "promoted": True,
            "silver_partition_id": silver.id,
            "storage_uri": silver.storage_uri,
            "row_count": silver.row_count,
            "duplicates_removed": val_res.duplicates_removed,
            "quality_score": q_report.quality_score,
        }
