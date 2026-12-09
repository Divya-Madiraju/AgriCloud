"""Module 03: Farm, Field (GeoJSON Polygon), and Crop Cycle Management."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, get_tenant_record_or_404, pagination_params
from backend.app.core.cache import GLOBAL_CACHE
from backend.app.db.models.agriculture import CropCycle, Farm, FarmerProfile, Field
from backend.app.db.models.iam import User
from backend.app.db.session import get_db
from backend.app.schemas.agriculture import (
    CropCycleCreate,
    CropCycleOut,
    FarmCreate,
    FarmOut,
    FieldCreate,
    FieldOut,
)
from backend.app.schemas.common import PaginatedResponse
from backend.app.services.audit_service import record_audit
from backend.app.services.geo_service import (
    compute_centroid,
    compute_polygon_area_hectares,
    validate_polygon_geojson,
)

router = APIRouter(tags=["03. Farm & Field Management"])


@router.post("/farms", response_model=FarmOut, status_code=status.HTTP_201_CREATED)
def create_farm(
    payload: FarmCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FarmOut:
    get_tenant_record_or_404(db, FarmerProfile, payload.farmer_id, current_user.tenant_id, "Farmer")
    farm = Farm(
        tenant_id=current_user.tenant_id,
        owner_user_id=current_user.id,
        **payload.model_dump(),
    )
    db.add(farm)
    db.flush()
    record_audit(
        db,
        tenant_id=current_user.tenant_id,
        actor_user_id=current_user.id,
        action="farm.created",
        resource_type="farm",
        resource_id=farm.id,
        details={"name": farm.name, "area_ha": farm.total_area_hectares},
    )
    db.commit()
    db.refresh(farm)
    GLOBAL_CACHE.invalidate_prefix(f"ent:portfolio:{current_user.tenant_id}")
    GLOBAL_CACHE.invalidate_prefix(f"ent:compare:{current_user.tenant_id}")
    return FarmOut.model_validate(farm)


@router.get("/farms", response_model=PaginatedResponse[FarmOut])
def list_farms(
    region: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    paging: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
) -> PaginatedResponse[FarmOut]:
    page, page_size = paging
    q = db.query(Farm).filter(Farm.tenant_id == current_user.tenant_id)
    if region:
        q = q.filter(Farm.region == region)
    total = q.count()
    items = q.order_by(Farm.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[FarmOut.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/farms/{farm_id}", response_model=FarmOut)
def get_farm(
    farm_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FarmOut:
    farm = db.query(Farm).filter(Farm.id == farm_id, Farm.tenant_id == current_user.tenant_id).first()
    if not farm:
        raise HTTPException(status_code=404, detail="Farm not found")
    return FarmOut.model_validate(farm)


@router.post("/fields", response_model=FieldOut, status_code=status.HTTP_201_CREATED)
def create_field(
    payload: FieldCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FieldOut:
    farm = db.query(Farm).filter(
        Farm.id == payload.farm_id,
        Farm.tenant_id == current_user.tenant_id,
    ).first()
    if not farm:
        raise HTTPException(status_code=404, detail="Parent farm not found in tenant")

    ring = validate_polygon_geojson(payload.boundary_geojson)
    calc_area = payload.area_hectares or compute_polygon_area_hectares(ring)
    c_lat, c_lon = compute_centroid(ring)

    field = Field(
        tenant_id=current_user.tenant_id,
        farm_id=farm.id,
        name=payload.name,
        area_hectares=calc_area,
        soil_type=payload.soil_type,
        slope_degrees=payload.slope_degrees,
        drainage_class=payload.drainage_class,
        boundary_geojson=payload.boundary_geojson,
        centroid_lat=c_lat,
        centroid_lon=c_lon,
        current_crop=payload.current_crop,
    )
    db.add(field)
    db.flush()
    record_audit(
        db,
        tenant_id=current_user.tenant_id,
        actor_user_id=current_user.id,
        action="field.created",
        resource_type="field",
        resource_id=field.id,
        details={"farm_id": farm.id, "area_ha": calc_area},
    )
    db.commit()
    db.refresh(field)
    return FieldOut.model_validate(field)


@router.get("/fields", response_model=PaginatedResponse[FieldOut])
def list_fields(
    farm_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    paging: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
) -> PaginatedResponse[FieldOut]:
    page, page_size = paging
    q = db.query(Field).filter(Field.tenant_id == current_user.tenant_id)
    if farm_id:
        q = q.filter(Field.farm_id == farm_id)
    total = q.count()
    items = q.order_by(Field.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[FieldOut.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/crop-cycles", response_model=CropCycleOut, status_code=status.HTTP_201_CREATED)
def create_crop_cycle(
    payload: CropCycleCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CropCycleOut:
    field = db.query(Field).filter(Field.id == payload.field_id, Field.tenant_id == current_user.tenant_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field not found")

    cycle = CropCycle(tenant_id=current_user.tenant_id, **payload.model_dump())
    field.current_crop = payload.crop_name
    db.add(cycle)
    db.commit()
    db.refresh(cycle)
    return CropCycleOut.model_validate(cycle)


@router.get("/crop-cycles", response_model=PaginatedResponse[CropCycleOut])
def list_crop_cycles(
    field_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    paging: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CropCycleOut]:
    page, page_size = paging
    q = db.query(CropCycle).filter(CropCycle.tenant_id == current_user.tenant_id)
    if field_id:
        q = q.filter(CropCycle.field_id == field_id)
    total = q.count()
    items = q.order_by(CropCycle.sowing_date.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[CropCycleOut.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )
