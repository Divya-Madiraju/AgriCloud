"""Module 23: IoT Device Management, Telemetry Ingestion, Anomaly Detection & Predictive Maintenance."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, status
from pydantic import BaseModel, Field as PydanticField
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, list_bounds_params
from backend.app.core.metrics import IOT_READINGS_INGESTED_TOTAL
from backend.app.db.models.agriculture import Field
from backend.app.db.models.iam import User
from backend.app.db.models.platform import IoTDevice, SensorReading
from backend.app.db.session import get_db
from backend.app.schemas.domain import IoTDeviceCreate, SensorReadingCreate
from backend.app.services.iot_service import get_field_iot_summary, ingest_telemetry_batch
from data_engineering.kafka_adapters import STREAM_BUS
from ml.pipelines.satellite_iot import get_iot_model

router = APIRouter(prefix="/iot", tags=["23. IoT Device Management"])


@router.post("/devices", status_code=status.HTTP_201_CREATED)
def register_iot_device(
    payload: IoTDeviceCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    field = db.query(Field).filter(Field.id == payload.field_id, Field.tenant_id == current_user.tenant_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field not found in tenant")
    if db.query(IoTDevice).filter(IoTDevice.device_uid == payload.device_uid).first():
        raise HTTPException(status_code=409, detail="Device UID already provisioned")

    dev = IoTDevice(
        tenant_id=current_user.tenant_id,
        last_heartbeat_at=datetime.now(timezone.utc),
        **payload.model_dump(),
    )
    db.add(dev)
    db.commit()
    db.refresh(dev)
    return {
        "id": dev.id,
        "field_id": dev.field_id,
        "device_uid": dev.device_uid,
        "device_type": dev.device_type,
        "battery_pct": dev.battery_pct,
        "status": dev.status,
    }


@router.get("/devices")
def list_iot_devices(
    current_user: User = Depends(get_current_user),
    bounds: tuple[int, int] = Depends(list_bounds_params),
    db: Session = Depends(get_db),
) -> list:
    limit, offset = bounds
    rows = (
        db.query(IoTDevice)
        .filter(IoTDevice.tenant_id == current_user.tenant_id)
        .order_by(IoTDevice.created_at.desc(), IoTDevice.id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [
        {
            "id": d.id,
            "field_id": d.field_id,
            "device_uid": d.device_uid,
            "device_type": d.device_type,
            "battery_pct": d.battery_pct,
            "status": d.status,
            "last_heartbeat_at": d.last_heartbeat_at,
        }
        for d in rows
    ]


@router.post("/telemetry", status_code=status.HTTP_201_CREATED)
def ingest_sensor_reading(
    payload: SensorReadingCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Ingest telemetry reading, publish to stream bus, and run Models 14 & 15."""
    dev = db.query(IoTDevice).filter(
        IoTDevice.id == payload.device_id,
        IoTDevice.tenant_id == current_user.tenant_id,
    ).first()
    if not dev:
        raise HTTPException(status_code=404, detail="IoT device not found in tenant")

    iot_model = get_iot_model()
    eval_res = iot_model.evaluate_reading(
        metric_name=payload.metric_name,
        metric_value=payload.metric_value,
        battery_pct=dev.battery_pct,
    )
    dev.last_heartbeat_at = datetime.now(timezone.utc)
    reading = SensorReading(
        tenant_id=current_user.tenant_id,
        device_id=dev.id,
        metric_name=payload.metric_name,
        metric_value=payload.metric_value,
        unit=payload.unit,
        is_anomaly=eval_res["is_anomaly"],
    )
    db.add(reading)
    db.commit()
    db.refresh(reading)

    IOT_READINGS_INGESTED_TOTAL.labels(sensor_type=payload.metric_name).inc()
    STREAM_BUS.publish(
        "iot.telemetry",
        key=dev.device_uid,
        payload={"metric": payload.metric_name, "value": payload.metric_value, "anomaly": eval_res["is_anomaly"]},
    )

    return {
        "id": reading.id,
        "device_id": dev.id,
        "metric_name": reading.metric_name,
        "metric_value": reading.metric_value,
        "unit": reading.unit,
        "is_anomaly": reading.is_anomaly,
        "maintenance_risk": eval_res["maintenance_risk"],
        "recommended_action": eval_res["recommended_action"],
    }


@router.get("/telemetry")
def list_telemetry(
    current_user: User = Depends(get_current_user),
    bounds: tuple[int, int] = Depends(list_bounds_params),
    db: Session = Depends(get_db),
) -> list:
    limit, offset = bounds
    rows = (
        db.query(SensorReading)
        .filter(SensorReading.tenant_id == current_user.tenant_id)
        .order_by(SensorReading.recorded_at.desc(), SensorReading.id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [
        {
            "id": r.id,
            "device_id": r.device_id,
            "metric_name": r.metric_name,
            "metric_value": r.metric_value,
            "unit": r.unit,
            "is_anomaly": r.is_anomaly,
            "recorded_at": r.recorded_at,
        }
        for r in rows
    ]


class DeviceUpdateRequest(BaseModel):
    battery_pct: Optional[float] = PydanticField(default=None, ge=0.0, le=100.0)
    status: Optional[str] = PydanticField(default=None, pattern="^(online|offline|maintenance)$")
    firmware_version: Optional[str] = PydanticField(default=None, max_length=32)


@router.patch("/devices/{device_id}")
def update_iot_device(
    device_id: str,
    payload: DeviceUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Update IoT device battery, firmware, or operational status."""
    dev = db.query(IoTDevice).filter(
        IoTDevice.id == device_id,
        IoTDevice.tenant_id == current_user.tenant_id,
    ).first()
    if not dev:
        raise HTTPException(status_code=404, detail="IoT device not found in tenant")
    if payload.battery_pct is not None:
        dev.battery_pct = payload.battery_pct
    if payload.status is not None:
        dev.status = payload.status
    if payload.firmware_version is not None:
        dev.firmware_version = payload.firmware_version
    dev.last_heartbeat_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(dev)
    return {
        "id": dev.id,
        "device_uid": dev.device_uid,
        "battery_pct": dev.battery_pct,
        "status": dev.status,
        "firmware_version": dev.firmware_version,
    }


@router.post("/telemetry/batch", status_code=status.HTTP_201_CREATED)
def ingest_telemetry_batch_endpoint(
    readings: List[SensorReadingCreate] = Body(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Ingest batch IoT sensor telemetry with anomaly detection and automated alerting."""
    return ingest_telemetry_batch(
        db=db,
        tenant_id=current_user.tenant_id,
        readings=[item.model_dump() for item in readings],
    )


@router.get("/fields/{field_id}/summary")
def field_iot_summary(
    field_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Return live sensor averages, device health, and auto-irrigation recommendation for a field."""
    field = db.query(Field).filter(Field.id == field_id, Field.tenant_id == current_user.tenant_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field not found in tenant")
    return get_field_iot_summary(db=db, tenant_id=current_user.tenant_id, field=field)
