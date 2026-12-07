"""Unit & integration tests for Phase 6 Data Lake, Quality Expectations, Warehouse ELT, and Feature Store."""

from __future__ import annotations

import gzip
from datetime import datetime, timezone

import pytest

from backend.app.db.models.agriculture import Farm, Field, SoilSample
from backend.app.db.models.iam import Tenant, User
from backend.app.db.models.intelligence import SatelliteObservation, YieldPrediction
from backend.app.db.models.operations import WeatherObservation
from backend.app.db.models.platform import DataLineageEdge, IoTDevice, SensorReading
from backend.app.db.models.warehouse import DimCrop, DimFarm, DimField, FactAgriObservation
from data_engineering.feature_store.store import get_online_features, materialize_field_features
from data_engineering.lake.medallion_lake import MedallionDataLake
from data_engineering.quality.expectations import evaluate_expectations, run_and_persist_quality_check
from data_engineering.warehouse.etl_warehouse import query_warehouse_olap, run_warehouse_elt


def _seed_tenant_field(db_session, suffix: str):
    tenant = Tenant(name=f"DE Org {suffix}", slug=f"de-org-{suffix}", region="Punjab")
    db_session.add(tenant)
    db_session.flush()

    user = User(
        tenant_id=tenant.id,
        email=f"de_owner_{suffix}@agricloud.local",
        full_name="DE Owner",
        hashed_password="hashed-test-password",
        role_name="admin",
        region="Punjab",
    )
    db_session.add(user)
    db_session.flush()

    farm = Farm(
        tenant_id=tenant.id,
        owner_user_id=user.id,
        name=f"Warehouse Farm {suffix}",
        region="Punjab",
        climate_zone="semi_arid",
        total_area_hectares=25.0,
        latitude=30.9,
        longitude=75.85,
    )
    db_session.add(farm)
    db_session.flush()

    field = Field(
        tenant_id=tenant.id,
        farm_id=farm.id,
        name=f"Plot North {suffix}",
        area_hectares=12.5,
        soil_type="alluvial",
        slope_degrees=1.2,
        boundary_geojson={"type": "Polygon", "coordinates": [[[75.8, 30.9], [75.9, 30.9], [75.9, 31.0], [75.8, 30.9]]]},
        centroid_lat=30.92,
        centroid_lon=75.86,
        current_crop="wheat",
    )
    db_session.add(field)
    db_session.flush()
    return tenant, user, farm, field


def test_quality_expectations_pass_and_fail(db_session):
    rows = [
        {"sensor_id": "s1", "ph": 6.6, "crop": "wheat"},
        {"sensor_id": "s2", "ph": 7.1, "crop": "rice"},
    ]
    rules = [
        {"type": "not_null", "column": "sensor_id"},
        {"type": "range", "column": "ph", "min": 4.0, "max": 9.0},
        {"type": "allowed_values", "column": "crop", "values": ["wheat", "rice", "maize"]},
        {"type": "unique", "column": "sensor_id"},
    ]
    res = evaluate_expectations(rows, rules)
    assert res["passed"] is True
    assert res["quality_score"] == 1.0
    assert res["rules_failed"] == 0

    bad_rows = [
        {"sensor_id": "s1", "ph": 14.5, "crop": "unknown_crop"},
        {"sensor_id": "s1", "ph": 6.5, "crop": "wheat"},
    ]
    report = run_and_persist_quality_check(
        db=db_session,
        tenant_id="tenant-q-test",
        dataset_name="iot.soil_ph",
        domain="iot",
        rows=bad_rows,
        rules=rules,
    )
    assert report.id is not None
    assert report.passed is False
    assert report.rules_failed == 3
    assert report.quality_score < 1.0


def test_medallion_lake_ingest_checksum_and_promotion(db_session, tmp_path):
    lake = MedallionDataLake(root_dir=tmp_path / "lake")

    # 1. Failing quality promotion blocks Silver write
    bad_bronze = lake.ingest_bronze(
        db=db_session,
        tenant_id="tenant-lake-1",
        domain="soil_telemetry",
        records=[{"field_id": "f1", "ph": 15.2}],
    )
    blocked = lake.promote_bronze_to_silver(
        db=db_session,
        tenant_id="tenant-lake-1",
        bronze_partition=bad_bronze,
        required_fields=["field_id", "ph"],
        quality_rules=[{"type": "range", "column": "ph", "min": 3.0, "max": 9.5}],
    )
    assert blocked["promoted"] is False
    assert blocked["quality_score"] == 0.0

    # 2. Valid batch with duplicate row deduplicates and creates Silver + Lineage edge
    good_bronze = lake.ingest_bronze(
        db=db_session,
        tenant_id="tenant-lake-1",
        domain="soil_telemetry",
        records=[
            {"field_id": "f1", "ph": 6.8, "moisture": 31.2},
            {"field_id": "f1", "ph": 6.8, "moisture": 31.2},
            {"field_id": "f2", "ph": 6.4, "moisture": 28.0},
        ],
    )
    loaded = lake.read_partition(good_bronze.storage_uri, expected_checksum=good_bronze.checksum_sha256)
    assert len(loaded) == 3

    # Verify checksum tamper detection
    with gzip.open(good_bronze.storage_uri, "wb") as gz:
        gz.write(b'{"tampered": true}')
    with pytest.raises(ValueError, match="Checksum mismatch"):
        lake.read_partition(good_bronze.storage_uri, expected_checksum=good_bronze.checksum_sha256)

    # Restore clean bronze for Silver promotion test
    clean_bronze = lake.ingest_bronze(
        db=db_session,
        tenant_id="tenant-lake-2",
        domain="soil_telemetry",
        records=[
            {"field_id": "f10", "ph": 6.8, "moisture": 31.2},
            {"field_id": "f10", "ph": 6.8, "moisture": 31.2},
            {"field_id": "f11", "ph": 6.4, "moisture": 28.0},
        ],
    )
    promoted = lake.promote_bronze_to_silver(
        db=db_session,
        tenant_id="tenant-lake-2",
        bronze_partition=clean_bronze,
        required_fields=["field_id", "ph"],
        quality_rules=[{"type": "range", "column": "ph", "min": 3.5, "max": 9.5}],
    )
    assert promoted["promoted"] is True
    assert promoted["row_count"] == 2
    assert promoted["duplicates_removed"] == 1
    assert promoted["quality_score"] == 1.0

    lineage = (
        db_session.query(DataLineageEdge)
        .filter(DataLineageEdge.tenant_id == "tenant-lake-2")
        .all()
    )
    assert len(lineage) == 1
    assert "bronze" in lineage[0].source_dataset_id
    assert "silver" in lineage[0].target_dataset_id


