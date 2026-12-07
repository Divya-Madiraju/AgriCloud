"""IoT Telemetry Aggregation, Anomaly Alerting & Auto-Irrigation Recommendation Service."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from backend.app.core.metrics import IOT_READINGS_INGESTED_TOTAL
from backend.app.db.models.agriculture import Field
from backend.app.db.models.platform import IoTDevice, Notification, SensorReading
from backend.app.services.webhook_service import dispatch_tenant_webhook_event
from data_engineering.kafka_adapters import STREAM_BUS
from ml.pipelines.irrigation_fert import get_irrigation_model
from ml.pipelines.satellite_iot import get_iot_model


def ingest_telemetry_batch(
    db: Session,
    tenant_id: str,
    readings: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Ingest a batch of IoT readings, detect anomalies, emit alerts, and dispatch webhooks."""
    iot_model = get_iot_model()
    ingested = 0
    anomalies = 0
    alerts_created = 0

    for item in readings:
        device_id = str(item.get("device_id", ""))
        metric_name = str(item.get("metric_name", ""))
        metric_value = float(item.get("metric_value", 0.0))
        unit = str(item.get("unit", ""))

        dev = db.query(IoTDevice).filter(IoTDevice.id == device_id, IoTDevice.tenant_id == tenant_id).first()
        if not dev:
            continue

        eval_res = iot_model.evaluate_reading(metric_name=metric_name, metric_value=metric_value, battery_pct=dev.battery_pct)
        dev.last_heartbeat_at = datetime.now(timezone.utc)
        is_anom = bool(eval_res["is_anomaly"])

        row = SensorReading(
            tenant_id=tenant_id,
            device_id=dev.id,
            metric_name=metric_name,
            metric_value=metric_value,
            unit=unit,
            is_anomaly=is_anom,
        )
        db.add(row)
        ingested += 1
        IOT_READINGS_INGESTED_TOTAL.labels(sensor_type=metric_name).inc()
        STREAM_BUS.publish(
            "iot.telemetry",
            key=dev.device_uid,
            payload={"metric": metric_name, "value": metric_value, "anomaly": is_anom},
        )

        if is_anom:
            anomalies += 1
            alerts_created += 1
            db.add(
                Notification(
                    tenant_id=tenant_id,
                    title=f"IoT Sensor Anomaly: {dev.device_uid}",
                    message=f"{metric_name}={metric_value}{unit} flagged by IsolationForest ({eval_res['recommended_action']}).",
                    severity="critical",
                )
            )
            dispatch_tenant_webhook_event(
                db=db,
                tenant_id=tenant_id,
                event_type="iot.anomaly",
                payload={"device_uid": dev.device_uid, "metric": metric_name, "value": metric_value},
            )
        elif metric_name == "soil_moisture" and metric_value < 18.0:
            alerts_created += 1
            db.add(
                Notification(
                    tenant_id=tenant_id,
                    title=f"Low Soil Moisture Alert: {dev.device_uid}",
                    message=f"Soil moisture dropped to {metric_value}% — irrigation recommended.",
                    severity="warning",
                )
            )

    db.commit()
    return {"ingested": ingested, "anomalies": anomalies, "alerts_created": alerts_created}


def get_field_iot_summary(db: Session, tenant_id: str, field: Field) -> Dict[str, Any]:
    """Aggregate live field sensor readings and compute an automatic irrigation recommendation."""
    devices = db.query(IoTDevice).filter(IoTDevice.tenant_id == tenant_id, IoTDevice.field_id == field.id).all()
    device_ids = [d.id for d in devices]
    readings: List[SensorReading] = []
    if device_ids:
        readings = (
            db.query(SensorReading)
            .filter(SensorReading.tenant_id == tenant_id, SensorReading.device_id.in_(device_ids))
            .order_by(SensorReading.recorded_at.desc())
            .limit(100)
            .all()
        )

    def _avg(metric: str, default: float) -> float:
        vals = [r.metric_value for r in readings if r.metric_name == metric]
        return round(sum(vals) / len(vals), 2) if vals else default

    avg_moisture = _avg("soil_moisture", 28.0)
    avg_temp = _avg("temperature", 26.0)
    avg_humidity = _avg("humidity", 60.0)
    anomaly_count = sum(1 for r in readings if r.is_anomaly)

    irr = get_irrigation_model().recommend(
        crop_name=field.current_crop or "wheat",
        temperature_c=avg_temp,
        humidity_pct=avg_humidity,
        wind_speed_kmh=10.0,
        soil_moisture_pct=avg_moisture,
        rainfall_forecast_mm=0.0,
    )

    return {
        "field_id": field.id,
        "field_name": field.name,
        "device_count": len(devices),
        "online_devices": sum(1 for d in devices if d.status == "online"),
        "low_battery_devices": sum(1 for d in devices if d.battery_pct < 25.0),
        "reading_count": len(readings),
        "anomaly_count": anomaly_count,
        "averages": {
            "soil_moisture_pct": avg_moisture,
            "temperature_c": avg_temp,
            "humidity_pct": avg_humidity,
        },
        "irrigation_recommendation": irr,
        "recent_readings": [
            {
                "id": r.id,
                "device_id": r.device_id,
                "metric_name": r.metric_name,
                "metric_value": r.metric_value,
                "unit": r.unit,
                "is_anomaly": r.is_anomaly,
                "recorded_at": r.recorded_at.isoformat(),
            }
            for r in readings[:20]
        ],
    }
