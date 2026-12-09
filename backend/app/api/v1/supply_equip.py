"""Modules 17 & 28: Supply Chain, Inventory, Orders & Equipment Resource Management."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, get_tenant_record_or_404, list_bounds_params
from backend.app.db.models.agriculture import Farm
from backend.app.db.models.iam import User
from backend.app.db.models.supply_finance import EquipmentAsset, InventoryItem, Supplier, SupplyOrder
from backend.app.db.session import get_db
from backend.app.schemas.domain import EquipmentCreate, InventoryCreate, OrderCreate, SupplierCreate

router = APIRouter(tags=["17 & 28. Supply Chain & Equipment"])


@router.post("/supply/suppliers", status_code=status.HTTP_201_CREATED)
def create_supplier(payload: SupplierCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    row = Supplier(tenant_id=current_user.tenant_id, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "name": row.name, "category": row.category, "region": row.region, "contact_email": row.contact_email, "rating": row.rating}


@router.get("/supply/suppliers")
def list_suppliers(
    current_user: User = Depends(get_current_user),
    bounds: tuple[int, int] = Depends(list_bounds_params),
    db: Session = Depends(get_db),
) -> list:
    limit, offset = bounds
    rows = (
        db.query(Supplier)
        .filter(Supplier.tenant_id == current_user.tenant_id)
        .order_by(Supplier.name.asc(), Supplier.id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [{"id": r.id, "name": r.name, "category": r.category, "region": r.region, "contact_email": r.contact_email, "rating": r.rating} for r in rows]


@router.post("/supply/inventory", status_code=status.HTTP_201_CREATED)
def add_inventory(payload: InventoryCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    get_tenant_record_or_404(db, Supplier, payload.supplier_id, current_user.tenant_id, "Supplier")
    row = InventoryItem(tenant_id=current_user.tenant_id, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "sku": row.sku, "name": row.name, "quantity": row.quantity, "unit": row.unit, "unit_price": row.unit_price, "low_stock": row.quantity <= row.reorder_threshold}


@router.get("/supply/inventory")
def list_inventory(
    current_user: User = Depends(get_current_user),
    bounds: tuple[int, int] = Depends(list_bounds_params),
    db: Session = Depends(get_db),
) -> list:
    limit, offset = bounds
    rows = (
        db.query(InventoryItem)
        .filter(InventoryItem.tenant_id == current_user.tenant_id)
        .order_by(InventoryItem.sku.asc(), InventoryItem.id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [{"id": r.id, "sku": r.sku, "name": r.name, "category": r.category, "quantity": r.quantity, "unit": r.unit, "unit_price": r.unit_price, "low_stock": r.quantity <= r.reorder_threshold} for r in rows]


@router.post("/supply/orders", status_code=status.HTTP_201_CREATED)
def create_order(payload: OrderCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    get_tenant_record_or_404(db, Supplier, payload.supplier_id, current_user.tenant_id, "Supplier")
    row = SupplyOrder(tenant_id=current_user.tenant_id, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "item_name": row.item_name, "quantity": row.quantity, "total_amount": row.total_amount, "status": row.status}


@router.get("/supply/orders")
def list_orders(
    current_user: User = Depends(get_current_user),
    bounds: tuple[int, int] = Depends(list_bounds_params),
    db: Session = Depends(get_db),
) -> list:
    limit, offset = bounds
    rows = (
        db.query(SupplyOrder)
        .filter(SupplyOrder.tenant_id == current_user.tenant_id)
        .order_by(SupplyOrder.created_at.desc(), SupplyOrder.id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [{"id": r.id, "item_name": r.item_name, "quantity": r.quantity, "total_amount": r.total_amount, "status": r.status} for r in rows]


@router.post("/equipment", status_code=status.HTTP_201_CREATED)
def register_equipment(payload: EquipmentCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    get_tenant_record_or_404(db, Farm, payload.farm_id, current_user.tenant_id, "Farm")
    row = EquipmentAsset(tenant_id=current_user.tenant_id, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "name": row.name, "equipment_type": row.equipment_type, "hours_operated": row.hours_operated, "status": row.status}


@router.get("/equipment")
def list_equipment(
    current_user: User = Depends(get_current_user),
    bounds: tuple[int, int] = Depends(list_bounds_params),
    db: Session = Depends(get_db),
) -> list:
    limit, offset = bounds
    rows = (
        db.query(EquipmentAsset)
        .filter(EquipmentAsset.tenant_id == current_user.tenant_id)
        .order_by(EquipmentAsset.name.asc(), EquipmentAsset.id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [{"id": r.id, "name": r.name, "equipment_type": r.equipment_type, "hours_operated": r.hours_operated, "status": r.status} for r in rows]