def test_warehouse_elt_and_olap_rollups(db_session):
    tenant, _user, farm, field = _seed_tenant_field(db_session, "wh1")

    db_session.add(
        SoilSample(
            tenant_id=tenant.id,
            field_id=field.id,
            nitrogen_n=82.0,
            phosphorus_p=46.0,
            potassium_k=51.0,
            ph=6.7,
            organic_carbon_pct=0.85,
            moisture_pct=29.0,
            suitability_score=84.5,
            sampled_at=datetime.now(timezone.utc),
        )
    )
    db_session.add(
        SatelliteObservation(
            tenant_id=tenant.id,
            field_id=field.id,
            provider="sentinel-2",
            ndvi=0.76,
            evi=0.58,
            ndwi=0.14,
            cloud_cover_pct=4.0,
            land_cover_class="healthy_cropland",
            stress_index=0.08,
            captured_at=datetime.now(timezone.utc),
        )
    )
    db_session.add(
        YieldPrediction(
            tenant_id=tenant.id,
            field_id=field.id,
            crop_name="wheat",
            predicted_yield_t_ha=5.4,
            confidence_low_t_ha=4.9,
            confidence_high_t_ha=5.9,
            estimated_harvest_days=40,
            feature_attributions={"ndvi": 0.42},
            model_version="yield-gbm-v1",
        )
    )
    db_session.add(
        WeatherObservation(
            tenant_id=tenant.id,
            region="Punjab",
            temperature_c=24.5,
            humidity_pct=62.0,
            rainfall_mm=18.0,
            wind_speed_kmh=9.0,
            observed_at=datetime.now(timezone.utc),
        )
    )
    db_session.commit()

    elt_res = run_warehouse_elt(db_session, tenant.id)
    assert elt_res["dimensions_upserted"] >= 2
    assert elt_res["facts_loaded"] == 1

    assert db_session.query(DimFarm).filter(DimFarm.tenant_id == tenant.id).count() == 1
    assert db_session.query(DimField).filter(DimField.tenant_id == tenant.id).count() == 1
    assert db_session.query(DimCrop).filter(DimCrop.crop_name == "wheat").count() == 1
    assert db_session.query(FactAgriObservation).filter(FactAgriObservation.tenant_id == tenant.id).count() == 1

    olap = query_warehouse_olap(db_session, tenant.id)
    assert olap["total_fact_rows"] == 1
    assert olap["by_region"][0]["region"] == "Punjab"
    assert olap["by_region"][0]["avg_ndvi"] == 0.76
    assert olap["by_region"][0]["avg_yield_t_ha"] == 5.4
    assert olap["by_crop"][0]["crop_name"] == "wheat"


def test_feature_store_materialization_and_versioning(db_session):
    tenant, _user, _farm, field = _seed_tenant_field(db_session, "fs1")

    dev = IoTDevice(
        tenant_id=tenant.id,
        field_id=field.id,
        device_uid="sensor-fs-001",
        device_type="soil_probe",
        status="online",
    )
    db_session.add(dev)
    db_session.flush()

    db_session.add(
        SensorReading(
            tenant_id=tenant.id,
            device_id=dev.id,
            metric_name="soil_moisture",
            metric_value=33.5,
            unit="%",
            recorded_at=datetime.now(timezone.utc),
        )
    )
    db_session.commit()

    rec1 = materialize_field_features(db_session, tenant.id, field)
    assert rec1.version == 1
    assert rec1.features["iot_moisture_avg_pct"] == 33.5
    assert rec1.features["area_hectares"] == 12.5

    rec2 = materialize_field_features(db_session, tenant.id, field)
    assert rec2.version == 2

    online = get_online_features(db_session, tenant.id, field.id)
    assert online is not None
    assert online["version"] == 2
    assert online["features"]["soil_ph"] == 6.5
