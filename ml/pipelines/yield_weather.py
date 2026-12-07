"""MODELS 06, 07, 16: Crop Yield Forecasting, Weather Risk Prediction, Harvest Time Estimation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

import numpy as np
from sklearn.ensemble import GradientBoostingRegressor, RandomForestClassifier
from sklearn.metrics import accuracy_score, mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import train_test_split

from ml.datasets.agronomy_datasets import generate_yield_dataset

YIELD_FEATURES = ["ndvi_mean", "rainfall_mm", "avg_temp_c", "nitrogen_n", "ph", "gdd_accumulated"]


@dataclass
class YieldAndHarvestModels:
    yield_reg: GradientBoostingRegressor
    harvest_reg: GradientBoostingRegressor
    yield_metrics: Dict[str, Any]
    harvest_metrics: Dict[str, Any]
    residual_std: float
    version: str = "yield-harvest-gbm-v1.0.0"

    @classmethod
    def train(cls, seed: int = 42) -> "YieldAndHarvestModels":
        df = generate_yield_dataset(n_samples=1200, seed=seed)
        X = df[YIELD_FEATURES].values
        y_yield = df["yield_t_ha"].values
        y_days = df["days_to_harvest"].values

        X_tr, X_te, yy_tr, yy_te, yd_tr, yd_te = train_test_split(
            X, y_yield, y_days, test_size=0.2, random_state=seed
        )

        y_reg = GradientBoostingRegressor(random_state=seed)
        y_reg.fit(X_tr, yy_tr)
        yy_pred = y_reg.predict(X_te)
        residual_std = float(np.std(yy_te - yy_pred))

        h_reg = GradientBoostingRegressor(random_state=seed)
        h_reg.fit(X_tr, yd_tr)
        yd_pred = h_reg.predict(X_te)

        return cls(
            yield_reg=y_reg,
            harvest_reg=h_reg,
            residual_std=residual_std,
            yield_metrics={
                "mae": round(float(mean_absolute_error(yy_te, yy_pred)), 4),
                "rmse": round(float(root_mean_squared_error(yy_te, yy_pred)), 4),
                "r2": round(float(r2_score(yy_te, yy_pred)), 4),
                "dataset_provenance": "synthetic_agronomic_simulation",
            },
            harvest_metrics={
                "mae_days": round(float(mean_absolute_error(yd_te, yd_pred)), 2),
                "rmse_days": round(float(root_mean_squared_error(yd_te, yd_pred)), 2),
                "r2": round(float(r2_score(yd_te, yd_pred)), 4),
                "dataset_provenance": "synthetic_agronomic_simulation",
            },
        )

    def predict(
        self,
        ndvi_mean: float,
        rainfall_mm: float,
        avg_temp_c: float,
        nitrogen_n: float,
        ph: float,
        gdd_accumulated: float = 1550.0,
    ) -> Dict[str, Any]:
        vec = np.array([[ndvi_mean, rainfall_mm, avg_temp_c, nitrogen_n, ph, gdd_accumulated]])
        pred_yield = float(np.clip(self.yield_reg.predict(vec)[0], 0.3, 85.0))
        pred_days = int(np.clip(round(float(self.harvest_reg.predict(vec)[0])), 5, 180))
        margin = 1.64 * max(self.residual_std, 0.25)
        attributions = {
            name: round(float(imp), 4)
            for name, imp in zip(YIELD_FEATURES, self.yield_reg.feature_importances_)
        }
        return {
            "predicted_yield_t_ha": round(pred_yield, 2),
            "confidence_low_t_ha": round(max(0.2, pred_yield - margin), 2),
            "confidence_high_t_ha": round(pred_yield + margin, 2),
            "estimated_harvest_days": pred_days,
            "feature_attributions": attributions,
            "model_version": self.version,
        }


@dataclass
class WeatherRiskModel:
    """MODEL 07: Weather Risk Classification (frost, heatwave, drought, flood, nominal)."""

    clf: RandomForestClassifier
    metrics: Dict[str, Any]
    version: str = "weather-risk-rf-v1.0.0"

    @classmethod
    def train(cls, seed: int = 42) -> "WeatherRiskModel":
        rng = np.random.default_rng(seed)
        # [temp_c, humidity_pct, rainfall_mm, wind_kmh]
        specs = [
            ("frost", (1.0, 2.0), (75, 10), (3, 3), (12, 5)),
            ("heatwave", (40.5, 2.5), (24, 6), (0.5, 0.5), (15, 5)),
            ("drought", (33.0, 3.0), (20, 5), (0.2, 0.2), (18, 5)),
            ("flood", (24.0, 3.0), (92, 5), (95, 25), (35, 10)),
            ("none", (24.0, 4.0), (62, 10), (8, 6), (10, 4)),
        ]
        X_rows, y_rows = [], []
        for label, t, h, r, w in specs:
            for _ in range(100):
                X_rows.append(
                    [
                        float(rng.normal(*t)),
                        float(np.clip(rng.normal(*h), 5, 100)),
                        float(max(0, rng.normal(*r))),
                        float(max(0, rng.normal(*w))),
                    ]
                )
                y_rows.append(label)

        X = np.array(X_rows)
        y = np.array(y_rows)
        X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=seed, stratify=y)
        clf = RandomForestClassifier(n_estimators=80, random_state=seed)
        clf.fit(X_tr, y_tr)
        preds = clf.predict(X_te)
        return cls(
            clf=clf,
            metrics={
                "accuracy": round(float(accuracy_score(y_te, preds)), 4),
                "dataset_provenance": "synthetic_weather_simulation",
            },
        )

    def predict(self, temperature_c: float, humidity_pct: float, rainfall_mm: float, wind_speed_kmh: float) -> Dict[str, str]:
        risk_type = str(self.clf.predict([[temperature_c, humidity_pct, rainfall_mm, wind_speed_kmh]])[0])
        if risk_type in {"flood", "frost", "heatwave"}:
            level = "high"
        elif risk_type == "drought":
            level = "moderate"
        else:
            level = "low"
        return {"risk_type": risk_type, "risk_level": level}


_CACHED_YIELD: YieldAndHarvestModels | None = None
_CACHED_WEATHER: WeatherRiskModel | None = None


def get_yield_models() -> YieldAndHarvestModels:
    global _CACHED_YIELD
    if _CACHED_YIELD is None:
        _CACHED_YIELD = YieldAndHarvestModels.train()
    return _CACHED_YIELD


def get_weather_risk_model() -> WeatherRiskModel:
    global _CACHED_WEATHER
    if _CACHED_WEATHER is None:
        _CACHED_WEATHER = WeatherRiskModel.train()
    return _CACHED_WEATHER
