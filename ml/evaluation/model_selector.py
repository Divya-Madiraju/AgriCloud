"""Leakage-Safe Model Evaluation, Commodity Time-Series Lagging & Artifact Serialization."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml.datasets.agronomy_datasets import generate_market_dataset
from ml.pipelines.crop_recommender import get_crop_recommender
from ml.pipelines.irrigation_fert import get_irrigation_model
from ml.pipelines.soil_models import get_soil_models
from ml.pipelines.vision_disease import get_disease_model
from ml.pipelines.yield_weather import get_weather_risk_model, get_yield_models


def save_model_artifact(artifact: Any, target_path: str | Path) -> Dict[str, Any]:
    """Serialize an ML model/pipeline object via joblib and compute SHA-256 digest."""
    fpath = Path(target_path)
    fpath.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, fpath, compress=3)
    raw = fpath.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    return {
        "artifact_path": fpath.as_posix(),
        "sha256": digest,
        "size_bytes": len(raw),
    }


def load_model_artifact(source_path: str | Path, expected_sha256: Optional[str] = None) -> Any:
    """Verify artifact integrity via SHA-256 (when provided) and deserialize via joblib."""
    fpath = Path(source_path)
    if not fpath.exists():
        raise FileNotFoundError(f"Model artifact not found: {source_path}")
    if expected_sha256:
        actual = hashlib.sha256(fpath.read_bytes()).hexdigest()
        if actual != expected_sha256:
            raise ValueError(f"Artifact checksum mismatch for {source_path}: {actual} != {expected_sha256}")
    return joblib.load(fpath)


def build_lagged_commodity_frame(commodity: str = "wheat", n_days: int = 365, seed: int = 42) -> pd.DataFrame:
    """Construct causal lag/rolling commodity features without future lookahead leakage."""
    raw = generate_market_dataset(n_days=n_days, seed=seed)
    sub = raw[raw["commodity"] == commodity.lower()].sort_values("day_index").reset_index(drop=True).copy()
    if sub.empty:
        raise ValueError(f"Unknown commodity '{commodity}' for time-series dataset")
    sub["lag_1"] = sub["price_per_tonne"].shift(1)
    sub["lag_7"] = sub["price_per_tonne"].shift(7)
    # Causal rolling mean using only observations strictly prior to current index
    sub["rolling_mean_7"] = sub["price_per_tonne"].shift(1).rolling(7, min_periods=3).mean()
    sub = sub.dropna().reset_index(drop=True)
    return sub


def evaluate_time_series_commodity_forecasting(commodity: str = "wheat", seed: int = 42) -> Dict[str, Any]:
    """Compare regression models on causal lagged commodity features using TimeSeriesSplit."""
    df = build_lagged_commodity_frame(commodity=commodity, n_days=365, seed=seed)
    feat_cols = ["day_index", "month_sin", "month_cos", "demand_index", "lag_1", "lag_7", "rolling_mean_7"]
    X = df[feat_cols].values
    y = df["price_per_tonne"].values

    tscv = TimeSeriesSplit(n_splits=4)
    candidates = {
        "Ridge": Pipeline([("scaler", StandardScaler()), ("model", Ridge(alpha=1.0))]),
        "RandomForestRegressor": RandomForestRegressor(n_estimators=80, random_state=seed),
        "GradientBoostingRegressor": GradientBoostingRegressor(n_estimators=80, random_state=seed),
    }

    leaderboard: List[Dict[str, Any]] = []
    for name, est in candidates.items():
        rmses, maes, r2s = [], [], []
        for tr_idx, te_idx in tscv.split(X):
            assert tr_idx.max() < te_idx.min(), "Temporal leakage guard failed"
            est.fit(X[tr_idx], y[tr_idx])
            preds = est.predict(X[te_idx])
            rmses.append(float(root_mean_squared_error(y[te_idx], preds)))
            maes.append(float(mean_absolute_error(y[te_idx], preds)))
            r2s.append(float(r2_score(y[te_idx], preds)))

        leaderboard.append(
            {
                "algorithm": name,
                "cv_rmse_usd": round(float(np.mean(rmses)), 3),
                "cv_mae_usd": round(float(np.mean(maes)), 3),
                "cv_r2": round(float(np.mean(r2s)), 4),
            }
        )

    leaderboard.sort(key=lambda r: r["cv_rmse_usd"])
    return {
        "task": "commodity_price_time_series",
        "commodity": commodity.lower(),
        "cv_strategy": "TimeSeriesSplit(n_splits=4)",
        "leakage_free_lag_features": feat_cols,
        "samples": int(len(df)),
        "champion": leaderboard[0]["algorithm"],
        "leaderboard": leaderboard,
        "dataset_provenance": "synthetic_market_simulation",
    }


def evaluate_all_seven_models(seed: int = 42) -> Dict[str, Any]:
    """Aggregate real holdout & CV evaluation metrics across all 7 core predictive tasks."""
    yield_m = get_yield_models()
    disease_m = get_disease_model()
    irr_m = get_irrigation_model()
    soil_m = get_soil_models()
    crop_m = get_crop_recommender()
    weather_m = get_weather_risk_model()
    price_ts = evaluate_time_series_commodity_forecasting(commodity="wheat", seed=seed)

    suite = [
        {
            "task": "crop_yield_forecasting",
            "model": "GradientBoostingRegressor",
            "version": yield_m.version,
            "primary_metric": {"r2": yield_m.yield_metrics["r2"], "rmse": yield_m.yield_metrics["rmse"]},
            "provenance": yield_m.yield_metrics["dataset_provenance"],
        },
        {
            "task": "crop_disease_classification",
            "model": "PyTorch LeafDiseaseNet",
            "version": disease_m.version,
            "primary_metric": {"accuracy": disease_m.metrics["accuracy"], "f1_macro": disease_m.metrics["f1_macro"]},
            "provenance": disease_m.metrics["dataset_provenance"],
        },
        {
            "task": "irrigation_demand_prediction",
            "model": "ET0 + GradientBoostingRegressor",
            "version": irr_m.version,
            "primary_metric": {"r2": irr_m.metrics["r2"], "mae_mm": irr_m.metrics["mae_mm"]},
            "provenance": irr_m.metrics["dataset_provenance"],
        },
        {
            "task": "soil_suitability_and_fertility",
            "model": "GradientBoosting",
            "version": soil_m.version,
            "primary_metric": {
                "fertility_accuracy": soil_m.fertility_metrics["accuracy"],
                "suitability_r2": soil_m.suitability_metrics["r2"],
            },
            "provenance": "synthetic_agronomic_simulation",
        },
        {
            "task": "crop_recommendation",
            "model": "RandomForestClassifier",
            "version": crop_m.version,
            "primary_metric": {"accuracy": crop_m.metrics["accuracy"], "f1_macro": crop_m.metrics["f1_macro"]},
            "provenance": crop_m.dataset_provenance,
        },
        {
            "task": "weather_risk_prediction",
            "model": "RandomForestClassifier",
            "version": weather_m.version,
            "primary_metric": {"accuracy": weather_m.metrics["accuracy"]},
            "provenance": weather_m.metrics["dataset_provenance"],
        },
        {
            "task": "commodity_price_forecasting",
            "model": price_ts["champion"],
            "version": "market-ts-lag-v1.0.0",
            "primary_metric": {
                "cv_rmse_usd": price_ts["leaderboard"][0]["cv_rmse_usd"],
                "cv_r2": price_ts["leaderboard"][0]["cv_r2"],
            },
            "provenance": price_ts["dataset_provenance"],
        },
    ]
    return {
        "tasks_evaluated": len(suite),
        "models": suite,
        "commodity_time_series_benchmark": price_ts,
    }
