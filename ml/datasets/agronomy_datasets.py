"""Transparently labeled synthetic/public-reference-inspired agronomy datasets.

Every dataset generator explicitly declares its provenance (`synthetic_agronomic_simulation`)
and uses deterministic seeds for reproducible training, validation, and testing.
"""

from __future__ import annotations

from typing import Dict, Tuple

import numpy as np
import pandas as pd

CROP_PROFILES: Dict[str, Dict[str, Tuple[float, float]]] = {
    "rice": {"N": (80, 12), "P": (48, 8), "K": (42, 7), "temp": (24.5, 3.0), "hum": (82, 5), "ph": (6.4, 0.4), "rain": (220, 35)},
    "wheat": {"N": (95, 14), "P": (55, 8), "K": (45, 7), "temp": (18.5, 3.0), "hum": (58, 7), "ph": (6.7, 0.4), "rain": (85, 20)},
    "maize": {"N": (105, 15), "P": (50, 9), "K": (48, 8), "temp": (23.0, 3.5), "hum": (66, 7), "ph": (6.5, 0.4), "rain": (110, 25)},
    "soybean": {"N": (40, 8), "P": (60, 9), "K": (55, 8), "temp": (25.0, 2.5), "hum": (68, 6), "ph": (6.4, 0.35), "rain": (130, 25)},
    "cotton": {"N": (115, 14), "P": (45, 8), "K": (52, 8), "temp": (28.0, 3.0), "hum": (55, 7), "ph": (7.1, 0.4), "rain": (95, 20)},
    "chickpea": {"N": (35, 7), "P": (65, 9), "K": (75, 10), "temp": (20.0, 2.5), "hum": (42, 7), "ph": (7.0, 0.4), "rain": (65, 15)},
    "coffee": {"N": (100, 14), "P": (30, 6), "K": (32, 6), "temp": (21.0, 2.0), "hum": (74, 6), "ph": (5.8, 0.35), "rain": (175, 30)},
    "tomato": {"N": (90, 12), "P": (58, 8), "K": (68, 10), "temp": (24.0, 2.5), "hum": (65, 6), "ph": (6.3, 0.3), "rain": (95, 20)},
    "potato": {"N": (85, 12), "P": (62, 8), "K": (85, 10), "temp": (17.5, 2.5), "hum": (72, 6), "ph": (5.8, 0.35), "rain": (105, 20)},
    "sugarcane": {"N": (130, 15), "P": (52, 8), "K": (65, 9), "temp": (29.5, 2.5), "hum": (78, 6), "ph": (6.8, 0.4), "rain": (240, 40)},
}


def generate_crop_recommendation_dataset(n_per_crop: int = 120, seed: int = 42) -> pd.DataFrame:
    """Generate labeled NPK + climate samples across 10 major crops (synthetic simulation)."""
    rng = np.random.default_rng(seed)
    rows = []
    for crop, prof in CROP_PROFILES.items():
        for _ in range(n_per_crop):
            rows.append(
                {
                    "N": float(np.clip(rng.normal(*prof["N"]), 5, 220)),
                    "P": float(np.clip(rng.normal(*prof["P"]), 5, 180)),
                    "K": float(np.clip(rng.normal(*prof["K"]), 5, 220)),
                    "temperature_c": float(np.clip(rng.normal(*prof["temp"]), 5, 46)),
                    "humidity_pct": float(np.clip(rng.normal(*prof["hum"]), 15, 99)),
                    "ph": float(np.clip(rng.normal(*prof["ph"]), 4.0, 9.2)),
                    "rainfall_mm": float(np.clip(rng.normal(*prof["rain"]), 15, 450)),
                    "crop": crop,
                    "dataset_provenance": "synthetic_agronomic_simulation",
                }
            )
    return pd.DataFrame(rows)


