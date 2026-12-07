"""MODEL 01: Crop Recommendation pipeline with real evaluation & feature explainability."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split

from ml.datasets.agronomy_datasets import generate_crop_recommendation_dataset

FEATURE_COLS = ["N", "P", "K", "temperature_c", "humidity_pct", "ph", "rainfall_mm"]


@dataclass
class CropRecommenderModel:
    """Trained RandomForest Crop Recommender with cached instance & real test metrics."""

    classifier: RandomForestClassifier
    metrics: Dict[str, Any]
    feature_importance: Dict[str, float]
    version: str = "crop-rf-v1.0.0"
    dataset_provenance: str = "synthetic_agronomic_simulation"

    @classmethod
    def train(cls, seed: int = 42, n_estimators: int = 120) -> "CropRecommenderModel":
        df = generate_crop_recommendation_dataset(n_per_crop=120, seed=seed)
        X = df[FEATURE_COLS].values
        y = df["crop"].values

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=seed, stratify=y
        )

        clf = RandomForestClassifier(
            n_estimators=n_estimators,
            max_depth=14,
            random_state=seed,
            n_jobs=-1,
        )
        clf.fit(X_train, y_train)
        y_pred = clf.predict(X_test)

        metrics = {
            "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
            "precision_macro": round(float(precision_score(y_test, y_pred, average="macro")), 4),
            "recall_macro": round(float(recall_score(y_test, y_pred, average="macro")), 4),
            "f1_macro": round(float(f1_score(y_test, y_pred, average="macro")), 4),
            "test_samples": int(len(y_test)),
            "train_samples": int(len(y_train)),
        }
        importance = {
            col: round(float(imp), 4)
            for col, imp in zip(FEATURE_COLS, clf.feature_importances_)
        }
        return cls(classifier=clf, metrics=metrics, feature_importance=importance)

    def predict(
        self,
        nitrogen_n: float,
        phosphorus_p: float,
        potassium_k: float,
        temperature_c: float,
        humidity_pct: float,
        ph: float,
        rainfall_mm: float,
        top_k: int = 3,
    ) -> Dict[str, Any]:
        features = np.array([[nitrogen_n, phosphorus_p, potassium_k, temperature_c, humidity_pct, ph, rainfall_mm]])
        probs = self.classifier.predict_proba(features)[0]
        classes = self.classifier.classes_
        ranked_idx = np.argsort(probs)[::-1][:top_k]

        candidates: List[Dict[str, Any]] = []
        for idx in ranked_idx:
            crop_name = str(classes[idx])
            conf = round(float(probs[idx]), 4)
            candidates.append(
                {
                    "crop": crop_name,
                    "confidence": conf,
                    "suitability_notes": f"Matched NPK ({nitrogen_n:.0f}/{phosphorus_p:.0f}/{potassium_k:.0f}), pH {ph:.1f}, rainfall {rainfall_mm:.0f}mm.",
                }
            )

        return {
            "recommended_crop": candidates[0]["crop"],
            "confidence": candidates[0]["confidence"],
            "candidates": candidates,
            "feature_importance": self.feature_importance,
            "model_version": self.version,
            "dataset_provenance": self.dataset_provenance,
        }


_CACHED_MODEL: CropRecommenderModel | None = None


def get_crop_recommender() -> CropRecommenderModel:
    """Return cached CropRecommenderModel, training once on first use."""
    global _CACHED_MODEL
    if _CACHED_MODEL is None:
        _CACHED_MODEL = CropRecommenderModel.train()
    return _CACHED_MODEL
