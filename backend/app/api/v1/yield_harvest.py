"""Modules 14 & 15: Crop Yield Prediction & Harvest Planning."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, pagination_params
from backend.app.db.models.agriculture import Field, SoilSample
from backend.app.db.models.iam import User
from backend.app.db.models.intelligence import HarvestRecord, YieldPrediction
from backend.app.db.session import get_db
from backend.app.schemas.common import PaginatedResponse
from backend.app.schemas.domain import (
    HarvestCreateRequest,
    HarvestOut,
    YieldPredictionOut,
    YieldPredictRequest,
)
from ml.pipelines.yield_weather import get_yield_models

router = APIRouter(tags=["14-15. Yield Prediction & Harvest Planning"])


@router.post("/yield/predict", response_model=YieldPredictionOut, status_code=status.HTTP_201_CREATED)
def predict_yield(
    payload: YieldPredictRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> YieldPredictionOut:
    """Forecast crop yield and harvest window (Models 06 & 16)."""
    field = db.query(Field).filter(Field.id == payload.field_id, Field.tenant_id == current_user.tenant_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field not found in tenant")

    latest_soil = (
        db.query(SoilSample)
        .filter(SoilSample.field_id == field.id, SoilSample.tenant_id == current_user.tenant_id)
        .order_by(SoilSample.sampled_at.desc())
        .first()
    )
    n_val = latest_soil.nitrogen_n if latest_soil else 80.0
    ph_val = latest_soil.ph if latest_soil else 6.5

    models = get_yield_models()
    pred = models.predict(
        ndvi_mean=payload.ndvi_mean,
        rainfall_mm=payload.rainfall_mm,
        avg_temp_c=payload.avg_temp_c,
        nitrogen_n=n_val,
        ph=ph_val,
    )
    row = YieldPrediction(
        tenant_id=current_user.tenant_id,
        field_id=field.id,
        crop_name=payload.crop_name,
        **pred,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return YieldPredictionOut.model_validate(row)


@router.get("/yield/predictions", response_model=PaginatedResponse[YieldPredictionOut])
def list_yield_predictions(
    current_user: User = Depends(get_current_user),
    paging: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
) -> PaginatedResponse[YieldPredictionOut]:
    page, page_size = paging
    q = db.query(YieldPrediction).filter(YieldPrediction.tenant_id == current_user.tenant_id)
    total = q.count()
    items = q.order_by(YieldPrediction.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(items=[YieldPredictionOut.model_validate(i) for i in items], total=total, page=page, page_size=page_size)


@router.post("/harvest/plans", response_model=HarvestOut, status_code=status.HTTP_201_CREATED)
def create_harvest_plan(
    payload: HarvestCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> HarvestOut:
    field = db.query(Field).filter(Field.id == payload.field_id, Field.tenant_id == current_user.tenant_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field not found in tenant")
    rec = HarvestRecord(tenant_id=current_user.tenant_id, **payload.model_dump())
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return HarvestOut.model_validate(rec)


@router.get("/harvest/plans", response_model=PaginatedResponse[HarvestOut])
def list_harvest_plans(
    current_user: User = Depends(get_current_user),
    paging: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
) -> PaginatedResponse[HarvestOut]:
    page, page_size = paging
    q = db.query(HarvestRecord).filter(HarvestRecord.tenant_id == current_user.tenant_id)
    total = q.count()
    items = q.order_by(HarvestRecord.planned_date.asc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(items=[HarvestOut.model_validate(i) for i in items], total=total, page=page, page_size=page_size)
