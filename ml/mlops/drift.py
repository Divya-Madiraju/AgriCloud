"""Data Drift Detection (Population Stability Index & Kolmogorov-Smirnov test)."""

from __future__ import annotations

from typing import Dict, List

import numpy as np
from scipy.stats import ks_2samp


def compute_psi(expected: List[float], actual: List[float], bins: int = 10) -> float:
    """Compute Population Stability Index (PSI) between reference and production arrays."""
    exp_arr = np.asarray(expected, dtype=float)
    act_arr = np.asarray(actual, dtype=float)
    if len(exp_arr) < 5 or len(act_arr) < 5:
        return 0.0

    quantiles = np.linspace(0, 100, bins + 1)
    edges = np.unique(np.percentile(exp_arr, quantiles))
    if len(edges) < 3:
        return 0.0

    exp_counts, _ = np.histogram(exp_arr, bins=edges)
    act_counts, _ = np.histogram(act_arr, bins=edges)

    exp_pct = np.clip(exp_counts / max(1, len(exp_arr)), 1e-4, 1.0)
    act_pct = np.clip(act_counts / max(1, len(act_arr)), 1e-4, 1.0)
    psi = float(np.sum((act_pct - exp_pct) * np.log(act_pct / exp_pct)))
    return round(max(0.0, psi), 4)


def detect_feature_drift(reference: List[float], current: List[float], psi_threshold: float = 0.2) -> Dict[str, object]:
    """Run PSI and two-sample KS test to detect distribution drift and trigger retraining."""
    psi = compute_psi(reference, current)
    if len(reference) >= 5 and len(current) >= 5:
        stat, p_val = ks_2samp(reference, current)
        ks_stat = round(float(stat), 4)
        ks_p = round(float(p_val), 4)
    else:
        ks_stat, ks_p = 0.0, 1.0

    drift_detected = psi >= psi_threshold or ks_p < 0.01
    return {
        "psi_score": psi,
        "ks_statistic": ks_stat,
        "ks_p_value": ks_p,
        "drift_detected": bool(drift_detected),
        "retrain_recommended": bool(drift_detected),
    }
