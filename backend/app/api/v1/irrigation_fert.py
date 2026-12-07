"""Modules 09 & 10: Smart Irrigation Optimization & Fertilizer NPK Intelligence."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, pagination_params
from backend.app.db.models.agriculture import Field, SoilSample
from backend.app.db.models.iam import User
from backend.app.db.models.operations import FertilizerRecord, IrrigationSchedule
from backend.app.db.session import get_db
from backend.app.schemas.common import PaginatedResponse
from backend.app.schemas.domain import (
    FertilizerOut,
    FertilizerPlanRequest,
    IrrigationOut,
    IrrigationPlanRequest,
)
from ml.pipelines.irrigation_fert import get_fertilizer_model, get_irrigation_model

router = APIRouter(tags=["09-10. Smart Irrigation & Fertilizer"])


@router.post("/irrigation/schedule", response_model=IrrigationOut, status_code=status.HTTP_201_CREATED)
def generate_irrigation_schedule(
    payload: IrrigationPlanRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IrrigationOut:
    field = db.query(Field).filter(Field.id == payload.field_id, Field.tenant_id == current_user.tenant_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field not found in tenant")

    model = get_irrigation_model()
    rec = model.recommend(
        crop_name=payload.crop_name,
        temperature_c=payload.temperature_c,
        humidity_pct=payload.humidity_pct,
        wind_speed_kmh=payload.wind_speed_kmh,
        soil_moisture_pct=payload.soil_moisture_pct,
        rainfall_forecast_mm=payload.rainfall_forecast_mm,
        method=payload.method,
    )
    sched = IrrigationSchedule(
        tenant_id=current_user.tenant_id,
        field_id=field.id,
        crop_name=payload.crop_name,
        method=payload.method,
        scheduled_for=datetime.now(timezone.utc) + timedelta(hours=6),
        **rec,
    )
    db.add(sched)
    db.commit()
    db.refresh(sched)
    return IrrigationOut.model_validate(sched)


@router.get("/irrigation/schedules", response_model=PaginatedResponse[IrrigationOut])
def list_irrigation_schedules(
    current_user: User = Depends(get_current_user),
    paging: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
) -> PaginatedResponse[IrrigationOut]:
    page, page_size = paging
    q = db.query(IrrigationSchedule).filter(IrrigationSchedule.tenant_id == current_user.tenant_id)
    total = q.count()
    items = q.order_by(IrrigationSchedule.scheduled_for.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(items=[IrrigationOut.model_validate(i) for i in items], total=total, page=page, page_size=page_size)


@router.post("/fertilizer/recommend", response_model=FertilizerOut, status_code=status.HTTP_201_CREATED)
def recommend_fertilizer(
    payload: FertilizerPlanRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FertilizerOut:
    field = db.query(Field).filter(Field.id == payload.field_id, Field.tenant_id == current_user.tenant_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field not found in tenant")

    latest_soil = (
        db.query(SoilSample)
        .filter(SoilSample.field_id == field.id, SoilSample.tenant_id == current_user.tenant_id)
        .order_by(SoilSample.sampled_at.desc())
        .first()
    )
    n_val = latest_soil.nitrogen_n if latest_soil else 60.0
    p_val = latest_soil.phosphorus_p if latest_soil else 40.0
    k_val = latest_soil.potassium_k if latest_soil else 40.0
    ph_val = latest_soil.ph if latest_soil else 6.5

    model = get_fertilizer_model()
    rec = model.recommend(
        crop_name=payload.crop_name,
        soil_n=n_val,
        soil_p=p_val,
        soil_k=k_val,
        ph=ph_val,
        target_yield_t_ha=payload.target_yield_t_ha,
    )
    row = FertilizerRecord(
        tenant_id=current_user.tenant_id,
        field_id=field.id,
        crop_name=payload.crop_name,
        application_stage=payload.application_stage,
        **rec,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return FertilizerOut.model_validate(row)


@router.get("/fertilizer/records", response_model=PaginatedResponse[FertilizerOut])
def list_fertilizer_records(
    current_user: User = Depends(get_current_user),
    paging: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
) -> PaginatedResponse[FertilizerOut]:
    page, page_size = paging
    q = db.query(FertilizerRecord).filter(FertilizerRecord.tenant_id == current_user.tenant_id)
    total = q.count()
    items = q.order_by(FertilizerRecord.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(items=[FertilizerOut.model_validate(i) for i in items], total=total, page=page, page_size=page_size)
