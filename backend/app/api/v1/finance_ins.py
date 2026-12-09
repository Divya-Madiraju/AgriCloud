"""Modules 18, 29, 30: Agricultural Finance, Insurance Risk Analytics & Government Subsidies."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, get_tenant_record_or_404, list_bounds_params
from backend.app.db.models.agriculture import Farm
from backend.app.db.models.iam import User
from backend.app.db.models.supply_finance import (
    FinancialTransaction,
    InsurancePolicy,
    SubsidyApplication,
    SubsidyScheme,
)
from backend.app.db.session import get_db
from backend.app.schemas.domain import FinanceTxCreate, InsuranceCreate
from ml.pipelines.market_finance import predict_farm_profitability

router = APIRouter(tags=["18, 29, 30. Finance, Insurance & Subsidies"])


@router.post("/finance/transactions", status_code=status.HTTP_201_CREATED)
def create_transaction(payload: FinanceTxCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    get_tenant_record_or_404(db, Farm, payload.farm_id, current_user.tenant_id, "Farm")
    row = FinancialTransaction(tenant_id=current_user.tenant_id, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "tx_type": row.tx_type, "category": row.category, "amount": row.amount, "currency": row.currency, "description": row.description}


@router.get("/finance/summary")
def finance_summary(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    txs = db.query(FinancialTransaction).filter(FinancialTransaction.tenant_id == current_user.tenant_id).all()
    income = sum(t.amount for t in txs if t.tx_type == "income")
    expense = sum(t.amount for t in txs if t.tx_type == "expense")
    return {
        "total_income_usd": round(income, 2),
        "total_expense_usd": round(expense, 2),
        "net_margin_usd": round(income - expense, 2),
        "transaction_count": len(txs),
        "transactions": [
            {"id": t.id, "tx_type": t.tx_type, "category": t.category, "amount": t.amount, "description": t.description}
            for t in txs[-25:]
        ],
    }


@router.get("/finance/profitability")
def estimate_profitability(
    area_hectares: float = Query(..., gt=0),
    expected_yield_t_ha: float = Query(..., gt=0),
    price_per_tonne: float = Query(..., gt=0),
    input_cost_per_ha: float = Query(..., ge=0),
    _current_user: User = Depends(get_current_user),
) -> dict:
    """Run Model 18 (Farm Profitability Prediction)."""
    return predict_farm_profitability(area_hectares, expected_yield_t_ha, price_per_tonne, input_cost_per_ha)


@router.post("/insurance/policies", status_code=status.HTTP_201_CREATED)
def create_insurance_policy(payload: InsuranceCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    farm = db.query(Farm).filter(Farm.id == payload.farm_id, Farm.tenant_id == current_user.tenant_id).first()
    if not farm:
        raise HTTPException(status_code=404, detail="Farm not found in tenant")

    # Compute risk score from elevation & irrigation infrastructure
    base_risk = 0.22 if farm.irrigation_source != "rainfed" else 0.42
    premium = round(payload.coverage_amount * base_risk * 0.12, 2)
    policy = InsurancePolicy(
        tenant_id=current_user.tenant_id,
        farm_id=farm.id,
        provider=payload.provider,
        coverage_type=payload.coverage_type,
        coverage_amount=payload.coverage_amount,
        premium_amount=premium,
        risk_score=base_risk,
    )
    db.add(policy)
    db.commit()
    db.refresh(policy)
    return {"id": policy.id, "farm_id": policy.farm_id, "provider": policy.provider, "coverage_amount": policy.coverage_amount, "premium_amount": policy.premium_amount, "risk_score": policy.risk_score, "status": policy.status}


@router.get("/insurance/policies")
def list_insurance_policies(
    current_user: User = Depends(get_current_user),
    bounds: tuple[int, int] = Depends(list_bounds_params),
    db: Session = Depends(get_db),
) -> list:
    limit, offset = bounds
    rows = (
        db.query(InsurancePolicy)
        .filter(InsurancePolicy.tenant_id == current_user.tenant_id)
        .order_by(InsurancePolicy.created_at.desc(), InsurancePolicy.id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [{"id": p.id, "farm_id": p.farm_id, "provider": p.provider, "coverage_type": p.coverage_type, "coverage_amount": p.coverage_amount, "premium_amount": p.premium_amount, "risk_score": p.risk_score, "status": p.status} for p in rows]


@router.get("/subsidies/schemes")
def list_subsidy_schemes(farm_id: str | None = Query(default=None), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list:
    schemes = db.query(SubsidyScheme).all()
    farm = db.query(Farm).filter(Farm.id == farm_id, Farm.tenant_id == current_user.tenant_id).first() if farm_id else None
    results = []
    for s in schemes:
        score = 0.85
        if farm:
            min_area = float(s.eligibility_rules.get("min_area_ha", 0.0))
            if farm.total_area_hectares < min_area:
                score = 0.25
            elif s.eligibility_rules.get("organic_preferred") and farm.organic_certified:
                score = 0.98
        results.append(
            {
                "id": s.id,
                "code": s.code,
                "title": s.title,
                "region": s.region,
                "max_grant_amount": s.max_grant_amount,
                "eligibility_score": score,
                "description": s.description,
            }
        )
    return results


@router.post("/subsidies/apply/{scheme_id}", status_code=status.HTTP_201_CREATED)
def apply_for_subsidy(scheme_id: str, farm_id: str = Query(...), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    scheme = db.query(SubsidyScheme).filter(SubsidyScheme.id == scheme_id).first()
    farm = db.query(Farm).filter(Farm.id == farm_id, Farm.tenant_id == current_user.tenant_id).first()
    if not scheme or not farm:
        raise HTTPException(status_code=404, detail="Scheme or Farm not found")
    app_row = SubsidyApplication(
        tenant_id=current_user.tenant_id,
        scheme_id=scheme.id,
        farm_id=farm.id,
        eligibility_score=0.90,
        status="submitted",
    )
    db.add(app_row)
    db.commit()
    db.refresh(app_row)
    return {"id": app_row.id, "scheme_id": scheme.id, "farm_id": farm.id, "status": app_row.status}
