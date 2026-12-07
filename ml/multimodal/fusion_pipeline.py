"""Multimodal Agricultural Fusion Model (Satellite + Weather + Soil + IoT + Crop History + Market)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestClassifier
from sklearn.metrics import accuracy_score, mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy.orm import Session

from backend.app.db.models.agriculture import Field
from backend.app.db.models.intelligence import HarvestRecord, MarketPrice, SatelliteObservation
from backend.app.db.models.warehouse import FactAgriObservation
from data_engineering.feature_store.store import get_online_features, materialize_field_features

MULTIMODAL_FEATURES = [
    # Satellite / Vegetation
    "ndvi_mean",
    "ndvi_delta",
    "evi",
    # Weather / Climate
    "avg_temp_c",
    "rainfall_mm",
    "gdd_accumulated",
    # Soil
    "soil_n",
    "soil_p",
    "soil_k",
    "soil_ph",
    "soil_suitability",
    # IoT
    "iot_moisture_avg_pct",
    # Farm/Crop history
    "area_hectares",
    "historical_yield_t_ha",
    # Market
    "market_price_usd",
    "demand_index",
    # Derived cross-modal interaction features
    "spectral_moisture_index",
    "nutrient_balance_ratio",
    "thermal_stress_index",
]


def compute_cross_modal_features(raw: Dict[str, float]) -> Dict[str, float]:
    """Compute domain-coupled interactions across satellite, soil, weather, and IoT sensors."""
    ndvi = float(raw.get("ndvi_mean", 0.55))
    moisture = float(raw.get("iot_moisture_avg_pct", 28.0))
    temp = float(raw.get("avg_temp_c", 25.0))
    n = float(raw.get("soil_n", 75.0))
    p = float(raw.get("soil_p", 45.0))
    k = float(raw.get("soil_k", 45.0))

    spectral_moisture = ndvi * (moisture / 40.0)
    nutrient_balance = min(n / 100.0, 1.5) * 0.40 + min(p / 50.0, 1.5) * 0.30 + min(k / 50.0, 1.5) * 0.30
    thermal_stress = max(0.0, temp - 32.0) * max(0.2, 1.0 - moisture / 60.0)

    out = dict(raw)
    out["spectral_moisture_index"] = round(spectral_moisture, 4)
    out["nutrient_balance_ratio"] = round(nutrient_balance, 4)
    out["thermal_stress_index"] = round(thermal_stress, 4)
    return out


def generate_multimodal_dataset(n_samples: int = 900, seed: int = 42) -> pd.DataFrame:
    """Generate aligned 6-modality agronomic simulation dataset with strict schema typing."""
    rng = np.random.default_rng(seed)
    rows: List[Dict[str, Any]] = []

    for _ in range(n_samples):
        ndvi_mean = float(np.clip(rng.normal(0.62, 0.14), 0.15, 0.94))
        ndvi_delta = float(np.clip(rng.normal(0.02, 0.08), -0.30, 0.30))
        evi = float(np.clip(ndvi_mean * 0.78 + rng.normal(0, 0.04), 0.10, 0.85))
        avg_temp = float(np.clip(rng.normal(25.5, 5.2), 8.0, 43.0))
        rainfall = float(np.clip(rng.normal(135.0, 55.0), 5.0, 340.0))
        gdd = float(np.clip(rng.normal(1550.0, 260.0), 700.0, 2400.0))
        soil_n = float(np.clip(rng.normal(85.0, 28.0), 10.0, 180.0))
        soil_p = float(np.clip(rng.normal(48.0, 16.0), 5.0, 120.0))
        soil_k = float(np.clip(rng.normal(52.0, 18.0), 8.0, 140.0))
        soil_ph = float(np.clip(rng.normal(6.5, 0.75), 4.2, 8.8))
        soil_suit = float(np.clip(rng.normal(72.0, 15.0), 20.0, 99.0))
        moisture = float(np.clip(rng.normal(30.0, 8.5), 8.0, 58.0))
        area = float(np.clip(rng.uniform(2.0, 65.0), 1.0, 100.0))
        hist_yield = float(np.clip(rng.normal(4.8, 1.3), 1.2, 10.5))
        price = float(np.clip(rng.normal(295.0, 48.0), 150.0, 520.0))
        demand = float(np.clip(rng.normal(1.05, 0.18), 0.65, 1.60))

        base = {
            "ndvi_mean": ndvi_mean,
            "ndvi_delta": ndvi_delta,
            "evi": evi,
            "avg_temp_c": avg_temp,
            "rainfall_mm": rainfall,
            "gdd_accumulated": gdd,
            "soil_n": soil_n,
            "soil_p": soil_p,
            "soil_k": soil_k,
            "soil_ph": soil_ph,
            "soil_suitability": soil_suit,
            "iot_moisture_avg_pct": moisture,
            "area_hectares": area,
            "historical_yield_t_ha": hist_yield,
            "market_price_usd": price,
            "demand_index": demand,
        }
        enriched = compute_cross_modal_features(base)

        ph_penalty = abs(soil_ph - 6.6) * 0.45
        yield_val = (
            1.4
            + 3.6 * enriched["spectral_moisture_index"]
            + 1.35 * enriched["nutrient_balance_ratio"]
            + 0.42 * hist_yield
            + 0.015 * soil_suit
            - 0.25 * enriched["thermal_stress_index"]
            - ph_penalty
            + rng.normal(0, 0.28)
        )
        enriched["target_yield_t_ha"] = round(float(np.clip(yield_val, 0.5, 14.0)), 3)

        if enriched["thermal_stress_index"] > 2.2 or ndvi_mean < 0.36 or moisture < 15.0:
            risk = "high_stress"
        elif enriched["thermal_stress_index"] > 0.7 or ndvi_delta < -0.08:
            risk = "moderate_stress"
        else:
            risk = "optimal"
        enriched["risk_tier"] = risk
        rows.append(enriched)

    return pd.DataFrame(rows)


@dataclass
class MultimodalFusionModel:
    yield_pipeline: Pipeline
    risk_pipeline: Pipeline
    metrics: Dict[str, Any]
    feature_importance: Dict[str, float]
    residual_std: float
    version: str = "multimodal-fusion-v1.0.0"

    @classmethod
    def train(cls, seed: int = 42, test_size: float = 0.2) -> "MultimodalFusionModel":
        """Train leak-free scaled multimodal regression + risk classifiers strictly on X_train."""
        df = generate_multimodal_dataset(n_samples=900, seed=seed)
        X = df[MULTIMODAL_FEATURES].values
        y_yield = df["target_yield_t_ha"].values
        y_risk = df["risk_tier"].values

        X_tr, X_te, yy_tr, yy_te, yr_tr, yr_te = train_test_split(
            X, y_yield, y_risk, test_size=test_size, random_state=seed, stratify=y_risk
        )

        # Pipelines guarantee scaler fit strictly inside X_train without test leakage
        y_pipe = Pipeline(
            [
                ("scaler", StandardScaler()),
                ("reg", GradientBoostingRegressor(n_estimators=110, random_state=seed)),
            ]
        )
        y_pipe.fit(X_tr, yy_tr)
        yy_pred = y_pipe.predict(X_te)
        residual_std = float(np.std(yy_te - yy_pred))

        r_pipe = Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", RandomForestClassifier(n_estimators=90, random_state=seed)),
            ]
        )
        r_pipe.fit(X_tr, yr_tr)
        yr_pred = r_pipe.predict(X_te)

        reg_est: GradientBoostingRegressor = y_pipe.named_steps["reg"]
        imp = {col: round(float(w), 4) for col, w in zip(MULTIMODAL_FEATURES, reg_est.feature_importances_)}

        return cls(
            yield_pipeline=y_pipe,
            risk_pipeline=r_pipe,
            residual_std=residual_std,
            feature_importance=imp,
            metrics={
                "yield_r2": round(float(r2_score(yy_te, yy_pred)), 4),
                "yield_mae_t_ha": round(float(mean_absolute_error(yy_te, yy_pred)), 4),
                "risk_accuracy": round(float(accuracy_score(yr_te, yr_pred)), 4),
                "train_samples": int(len(X_tr)),
                "test_samples": int(len(X_te)),
                "dataset_provenance": "synthetic_multimodal_agronomic_simulation",
            },
        )

    def predict(self, raw_inputs: Dict[str, float]) -> Dict[str, Any]:
        enriched = compute_cross_modal_features(raw_inputs)
        vec = np.array([[float(enriched.get(col, 0.0)) for col in MULTIMODAL_FEATURES]])

        pred_y = float(np.clip(self.yield_pipeline.predict(vec)[0], 0.4, 25.0))
        margin = 1.64 * max(self.residual_std, 0.25)

        risk_probs = self.risk_pipeline.predict_proba(vec)[0]
        r_idx = int(np.argmax(risk_probs))
        risk_tier = str(self.risk_pipeline.classes_[r_idx])
        risk_conf = round(float(risk_probs[r_idx]), 4)

        area = max(0.1, float(enriched.get("area_hectares", 10.0)))
        price = float(enriched.get("market_price_usd", 280.0))
        projected_gross_usd = round(pred_y * area * price, 2)

        return {
            "predicted_yield_t_ha": round(pred_y, 2),
            "confidence_low_t_ha": round(max(0.2, pred_y - margin), 2),
            "confidence_high_t_ha": round(pred_y + margin, 2),
            "risk_tier": risk_tier,
            "risk_confidence": risk_conf,
            "projected_gross_revenue_usd": projected_gross_usd,
            "cross_modal_indices": {
                "spectral_moisture_index": enriched["spectral_moisture_index"],
                "nutrient_balance_ratio": enriched["nutrient_balance_ratio"],
                "thermal_stress_index": enriched["thermal_stress_index"],
            },
            "feature_importance": self.feature_importance,
            "model_version": self.version,
        }


_CACHED_MULTIMODAL: MultimodalFusionModel | None = None


def get_multimodal_model() -> MultimodalFusionModel:
    global _CACHED_MULTIMODAL
    if _CACHED_MULTIMODAL is None:
        _CACHED_MULTIMODAL = MultimodalFusionModel.train()
    return _CACHED_MULTIMODAL


def predict_multimodal_from_db(db: Session, tenant_id: str, field: Field) -> Dict[str, Any]:
    """Assemble live multimodal vector from Feature Store, Warehouse, Satellite, Harvest & Market tables."""
    fs = get_online_features(db, tenant_id, field.id)
    if not fs:
        rec = materialize_field_features(db, tenant_id, field)
        fs_feats = dict(rec.features)
        fs_ver = rec.version
    else:
        fs_feats = dict(fs["features"])
        fs_ver = fs["version"]

    latest_sat = (
        db.query(SatelliteObservation)
        .filter(SatelliteObservation.tenant_id == tenant_id, SatelliteObservation.field_id == field.id)
        .order_by(SatelliteObservation.captured_at.desc())
        .first()
    )
    latest_harvest = (
        db.query(HarvestRecord)
        .filter(HarvestRecord.tenant_id == tenant_id, HarvestRecord.field_id == field.id, HarvestRecord.actual_yield_tonnes.isnot(None))
        .order_by(HarvestRecord.created_at.desc())
        .first()
    )
    wh_fact = (
        db.query(FactAgriObservation)
        .filter(FactAgriObservation.tenant_id == tenant_id, FactAgriObservation.field_id == field.id)
        .order_by(FactAgriObservation.created_at.desc())
        .first()
    )
    crop = (field.current_crop or "wheat").lower()
    mkt = (
        db.query(MarketPrice)
        .filter(MarketPrice.tenant_id == tenant_id, MarketPrice.commodity.ilike(crop))
        .order_by(MarketPrice.recorded_at.desc())
        .first()
    )

    hist_y = 4.6
    if latest_harvest and latest_harvest.actual_yield_tonnes:
        hist_y = float(latest_harvest.actual_yield_tonnes) / max(1.0, field.area_hectares)
    elif wh_fact and wh_fact.predicted_yield_t_ha:
        hist_y = float(wh_fact.predicted_yield_t_ha)

    assembled = {
        "ndvi_mean": float(fs_feats.get("ndvi_mean", 0.58)),
        "ndvi_delta": float(fs_feats.get("ndvi_delta", 0.0)),
        "evi": float(latest_sat.evi if latest_sat else fs_feats.get("ndvi_mean", 0.58) * 0.78),
        "avg_temp_c": float(fs_feats.get("avg_temp_c", 25.0)),
        "rainfall_mm": float(fs_feats.get("rainfall_mm", 120.0)),
        "gdd_accumulated": 1550.0,
        "soil_n": float(fs_feats.get("soil_n", 75.0)),
        "soil_p": float(fs_feats.get("soil_p", 45.0)),
        "soil_k": float(fs_feats.get("soil_k", 45.0)),
        "soil_ph": float(fs_feats.get("soil_ph", 6.5)),
        "soil_suitability": float(fs_feats.get("soil_suitability", 65.0)),
        "iot_moisture_avg_pct": float(fs_feats.get("iot_moisture_avg_pct", 28.0)),
        "area_hectares": float(field.area_hectares),
        "historical_yield_t_ha": round(hist_y, 2),
        "market_price_usd": float(mkt.price_per_tonne if mkt else 290.0),
        "demand_index": float(mkt.demand_index if mkt else 1.05),
    }

    model = get_multimodal_model()
    prediction = model.predict(assembled)
    prediction["field_id"] = field.id
    prediction["field_name"] = field.name
    prediction["crop_name"] = field.current_crop or "unassigned"
    prediction["feature_store_version"] = fs_ver
    prediction["modalities_integrated"] = ["satellite", "weather", "soil", "iot_sensors", "farm_history", "market"]
    return prediction
