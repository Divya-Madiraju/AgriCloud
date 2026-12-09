"""Modules 11, 12, 13: Crop Growth Monitoring, Satellite NDVI/EVI & Geospatial Intelligence."""

from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, pagination_params
from backend.app.db.models.agriculture import Field
from backend.app.db.models.iam import User
from backend.app.db.models.intelligence import SatelliteObservation
from backend.app.db.session import get_db
from backend.app.schemas.common import PaginatedResponse
from backend.app.schemas.domain import SatelliteIngestRequest, SatelliteOut, SatelliteSceneItem
from backend.app.services.geo_service import haversine_km
from backend.app.services.satellite_service import (
    batch_ingest_satellite_scenes,
    build_field_vegetation_timeseries,
    compare_tenant_fields_health,
)
from ml.pipelines.satellite_iot import compute_vegetation_indices, get_satellite_model

router = APIRouter(prefix="/satellite", tags=["11-13. Satellite & Geospatial Intelligence"])


@router.post("/observations", response_model=SatelliteOut, status_code=status.HTTP_201_CREATED)
def ingest_satellite_observation(
    payload: SatelliteIngestRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SatelliteOut:
    """Compute NDVI/EVI/NDWI (Model 13) and classify crop stress / land cover (Models 11 & 12)."""
    field = db.query(Field).filter(Field.id == payload.field_id, Field.tenant_id == current_user.tenant_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field not found in tenant")

    idx = compute_vegetation_indices(
        red=payload.red_band,
        nir=payload.nir_band,
        blue=payload.blue_band,
        swir=payload.swir_band,
    )
    sat_clf = get_satellite_model()
    ml_class = sat_clf.classify(idx["ndvi"], idx["evi"], idx["ndwi"], payload.cloud_cover_pct)

    obs = SatelliteObservation(
        tenant_id=current_user.tenant_id,
        field_id=field.id,
        provider=payload.provider,
        ndvi=idx["ndvi"],
        evi=idx["evi"],
        ndwi=idx["ndwi"],
        cloud_cover_pct=payload.cloud_cover_pct,
        land_cover_class=ml_class,
        stress_index=idx["stress_index"],
    )
    db.add(obs)
    db.commit()
    db.refresh(obs)
    return SatelliteOut.model_validate(obs)


@router.get("/observations", response_model=PaginatedResponse[SatelliteOut])
def list_satellite_observations(
    field_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    paging: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SatelliteOut]:
    page, page_size = paging
    q = db.query(SatelliteObservation).filter(SatelliteObservation.tenant_id == current_user.tenant_id)
    if field_id:
        q = q.filter(SatelliteObservation.field_id == field_id)
    total = q.count()
    items = q.order_by(SatelliteObservation.captured_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(items=[SatelliteOut.model_validate(i) for i in items], total=total, page=page, page_size=page_size)


@router.get("/geospatial/nearby-fields")
def find_nearby_fields(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    radius_km: float = Query(default=50.0, gt=0, le=20000),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list:
    """Spatial proximity query across tenant fields using centroid coordinates."""
    fields = db.query(Field).filter(Field.tenant_id == current_user.tenant_id).all()
    results = []
    for f in fields:
        dist = haversine_km(lat, lon, f.centroid_lat, f.centroid_lon)
        if dist <= radius_km:
            results.append(
                {
                    "field_id": f.id,
                    "name": f.name,
                    "area_hectares": f.area_hectares,
                    "current_crop": f.current_crop,
                    "distance_km": dist,
                    "centroid": {"lat": f.centroid_lat, "lon": f.centroid_lon},
                }
            )
    return sorted(results, key=lambda item: item["distance_km"])


@router.get("/fields/{field_id}/timeseries")
def get_field_satellite_timeseries(
    field_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Return historical NDVI/EVI/NDWI series with delta and Z-score anomaly flags."""
    field = db.query(Field).filter(Field.id == field_id, Field.tenant_id == current_user.tenant_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field not found in tenant")
    return build_field_vegetation_timeseries(db=db, tenant_id=current_user.tenant_id, field_id=field.id)


@router.post("/fields/{field_id}/batch-ingest", status_code=status.HTTP_201_CREATED)
def batch_ingest_field_scenes(
    field_id: str,
    scenes: List[SatelliteSceneItem] = Body(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Ingest multi-date satellite scenes for a field and emit stress alerts."""
    field = db.query(Field).filter(Field.id == field_id, Field.tenant_id == current_user.tenant_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field not found in tenant")
    serialized = []
    for item in scenes:
        data = item.model_dump()
        if data.get("captured_at") is not None:
            data["captured_at"] = data["captured_at"].isoformat()
        serialized.append(data)
    return batch_ingest_satellite_scenes(db=db, tenant_id=current_user.tenant_id, field=field, scenes=serialized)


@router.get("/geospatial/compare")
def compare_fields_vegetation(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    """Compare latest vegetation indices and crop stress across all tenant fields."""
    return compare_tenant_fields_health(db=db, tenant_id=current_user.tenant_id)
