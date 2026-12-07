"""Explainable AI (XAI): Local Perturbation / Shapley-Style Feature Attribution & Counterfactuals."""

from __future__ import annotations

from typing import Any, Callable, Dict, List

import numpy as np

from ml.datasets.agronomy_datasets import (
    generate_crop_recommendation_dataset,
    generate_soil_dataset,
    generate_yield_dataset,
)
from ml.multimodal.fusion_pipeline import MULTIMODAL_FEATURES, compute_cross_modal_features, generate_multimodal_dataset, get_multimodal_model
from ml.pipelines.crop_recommender import FEATURE_COLS as CROP_FEATURES, get_crop_recommender
from ml.pipelines.soil_models import SOIL_FEATURES, get_soil_models
from ml.pipelines.yield_weather import YIELD_FEATURES, get_weather_risk_model, get_yield_models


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

    if key == "multimodal_yield_intelligence":
        mm = get_multimodal_model()
        df = generate_multimodal_dataset(n_samples=200, seed=42)
        baseline = df[MULTIMODAL_FEATURES].mean().values
        enriched = compute_cross_modal_features(features)
        instance = np.array([float(enriched.get(c, baseline[i])) for i, c in enumerate(MULTIMODAL_FEATURES)])
        xai = _compute_local_attributions(
            lambda x: float(mm.yield_pipeline.predict(x)[0]),
            instance,
            baseline,
            MULTIMODAL_FEATURES,
        )
        return {
            "model_name": "multimodal_yield_intelligence",
            "unit": "t/ha",
            "method": "symmetric_marginal_shapley_approximation",
            "dataset_provenance": mm.metrics["dataset_provenance"],
            **xai,
        }

    if key == "weather_risk_prediction":
        wm = get_weather_risk_model()
        w_cols = ["temperature_c", "humidity_pct", "rainfall_mm", "wind_speed_kmh"]
        baseline = np.array([24.0, 62.0, 8.0, 10.0], dtype=float)
        instance = np.array([float(features.get(c, baseline[i])) for i, c in enumerate(w_cols)])
        probs = wm.clf.predict_proba(instance.reshape(1, -1))[0]
        top_idx = int(np.argmax(probs))
        xai = _compute_local_attributions(
            lambda x: float(wm.clf.predict_proba(x)[0][top_idx]),
            instance,
            baseline,
            w_cols,
        )
        return {
            "model_name": "weather_risk_prediction",
            "predicted_label": str(wm.clf.classes_[top_idx]),
            "method": "symmetric_marginal_shapley_approximation",
            "dataset_provenance": wm.metrics["dataset_provenance"],
            **xai,
        }

    raise ValueError(
        f"Unsupported model_name '{model_name}'. Supported: crop_recommendation, crop_yield_forecasting, soil_suitability_prediction, multimodal_yield_intelligence, weather_risk_prediction"
    )


def find_counterfactual_adjustments(
    features: Dict[str, float],
    target_yield_gain_pct: float = 10.0,
) -> Dict[str, Any]:
    """Identify minimal agronomic adjustments (NDVI, nitrogen, moisture, pH) to raise yield."""
    ym = get_yield_models()
    df = generate_yield_dataset(n_samples=200, seed=42)
    defaults = df[YIELD_FEATURES].mean().to_dict()
    base_vec = np.array([[float(features.get(c, defaults[c])) for c in YIELD_FEATURES]])
    base_yield = float(ym.yield_reg.predict(base_vec)[0])
    target_yield = base_yield * (1.0 + target_yield_gain_pct / 100.0)

    best_delta: Dict[str, float] = {}
    cand = base_vec.copy()
    # Greedy actionable intervention steps on Nitrogen, NDVI, and pH
    for n_step in (0.0, 15.0, 30.0, 45.0):
        for ndvi_step in (0.0, 0.05, 0.10, 0.15):
            test_vec = base_vec.copy()
            test_vec[0, 0] = min(0.95, test_vec[0, 0] + ndvi_step)
            test_vec[0, 3] = min(200.0, test_vec[0, 3] + n_step)
            test_vec[0, 4] = max(6.0, min(7.0, test_vec[0, 4]))
            py = float(ym.yield_reg.predict(test_vec)[0])
            if py >= target_yield or py > float(ym.yield_reg.predict(cand)[0]):
                cand = test_vec
                best_delta = {
                    "ndvi_delta": round(float(test_vec[0, 0] - base_vec[0, 0]), 3),
                    "nitrogen_delta_kg_ha": round(float(test_vec[0, 3] - base_vec[0, 3]), 1),
                    "ph_adjusted_to": round(float(test_vec[0, 4]), 2),
                }
                if py >= target_yield:
                    return {
                        "baseline_yield_t_ha": round(base_yield, 2),
                        "target_yield_t_ha": round(target_yield, 2),
                        "counterfactual_yield_t_ha": round(py, 2),
                        "target_achieved": True,
                        "recommended_adjustments": best_delta,
                    }

    final_y = float(ym.yield_reg.predict(cand)[0])
    return {
        "baseline_yield_t_ha": round(base_yield, 2),
        "target_yield_t_ha": round(target_yield, 2),
        "counterfactual_yield_t_ha": round(final_y, 2),
        "target_achieved": final_y >= target_yield,
        "recommended_adjustments": best_delta,
    }
