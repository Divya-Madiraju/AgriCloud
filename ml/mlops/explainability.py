"""Explainable AI (XAI): Local Perturbation / Shapley-Style Feature Attribution & Counterfactuals."""

from __future__ import annotations

from typing import Any, Callable, Dict, List

import numpy as np

from ml.datasets.agronomy_datasets import (
    generate_crop_recommendation_dataset,
    generate_soil_dataset,
    generate_yield_dataset,
)
from ml.pipelines.crop_recommender import FEATURE_COLS as CROP_FEATURES, get_crop_recommender
from ml.pipelines.soil_models import SOIL_FEATURES, get_soil_models
from ml.pipelines.yield_weather import YIELD_FEATURES, get_yield_models


def _compute_local_attributions(
    predict_scalar: Callable[[np.ndarray], float],
    instance: np.ndarray,
    baseline: np.ndarray,
    feature_names: List[str],
) -> Dict[str, Any]:
    """Compute symmetric marginal feature contributions (baseline -> instance) + sensitivities."""
    base_pred = float(predict_scalar(baseline.reshape(1, -1)))
    target_pred = float(predict_scalar(instance.reshape(1, -1)))

    contributions: Dict[str, float] = {}
    for i, name in enumerate(feature_names):
        # Average forward (adding feature i to baseline) and backward (removing i from instance) marginal effect
        fwd_vec = baseline.copy()
        fwd_vec[i] = instance[i]
        fwd_delta = float(predict_scalar(fwd_vec.reshape(1, -1))) - base_pred

        bwd_vec = instance.copy()
        bwd_vec[i] = baseline[i]
        bwd_delta = target_pred - float(predict_scalar(bwd_vec.reshape(1, -1)))

        contributions[name] = round(0.5 * (fwd_delta + bwd_delta), 4)

    # Normalize additive contributions to exactly match (target_pred - base_pred) when non-zero
    total_raw = sum(contributions.values())
    diff = target_pred - base_pred
    if abs(total_raw) > 1e-6:
        scale = diff / total_raw
        contributions = {k: round(v * scale, 4) for k, v in contributions.items()}

    ranked = sorted(contributions.items(), key=lambda kv: abs(kv[1]), reverse=True)
    return {
        "baseline_prediction": round(base_pred, 4),
        "instance_prediction": round(target_pred, 4),
        "feature_contributions": contributions,
        "top_drivers": [{"feature": k, "contribution": v} for k, v in ranked[:4]],
    }


def explain_prediction(model_name: str, features: Dict[str, float]) -> Dict[str, Any]:
    """Generate XAI local feature attribution and counterfactual deltas for core AgriCloud models."""
    key = model_name.lower()

    if key == "crop_recommendation":
        model = get_crop_recommender()
        df = generate_crop_recommendation_dataset(n_per_crop=60, seed=42)
        baseline = df[CROP_FEATURES].mean().values
        instance = np.array([float(features.get(c, baseline[i])) for i, c in enumerate(CROP_FEATURES)])
        probs = model.classifier.predict_proba(instance.reshape(1, -1))[0]
        top_idx = int(np.argmax(probs))
        target_crop = str(model.classifier.classes_[top_idx])

        xai = _compute_local_attributions(
            lambda x: float(model.classifier.predict_proba(x)[0][top_idx]),
            instance,
            baseline,
            CROP_FEATURES,
        )
        return {
            "model_name": "crop_recommendation",
            "predicted_label": target_crop,
            "method": "symmetric_marginal_shapley_approximation",
            "dataset_provenance": model.dataset_provenance,
            **xai,
        }

    if key == "crop_yield_forecasting":
        ym = get_yield_models()
        df = generate_yield_dataset(n_samples=300, seed=42)
        baseline = df[YIELD_FEATURES].mean().values
        instance = np.array([float(features.get(c, baseline[i])) for i, c in enumerate(YIELD_FEATURES)])
        xai = _compute_local_attributions(
            lambda x: float(ym.yield_reg.predict(x)[0]),
            instance,
            baseline,
            YIELD_FEATURES,
        )
        # Counterfactual sensitivity: +10% NDVI and +20 kg/ha Nitrogen
        cf_vec = instance.copy()
        cf_vec[0] = min(0.95, cf_vec[0] * 1.10)
        cf_vec[3] = min(200.0, cf_vec[3] + 20.0)
        cf_yield = float(ym.yield_reg.predict(cf_vec.reshape(1, -1))[0])
        return {
            "model_name": "crop_yield_forecasting",
            "unit": "t/ha",
            "method": "symmetric_marginal_shapley_approximation",
            "counterfactual_plus_10pct_ndvi_20n": round(cf_yield, 2),
            "dataset_provenance": "synthetic_agronomic_simulation",
            **xai,
        }

    if key == "soil_suitability_prediction":
        sm = get_soil_models()
        df = generate_soil_dataset(n_samples=300, seed=42)
        baseline = df[SOIL_FEATURES].mean().values
        instance = np.array([float(features.get(c, baseline[i])) for i, c in enumerate(SOIL_FEATURES)])
        xai = _compute_local_attributions(
            lambda x: float(sm.suitability_reg.predict(x)[0]),
            instance,
            baseline,
            SOIL_FEATURES,
        )
        return {
            "model_name": "soil_suitability_prediction",
            "unit": "score_0_100",
            "method": "symmetric_marginal_shapley_approximation",
            "dataset_provenance": "synthetic_agronomic_simulation",
            **xai,
        }

    raise ValueError(
        f"Unsupported model_name '{model_name}'. Supported: crop_recommendation, crop_yield_forecasting, soil_suitability_prediction"
    )
