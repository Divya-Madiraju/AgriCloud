"""Module 04: Soil Intelligence (Lab Upload, Bulk CSV/JSON Ingestion, Fertility & Suitability ML)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, pagination_params
from backend.app.core.metrics import ML_INFERENCE_TOTAL
from backend.app.db.models.agriculture import Field, SoilSample
from backend.app.db.models.iam import User
from backend.app.db.models.platform import DatasetRecord
from backend.app.db.session import get_db
from backend.app.schemas.agriculture import SoilSampleCreate, SoilSampleOut
from backend.app.schemas.common import PaginatedResponse
from data_engineering.ingestion import ingest_soil_records, parse_csv_bytes, parse_json_bytes
from ml.pipelines.soil_models import get_soil_models

router = APIRouter(prefix="/soil", tags=["04. Soil Intelligence"])


@router.post("/samples", response_model=SoilSampleOut, status_code=status.HTTP_201_CREATED)
def create_soil_sample(
    payload: SoilSampleCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SoilSampleOut:
    """Ingest a soil sample and automatically evaluate Fertility Class & Suitability Score via ML."""
    field = db.query(Field).filter(
        Field.id == payload.field_id,
        Field.tenant_id == current_user.tenant_id,
    ).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field not found in tenant")

    models = get_soil_models()
    pred = models.predict(
        nitrogen_n=payload.nitrogen_n,
        phosphorus_p=payload.phosphorus_p,
        potassium_k=payload.potassium_k,
        ph=payload.ph,
        organic_carbon_pct=payload.organic_carbon_pct,
        electrical_conductivity=payload.electrical_conductivity,
        moisture_pct=payload.moisture_pct,
    )
    ML_INFERENCE_TOTAL.labels(model_name="soil_intelligence", status="success").inc()

    sample = SoilSample(
        tenant_id=current_user.tenant_id,
        fertility_class=pred["fertility_class"],
        suitability_score=pred["suitability_score"],
        quality_score=1.0,
        **payload.model_dump(),
    )
    db.add(sample)
    db.commit()
    db.refresh(sample)
    return SoilSampleOut.model_validate(sample)


@router.post("/samples/bulk-upload")
async def bulk_upload_soil(
    field_id: str = Query(...),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Bulk ingest soil lab CSV or JSON with schema validation, deduplication, and quality scoring."""
    field = db.query(Field).filter(Field.id == field_id, Field.tenant_id == current_user.tenant_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field not found in tenant")

    raw = await file.read()
    filename = (file.filename or "").lower()
    try:
        if filename.endswith(".csv"):
            rows = parse_csv_bytes(raw)
        elif filename.endswith(".json"):
            rows = parse_json_bytes(raw)
        else:
            raise HTTPException(status_code=422, detail="Only .csv and .json soil files are supported")
    except (UnicodeDecodeError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=f"Invalid soil upload payload: {exc}") from exc

    val_res = ingest_soil_records(rows)
    models = get_soil_models()
    inserted = 0
    for row in val_res.valid_rows:
        pred = models.predict(
            nitrogen_n=float(row["nitrogen_n"]),
            phosphorus_p=float(row["phosphorus_p"]),
            potassium_k=float(row["potassium_k"]),
            ph=float(row["ph"]),
            organic_carbon_pct=float(row["organic_carbon_pct"]),
            electrical_conductivity=float(row["electrical_conductivity"]),
            moisture_pct=float(row["moisture_pct"]),
        )
        db.add(
            SoilSample(
                tenant_id=current_user.tenant_id,
                field_id=field.id,
                nitrogen_n=float(row["nitrogen_n"]),
                phosphorus_p=float(row["phosphorus_p"]),
                potassium_k=float(row["potassium_k"]),
                ph=float(row["ph"]),
                organic_carbon_pct=float(row["organic_carbon_pct"]),
                electrical_conductivity=float(row["electrical_conductivity"]),
                moisture_pct=float(row["moisture_pct"]),
                soil_texture=str(row.get("soil_texture", "loamy")),
                fertility_class=pred["fertility_class"],
                suitability_score=pred["suitability_score"],
                data_source="bulk_upload",
                quality_score=val_res.quality_score,
            )
        )
        inserted += 1

    db.add(
        DatasetRecord(
            tenant_id=current_user.tenant_id,
            name=f"soil-upload-{file.filename or 'batch'}",
            domain="soil",
            row_count=inserted,
            quality_score=val_res.quality_score,
            provenance_type="uploaded",
            schema_metadata={"duplicates_removed": val_res.duplicates_removed, "rejected": len(val_res.rejected_rows)},
        )
    )
    db.commit()
    return {
        "inserted": inserted,
        "rejected": len(val_res.rejected_rows),
        "duplicates_removed": val_res.duplicates_removed,
        "missing_values_imputed": val_res.missing_values_imputed,
        "quality_score": val_res.quality_score,
    }


@router.get("/samples", response_model=PaginatedResponse[SoilSampleOut])
def list_soil_samples(
    field_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    paging: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SoilSampleOut]:
    page, page_size = paging
    q = db.query(SoilSample).filter(SoilSample.tenant_id == current_user.tenant_id)
    if field_id:
        q = q.filter(SoilSample.field_id == field_id)
    total = q.count()
    items = q.order_by(SoilSample.sampled_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[SoilSampleOut.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )
