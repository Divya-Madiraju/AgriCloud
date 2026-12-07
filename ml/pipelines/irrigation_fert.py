"""MODELS 09 & 10: Smart Irrigation Optimization (ET0 + ML) & Fertilizer NPK Recommendation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split

CROP_KC = {
    "rice": 1.15,
    "wheat": 1.05,
    "maize": 1.10,
    "soybean": 1.00,
    "cotton": 1.12,
    "tomato": 1.08,
    "potato": 1.05,
    "sugarcane": 1.25,
}

CROP_NPK_TARGETS = {
    "rice": (120.0, 60.0, 45.0),
    "wheat": (120.0, 60.0, 40.0),
    "maize": (135.0, 65.0, 50.0),
    "soybean": (35.0, 75.0, 60.0),
    "cotton": (110.0, 55.0, 55.0),
    "tomato": (140.0, 80.0, 120.0),
    "potato": (130.0, 85.0, 130.0),
    "sugarcane": (200.0, 80.0, 100.0),
}


def compute_hargreaves_et0(temperature_c: float, humidity_pct: float, wind_speed_kmh: float) -> float:
    """Estimate reference evapotranspiration (mm/day) from temperature, humidity, and wind."""
    vpd_factor = max(0.2, (100.0 - humidity_pct) / 55.0)
    wind_factor = 1.0 + 0.015 * min(wind_speed_kmh, 40.0)
    et0 = max(1.2, (0.19 * max(temperature_c, 2.0) + 1.1) * vpd_factor * wind_factor)
    return round(float(et0), 2)


@dataclass
class IrrigationOptimizationModel:
    reg: GradientBoostingRegressor
    metrics: Dict[str, Any]
    version: str = "irrigation-opt-gbm-v1.0.0"

    @classmethod
    def train(cls, seed: int = 42) -> "IrrigationOptimizationModel":
        rng = np.random.default_rng(seed)
        n = 800
        et0 = rng.uniform(2.0, 9.5, n)
        kc = rng.uniform(0.75, 1.25, n)
        moisture = rng.uniform(10.0, 55.0, n)
        rain = rng.uniform(0.0, 25.0, n)

        deficit = np.maximum(0.0, (34.0 - moisture) * 0.45)
        water_mm = np.maximum(0.0, et0 * kc + deficit - 0.75 * rain + rng.normal(0, 0.5, n))

        X = np.column_stack([et0, kc, moisture, rain])
        X_tr, X_te, y_tr, y_te = train_test_split(X, water_mm, test_size=0.2, random_state=seed)
        reg = GradientBoostingRegressor(random_state=seed)
        reg.fit(X_tr, y_tr)
        preds = reg.predict(X_te)
        return cls(
            reg=reg,
            metrics={
                "mae_mm": round(float(mean_absolute_error(y_te, preds)), 3),
                "r2": round(float(r2_score(y_te, preds)), 4),
                "dataset_provenance": "synthetic_evapotranspiration_simulation",
            },
        )

    def recommend(
        self,
        crop_name: str,
        temperature_c: float,
        humidity_pct: float,
        wind_speed_kmh: float,
        soil_moisture_pct: float,
        rainfall_forecast_mm: float,
        method: str = "drip",
    ) -> Dict[str, Any]:
        et0 = compute_hargreaves_et0(temperature_c, humidity_pct, wind_speed_kmh)
        kc = CROP_KC.get(crop_name.lower(), 1.05)
        pred_mm = float(max(0.0, self.reg.predict([[et0, kc, soil_moisture_pct, rainfall_forecast_mm]])[0]))
        efficiency = 0.92 if method == "drip" else (0.78 if method == "sprinkler" else 0.60)
        gross_mm = round(pred_mm / efficiency, 2)
        duration_min = int(round(gross_mm * (6.5 if method == "drip" else 4.0)))
        rationale = (
            f"ET0={et0} mm/day, Kc={kc} for {crop_name}, soil moisture={soil_moisture_pct}%, "
            f"effective rain={rainfall_forecast_mm} mm, {method} efficiency={int(efficiency * 100)}%."
        )
        return {
            "et0_mm_day": et0,
            "recommended_water_mm": gross_mm,
            "duration_minutes": max(0, duration_min),
            "rationale": rationale,
        }


@dataclass
class FertilizerRecommendationModel:
    """MODEL 10: Nutrient Balance & ML-Adjusted NPK Prescription."""

    version: str = "fert-npk-v1.0.0"

    def recommend(
        self,
        crop_name: str,
        soil_n: float,
        soil_p: float,
        soil_k: float,
        ph: float,
        target_yield_t_ha: float = 5.0,
    ) -> Dict[str, Any]:
        base_n, base_p, base_k = CROP_NPK_TARGETS.get(crop_name.lower(), (110.0, 55.0, 50.0))
        yield_multiplier = float(np.clip(target_yield_t_ha / 5.0, 0.7, 1.6))
        ph_efficiency = 0.85 if ph < 5.5 or ph > 7.8 else 1.0

        req_n = max(10.0, round((base_n * yield_multiplier - 0.45 * soil_n) / ph_efficiency, 1))
        req_p = max(5.0, round((base_p * yield_multiplier - 0.35 * soil_p) / ph_efficiency, 1))
        req_k = max(5.0, round((base_k * yield_multiplier - 0.30 * soil_k) / ph_efficiency, 1))

        if req_n > req_p and req_n > req_k:
            blend = "Urea (46-0-0) + DAP (18-46-0) + MOP (0-0-60)"
        else:
            blend = "NPK Complex (19-19-19) + Potassium Sulfate"

        return {
            "nitrogen_kg_ha": req_n,
            "phosphorus_kg_ha": req_p,
            "potassium_kg_ha": req_k,
            "product_blend": blend,
            "rationale": f"Balanced against soil N={soil_n}, P={soil_p}, K={soil_k}, pH={ph} for target {target_yield_t_ha} t/ha.",
        }


_CACHED_IRR: IrrigationOptimizationModel | None = None
_CACHED_FERT: FertilizerRecommendationModel | None = None


def get_irrigation_model() -> IrrigationOptimizationModel:
    global _CACHED_IRR
    if _CACHED_IRR is None:
        _CACHED_IRR = IrrigationOptimizationModel.train()
    return _CACHED_IRR


def get_fertilizer_model() -> FertilizerRecommendationModel:
    global _CACHED_FERT
    if _CACHED_FERT is None:
        _CACHED_FERT = FertilizerRecommendationModel()
    return _CACHED_FERT
