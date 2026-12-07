"""Module 02: Farmer Management Router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, pagination_params
from backend.app.db.models.agriculture import FarmerProfile
from backend.app.db.models.iam import User
from backend.app.db.session import get_db
from backend.app.schemas.agriculture import FarmerCreate, FarmerOut
from backend.app.schemas.common import PaginatedResponse
from backend.app.services.audit_service import record_audit

router = APIRouter(prefix="/farmers", tags=["02. Farmer Management"])


@router.post("", response_model=FarmerOut, status_code=status.HTTP_201_CREATED)
def create_farmer(
    payload: FarmerCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FarmerOut:
    farmer = FarmerProfile(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        **payload.model_dump(),
    )
    db.add(farmer)
    db.flush()
    record_audit(
        db,
        tenant_id=current_user.tenant_id,
        actor_user_id=current_user.id,
        action="farmer.created",
        resource_type="farmer",
        resource_id=farmer.id,
    )
    db.commit()
    db.refresh(farmer)
    return FarmerOut.model_validate(farmer)


@router.get("", response_model=PaginatedResponse[FarmerOut])
def list_farmers(
    region: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    paging: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
) -> PaginatedResponse[FarmerOut]:
    page, page_size = paging
    q = db.query(FarmerProfile).filter(FarmerProfile.tenant_id == current_user.tenant_id)
    if region:
        q = q.filter(FarmerProfile.region == region)
    total = q.count()
    items = q.order_by(FarmerProfile.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[FarmerOut.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{farmer_id}", response_model=FarmerOut)
def get_farmer(
    farmer_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FarmerOut:
    farmer = db.query(FarmerProfile).filter(
        FarmerProfile.id == farmer_id,
        FarmerProfile.tenant_id == current_user.tenant_id,
    ).first()
    if not farmer:
        raise HTTPException(status_code=404, detail="Farmer not found")
    return FarmerOut.model_validate(farmer)