def generate_soil_dataset(n_samples: int = 1000, seed: int = 42) -> pd.DataFrame:
    """Generate soil fertility and suitability samples (synthetic simulation)."""
    rng = np.random.default_rng(seed)
    n_vals = rng.uniform(15, 160, n_samples)
    p_vals = rng.uniform(10, 110, n_samples)
    k_vals = rng.uniform(15, 150, n_samples)
    ph_vals = rng.uniform(4.2, 8.9, n_samples)
    oc_vals = rng.uniform(0.15, 1.8, n_samples)
    ec_vals = rng.uniform(0.1, 3.2, n_samples)
    moisture = rng.uniform(10, 55, n_samples)

    ph_penalty = np.abs(ph_vals - 6.6) * 14.0
    salinity_penalty = np.maximum(0.0, ec_vals - 1.2) * 12.0
    raw_score = (
        0.22 * np.minimum(n_vals, 130)
        + 0.20 * np.minimum(p_vals, 90)
        + 0.18 * np.minimum(k_vals, 120)
        + 18.0 * np.minimum(oc_vals, 1.3)
        - ph_penalty
        - salinity_penalty
        + rng.normal(0, 3.0, n_samples)
    )
    suitability = np.clip(raw_score, 5.0, 99.0)
    fertility_class = np.where(
        suitability >= 66.0, "high", np.where(suitability >= 42.0, "medium", "low")
    )
    return pd.DataFrame(
        {
            "nitrogen_n": n_vals,
            "phosphorus_p": p_vals,
            "potassium_k": k_vals,
            "ph": ph_vals,
            "organic_carbon_pct": oc_vals,
            "electrical_conductivity": ec_vals,
            "moisture_pct": moisture,
            "suitability_score": suitability,
            "fertility_class": fertility_class,
            "dataset_provenance": "synthetic_agronomic_simulation",
        }
    )


def generate_yield_dataset(n_samples: int = 1200, seed: int = 42) -> pd.DataFrame:
    """Generate crop yield & harvest maturity training dataset (synthetic simulation)."""
    rng = np.random.default_rng(seed)
    ndvi = rng.uniform(0.25, 0.88, n_samples)
    rainfall = rng.uniform(220, 1400, n_samples)
    temp = rng.uniform(14, 34, n_samples)
    n_avail = rng.uniform(30, 150, n_samples)
    soil_ph = rng.uniform(5.0, 8.2, n_samples)
    gdd = rng.uniform(900, 2200, n_samples)

    base_yield = (
        4.2 * ndvi
        + 0.015 * np.minimum(n_avail, 120)
        + 0.0018 * np.minimum(rainfall, 950)
        - 0.45 * np.abs(soil_ph - 6.5)
        - 0.08 * np.abs(temp - 23.0)
        + rng.normal(0, 0.25, n_samples)
    )
    yield_t_ha = np.clip(base_yield, 0.6, 12.5)
    harvest_days = np.clip(135 - 0.032 * gdd - 18.0 * ndvi + rng.normal(0, 4.0, n_samples), 10, 140).astype(int)

    return pd.DataFrame(
        {
            "ndvi_mean": ndvi,
            "rainfall_mm": rainfall,
            "avg_temp_c": temp,
            "nitrogen_n": n_avail,
            "ph": soil_ph,
            "gdd_accumulated": gdd,
            "yield_t_ha": yield_t_ha,
            "days_to_harvest": harvest_days,
            "dataset_provenance": "synthetic_agronomic_simulation",
        }
    )


def generate_market_dataset(n_days: int = 365, seed: int = 42) -> pd.DataFrame:
    """Generate multi-commodity daily time series for price and demand forecasting."""
    rng = np.random.default_rng(seed)
    base_prices = {"wheat": 245.0, "rice": 420.0, "maize": 215.0, "soybean": 480.0, "cotton": 1650.0}
    rows = []
    for commodity, base in base_prices.items():
        for day_idx in range(n_days):
            seasonal = 18.0 * np.sin(2 * np.pi * day_idx / 180.0)
            trend = 0.05 * day_idx
            demand_idx = float(np.clip(1.0 + 0.22 * np.cos(2 * np.pi * day_idx / 120.0) + rng.normal(0, 0.05), 0.6, 1.6))
            price = float(max(80.0, base + seasonal + trend + (demand_idx - 1.0) * 45.0 + rng.normal(0, 6.0)))
            rows.append(
                {
                    "commodity": commodity,
                    "day_index": day_idx,
                    "month_sin": float(np.sin(2 * np.pi * (day_idx % 365) / 365.0)),
                    "month_cos": float(np.cos(2 * np.pi * (day_idx % 365) / 365.0)),
                    "demand_index": demand_idx,
                    "price_per_tonne": price,
                    "dataset_provenance": "synthetic_market_simulation",
                }
            )
    return pd.DataFrame(rows)
