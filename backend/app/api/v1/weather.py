"""Module 06: Weather Intelligence & Climate Risk Prediction."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, get_tenant_record_or_404, pagination_params
from backend.app.db.models.agriculture import Farm
from backend.app.db.models.iam import User
from backend.app.db.models.operations import WeatherObservation
from backend.app.db.models.platform import Notification
from backend.app.db.session import get_db
from backend.app.schemas.common import PaginatedResponse
from backend.app.schemas.domain import WeatherIngestRequest, WeatherOut
from ml.pipelines.yield_weather import get_weather_risk_model

router = APIRouter(prefix="/weather", tags=["06. Weather Intelligence"])


@router.post("/observations", response_model=WeatherOut, status_code=status.HTTP_201_CREATED)
def ingest_weather(
    payload: WeatherIngestRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WeatherOut:
    """Ingest weather observation and run Model 07 (Weather Risk Prediction)."""
    get_tenant_record_or_404(db, Farm, payload.farm_id, current_user.tenant_id, "Farm")
    model = get_weather_risk_model()
    risk = model.predict(
        temperature_c=payload.temperature_c,
        humidity_pct=payload.humidity_pct,
        rainfall_mm=payload.rainfall_mm,
        wind_speed_kmh=payload.wind_speed_kmh,
    )
    obs = WeatherObservation(
        tenant_id=current_user.tenant_id,
        risk_level=risk["risk_level"],
        risk_type=risk["risk_type"],
        **payload.model_dump(),
    )
    db.add(obs)

    if risk["risk_level"] == "high":
        db.add(
            Notification(
                tenant_id=current_user.tenant_id,
                user_id=current_user.id,
                title=f"High Weather Risk: {risk['risk_type'].title()}",
                message=f"Alert in {payload.region}: temp={payload.temperature_c}C, rain={payload.rainfall_mm}mm.",
                severity="critical",
            )
        )

    db.commit()
    db.refresh(obs)
    return WeatherOut.model_validate(obs)


@router.get("/observations", response_model=PaginatedResponse[WeatherOut])
def list_weather(
    region: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    paging: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
) -> PaginatedResponse[WeatherOut]:
    page, page_size = paging
    q = db.query(WeatherObservation).filter(WeatherObservation.tenant_id == current_user.tenant_id)
    if region:
        q = q.filter(WeatherObservation.region == region)
    total = q.count()
    items = q.order_by(WeatherObservation.observed_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[WeatherOut.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )
