"""Automated Multi-Algorithm Model Evaluation & Cross-Validation Benchmarking."""

from __future__ import annotations

from typing import Any, Dict, List

from sklearn.ensemble import (
    ExtraTreesClassifier,
    GradientBoostingClassifier,
    GradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.model_selection import cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ml.datasets.agronomy_datasets import generate_crop_recommendation_dataset, generate_yield_dataset
from ml.pipelines.crop_recommender import FEATURE_COLS as CROP_FEATURES
from ml.pipelines.yield_weather import YIELD_FEATURES


def benchmark_task_models(task: str = "crop_recommendation", seed: int = 42) -> Dict[str, Any]:
    """Compare multiple candidate ML algorithms using 5-fold CV and select champion."""
    key = task.lower()
    if key == "crop_recommendation":
        df = generate_crop_recommendation_dataset(n_per_crop=80, seed=seed)
        X = df[CROP_FEATURES].values
        y = df["crop"].values
        candidates = {
            "RandomForestClassifier": RandomForestClassifier(n_estimators=90, random_state=seed),
            "ExtraTreesClassifier": ExtraTreesClassifier(n_estimators=90, random_state=seed),
            "GradientBoostingClassifier": GradientBoostingClassifier(n_estimators=60, random_state=seed),
            "LogisticRegression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=600, random_state=seed)),
        }
        results: List[Dict[str, Any]] = []
        for name, estimator in candidates.items():
            scores = cross_val_score(estimator, X, y, cv=4, scoring="accuracy")
            results.append(
                {
                    "algorithm": name,
                    "metric_name": "cv_accuracy",
                    "mean_score": round(float(scores.mean()), 4),
                    "std_score": round(float(scores.std()), 4),
                }
            )
        results.sort(key=lambda r: r["mean_score"], reverse=True)
        return {
            "task": "crop_recommendation",
            "cv_folds": 4,
            "samples": int(len(df)),
            "dataset_provenance": "synthetic_agronomic_simulation",
            "champion": results[0]["algorithm"],
            "leaderboard": results,
        }

    if key == "crop_yield_forecasting":
        df = generate_yield_dataset(n_samples=600, seed=seed)
        X = df[YIELD_FEATURES].values
        y = df["yield_t_ha"].values
        candidates = {
            "GradientBoostingRegressor": GradientBoostingRegressor(random_state=seed),
            "RandomForestRegressor": RandomForestRegressor(n_estimators=90, random_state=seed),
            "RidgeRegression": make_pipeline(StandardScaler(), Ridge(alpha=1.0)),
        }
        results = []
        for name, estimator in candidates.items():
            scores = cross_val_score(estimator, X, y, cv=4, scoring="r2")
            results.append(
                {
                    "algorithm": name,
                    "metric_name": "cv_r2",
                    "mean_score": round(float(scores.mean()), 4),
                    "std_score": round(float(scores.std()), 4),
                }
            )
        results.sort(key=lambda r: r["mean_score"], reverse=True)
        return {
            "task": "crop_yield_forecasting",
            "cv_folds": 4,
            "samples": int(len(df)),
            "dataset_provenance": "synthetic_agronomic_simulation",
            "champion": results[0]["algorithm"],
            "leaderboard": results,
        }

    raise ValueError("Unsupported benchmark task. Use 'crop_recommendation' or 'crop_yield_forecasting'.")
