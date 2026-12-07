"""Module 05: Crop Catalog & AI Crop Recommendation Engine."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.metrics import ML_INFERENCE_TOTAL
from backend.app.db.models.agriculture import CropCatalog, Field, SoilSample
from backend.app.db.models.iam import User
from backend.app.db.session import get_db
from backend.app.schemas.agriculture import (
    CropCandidate,
    CropRecommendationRequest,
    CropRecommendationResponse,
)
from ml.pipelines.crop_recommender import get_crop_recommender

router = APIRouter(prefix="/crops", tags=["05. Crop Recommendation"])


@router.get("/catalog")
def list_crop_catalog(db: Session = Depends(get_db)) -> list:
    crops = db.query(CropCatalog).order_by(CropCatalog.name.asc()).all()
    return [
        {
            "id": c.id,
            "name": c.name,
            "scientific_name": c.scientific_name,
            "category": c.category,
            "optimal_ph": [c.optimal_ph_min, c.optimal_ph_max],
            "optimal_temp_c": [c.optimal_temp_min, c.optimal_temp_max],
            "water_requirement_mm": c.water_requirement_mm,
            "growing_days": c.growing_days,
            "base_yield_t_ha": c.base_yield_t_ha,
            "regions": c.regions,
        }
        for c in crops
    ]


@router.post("/recommend", response_model=CropRecommendationResponse)
def recommend_crops(
    payload: CropRecommendationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CropRecommendationResponse:
    """Run Model 01 (Crop Recommendation) using explicit NPK/pH or latest Field Soil Sample."""
    n, p, k, ph = payload.nitrogen_n, payload.phosphorus_p, payload.potassium_k, payload.ph

    if payload.field_id:
        field = db.query(Field).filter(
            Field.id == payload.field_id,
            Field.tenant_id == current_user.tenant_id,
        ).first()
        if not field:
            raise HTTPException(status_code=404, detail="Field not found in tenant")
        latest_soil = (
            db.query(SoilSample)
            .filter(SoilSample.field_id == field.id, SoilSample.tenant_id == current_user.tenant_id)
            .order_by(SoilSample.sampled_at.desc())
            .first()
        )
        if latest_soil:
            n = n if n is not None else latest_soil.nitrogen_n
            p = p if p is not None else latest_soil.phosphorus_p
            k = k if k is not None else latest_soil.potassium_k
            ph = ph if ph is not None else latest_soil.ph

    if n is None or p is None or k is None or ph is None:
        raise HTTPException(
            status_code=422,
            detail="Provide nitrogen_n, phosphorus_p, potassium_k, ph or a field_id with an existing soil sample",
        )

    model = get_crop_recommender()
    result = model.predict(
        nitrogen_n=n,
        phosphorus_p=p,
        potassium_k=k,
        temperature_c=payload.temperature_c,
        humidity_pct=payload.humidity_pct,
        ph=ph,
        rainfall_mm=payload.rainfall_mm,
        top_k=payload.top_k,
    )
    ML_INFERENCE_TOTAL.labels(model_name="crop_recommendation", status="success").inc()

    return CropRecommendationResponse(
        recommended_crop=result["recommended_crop"],
        confidence=result["confidence"],
        candidates=[CropCandidate(**c) for c in result["candidates"]],
        feature_importance=result["feature_importance"],
        model_version=result["model_version"],
        dataset_provenance=result["dataset_provenance"],
    )
