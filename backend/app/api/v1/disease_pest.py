"""Modules 07 & 08: Crop Disease Detection (PyTorch CV) & Pest Intelligence."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, pagination_params
from backend.app.core.config import get_settings
from backend.app.core.metrics import ML_INFERENCE_TOTAL
from backend.app.core.security import sanitize_filename
from backend.app.db.models.agriculture import Field
from backend.app.db.models.iam import User
from backend.app.db.models.operations import DiseaseDetection, PestObservation
from backend.app.db.session import get_db
from backend.app.schemas.common import PaginatedResponse
from backend.app.schemas.domain import DiseaseOut, PestCreateRequest, PestOut
from ml.pipelines.vision_disease import get_disease_model, get_pest_model
from ml.vision.disease_vision_pipeline import get_production_vision_pipeline

router = APIRouter(tags=["07-08. Disease & Pest Intelligence"])


@router.post("/disease/detect", response_model=DiseaseOut, status_code=status.HTTP_201_CREATED)
async def detect_crop_disease(
    field_id: str = Form(...),
    crop_name: str = Form(...),
    image: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DiseaseOut:
    """Securely ingest a crop leaf image and run Model 04 (PyTorch LeafDiseaseNet)."""
    field = db.query(Field).filter(Field.id == field_id, Field.tenant_id == current_user.tenant_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field not found in tenant")

    settings = get_settings()
    content = await image.read()
    if not content or len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=422, detail="Image file is empty or exceeds max allowed size")

    safe_name = sanitize_filename(image.filename or "leaf.png")
    model = get_disease_model()
    try:
        pred = model.predict_image(content)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Invalid image payload: {exc}") from exc

    ML_INFERENCE_TOTAL.labels(model_name="crop_disease_detection", status="success").inc()

    record = DiseaseDetection(
        tenant_id=current_user.tenant_id,
        field_id=field.id,
        crop_name=crop_name,
        image_filename=safe_name,
        **pred,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return DiseaseOut.model_validate(record)


@router.post("/disease/analyze-explain")
async def analyze_crop_disease_with_saliency(
    field_id: str = Form(...),
    crop_name: str = Form(...),
    image: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Validate leaf image, run SpatialLeafCNN disease diagnosis, calibration & 8x8 occlusion saliency heatmap."""
    field = db.query(Field).filter(Field.id == field_id, Field.tenant_id == current_user.tenant_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field not found in tenant")

    content = await image.read()
    pipeline = get_production_vision_pipeline()
    try:
        result = pipeline.explain_and_predict(content, crop_name=crop_name, grid_size=8)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    ML_INFERENCE_TOTAL.labels(model_name="vision_spatial_cnn", status="success").inc()
    result["field_id"] = field.id
    return result


@router.get("/disease/detections", response_model=PaginatedResponse[DiseaseOut])
def list_disease_detections(
    field_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    paging: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
) -> PaginatedResponse[DiseaseOut]:
    page, page_size = paging
    q = db.query(DiseaseDetection).filter(DiseaseDetection.tenant_id == current_user.tenant_id)
    if field_id:
        q = q.filter(DiseaseDetection.field_id == field_id)
    total = q.count()
    items = q.order_by(DiseaseDetection.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(items=[DiseaseOut.model_validate(i) for i in items], total=total, page=page, page_size=page_size)


@router.post("/pests/assess", response_model=PestOut, status_code=status.HTTP_201_CREATED)
def assess_pest_risk(
    payload: PestCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PestOut:
    """Assess pest trap telemetry via Model 05 and generate IPM treatment advice."""
    field = db.query(Field).filter(Field.id == payload.field_id, Field.tenant_id == current_user.tenant_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field not found in tenant")

    model = get_pest_model()
    pred = model.predict(
        trap_count=payload.trap_count,
        leaf_damage_pct=payload.leaf_damage_pct,
        humidity_pct=payload.humidity_pct,
        species_hint=payload.pest_species,
    )
    obs = PestObservation(
        tenant_id=current_user.tenant_id,
        field_id=field.id,
        crop_name=payload.crop_name,
        trap_count=payload.trap_count,
        **pred,
    )
    db.add(obs)
    db.commit()
    db.refresh(obs)
    return PestOut.model_validate(obs)


@router.get("/pests/observations", response_model=PaginatedResponse[PestOut])
def list_pest_observations(
    current_user: User = Depends(get_current_user),
    paging: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
) -> PaginatedResponse[PestOut]:
    page, page_size = paging
    q = db.query(PestObservation).filter(PestObservation.tenant_id == current_user.tenant_id)
    total = q.count()
    items = q.order_by(PestObservation.observed_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(items=[PestOut.model_validate(i) for i in items], total=total, page=page, page_size=page_size)
