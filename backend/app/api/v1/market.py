"""Module 16: Agricultural Market Intelligence & Price/Demand Forecasting."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, pagination_params
from backend.app.db.models.iam import User
from backend.app.db.models.intelligence import MarketPrice
from backend.app.db.session import get_db
from backend.app.schemas.common import PaginatedResponse
from backend.app.schemas.domain import MarketPriceCreate, MarketPriceOut
from ml.pipelines.market_finance import get_market_model

router = APIRouter(prefix="/market", tags=["16. Market Intelligence"])


@router.post("/prices", response_model=MarketPriceOut, status_code=status.HTTP_201_CREATED)
def record_market_price(
    payload: MarketPriceCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MarketPriceOut:
    row = MarketPrice(tenant_id=current_user.tenant_id, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return MarketPriceOut.model_validate(row)


@router.get("/prices", response_model=PaginatedResponse[MarketPriceOut])
def list_market_prices(
    commodity: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    paging: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
) -> PaginatedResponse[MarketPriceOut]:
    page, page_size = paging
    q = db.query(MarketPrice).filter(MarketPrice.tenant_id == current_user.tenant_id)
    if commodity:
        q = q.filter(MarketPrice.commodity == commodity.lower())
    total = q.count()
    items = q.order_by(MarketPrice.recorded_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(items=[MarketPriceOut.model_validate(i) for i in items], total=total, page=page, page_size=page_size)


@router.get("/forecast/{commodity}")
def forecast_commodity_price(
    commodity: str,
    horizon_days: int = Query(default=14, ge=1, le=90),
    _current_user: User = Depends(get_current_user),
) -> dict:
    """Run Models 08 & 17 (Commodity Price & Demand Forecasting)."""
    model = get_market_model()
    return model.forecast(commodity=commodity, horizon_days=horizon_days)
