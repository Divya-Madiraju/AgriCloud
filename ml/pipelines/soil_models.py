"""MODELS 02 & 03: Soil Fertility Classification & Soil Suitability Prediction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier, GradientBoostingRegressor
from sklearn.metrics import accuracy_score, f1_score, mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import train_test_split

from ml.datasets.agronomy_datasets import generate_soil_dataset

SOIL_FEATURES = [
    "nitrogen_n",
    "phosphorus_p",
    "potassium_k",
    "ph",
    "organic_carbon_pct",
    "electrical_conductivity",
    "moisture_pct",
]


@dataclass
class SoilIntelligenceModels:
    fertility_clf: GradientBoostingClassifier
    suitability_reg: GradientBoostingRegressor
    fertility_metrics: Dict[str, Any]
    suitability_metrics: Dict[str, Any]
    version: str = "soil-gb-v1.0.0"

    @classmethod
    def train(cls, seed: int = 42) -> "SoilIntelligenceModels":
        df = generate_soil_dataset(n_samples=1000, seed=seed)
        X = df[SOIL_FEATURES].values
        y_cls = df["fertility_class"].values
        y_reg = df["suitability_score"].values

        X_tr, X_te, yc_tr, yc_te, yr_tr, yr_te = train_test_split(
            X, y_cls, y_reg, test_size=0.2, random_state=seed, stratify=y_cls
        )

        clf = GradientBoostingClassifier(random_state=seed)
        clf.fit(X_tr, yc_tr)
        yc_pred = clf.predict(X_te)

        reg = GradientBoostingRegressor(random_state=seed)
        reg.fit(X_tr, yr_tr)
        yr_pred = reg.predict(X_te)

        return cls(
            fertility_clf=clf,
            suitability_reg=reg,
            fertility_metrics={
                "accuracy": round(float(accuracy_score(yc_te, yc_pred)), 4),
                "f1_macro": round(float(f1_score(yc_te, yc_pred, average="macro")), 4),
                "test_samples": int(len(yc_te)),
            },
            suitability_metrics={
                "mae": round(float(mean_absolute_error(yr_te, yr_pred)), 4),
                "rmse": round(float(root_mean_squared_error(yr_te, yr_pred)), 4),
                "r2": round(float(r2_score(yr_te, yr_pred)), 4),
                "test_samples": int(len(yr_te)),
            },
        )

    def predict(
        self,
        nitrogen_n: float,
        phosphorus_p: float,
        potassium_k: float,
        ph: float,
        organic_carbon_pct: float,
        electrical_conductivity: float,
        moisture_pct: float,
    ) -> Dict[str, Any]:
        vec = np.array(
            [[nitrogen_n, phosphorus_p, potassium_k, ph, organic_carbon_pct, electrical_conductivity, moisture_pct]]
        )
        fertility = str(self.fertility_clf.predict(vec)[0])
        suitability = float(np.clip(self.suitability_reg.predict(vec)[0], 0.0, 100.0))
        return {
            "fertility_class": fertility,
            "suitability_score": round(suitability, 2),
            "model_version": self.version,
        }


_CACHED_SOIL: SoilIntelligenceModels | None = None


def get_soil_models() -> SoilIntelligenceModels:
    global _CACHED_SOIL
    if _CACHED_SOIL is None:
        _CACHED_SOIL = SoilIntelligenceModels.train()
    return _CACHED_SOIL
