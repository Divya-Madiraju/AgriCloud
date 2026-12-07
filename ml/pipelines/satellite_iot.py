"""MODELS 11, 12, 13, 14, 15: Crop Stress, Satellite Land Classification, Vegetation Indices, IoT Anomaly & Predictive Maintenance."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List

import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split


def compute_vegetation_indices(red: float, nir: float, blue: float, swir: float) -> Dict[str, Any]:
    """MODEL 13: Compute NDVI, EVI, NDWI and stress diagnostics from spectral reflectance."""
    ndvi = (nir - red) / max(1e-6, (nir + red))
    evi = 2.5 * (nir - red) / max(1e-6, (nir + 6.0 * red - 7.5 * blue + 1.0))
    ndwi = (nir - swir) / max(1e-6, (nir + swir))
    stress_index = float(np.clip(1.0 - max(0.0, ndvi) * 1.15, 0.0, 1.0))

    if ndvi >= 0.55 and ndwi >= 0.05:
        land_class = "healthy_cropland"
    elif ndvi >= 0.30:
        land_class = "moderate_vegetation_or_early_growth"
    elif ndvi >= 0.12:
        land_class = "sparse_or_stressed_cropland"
    else:
        land_class = "bare_soil_or_fallow"

    savi = 1.5 * (nir - red) / max(1e-6, (nir + red + 0.5))
    evi_clipped = float(np.clip(evi, -1.0, 1.0))
    lai_estimate = float(np.clip(3.618 * evi_clipped - 0.118, 0.0, 8.0))

    return {
        "ndvi": round(float(np.clip(ndvi, -1.0, 1.0)), 4),
        "evi": round(evi_clipped, 4),
        "ndwi": round(float(np.clip(ndwi, -1.0, 1.0)), 4),
        "savi": round(float(np.clip(savi, -1.0, 1.0)), 4),
        "lai_estimate": round(lai_estimate, 2),
        "stress_index": round(stress_index, 4),
        "land_cover_class": land_class,
    }


@dataclass
class SatelliteAndStressClassifier:
    """MODELS 11 & 12: Satellite Land Cover & Crop Stress Detection."""

    clf: RandomForestClassifier
    metrics: Dict[str, Any]
    version: str = "sat-stress-rf-v1.0.0"

    @classmethod
    def train(cls, seed: int = 42) -> "SatelliteAndStressClassifier":
        rng = np.random.default_rng(seed)
        # [ndvi, evi, ndwi, cloud_cover]
        classes = [
            ("healthy_cropland", (0.72, 0.08), (0.55, 0.07), (0.22, 0.06), (5, 4)),
            ("water_stressed_crop", (0.42, 0.07), (0.30, 0.06), (-0.08, 0.05), (8, 5)),
            ("nutrient_stressed_crop", (0.35, 0.07), (0.24, 0.06), (0.05, 0.05), (7, 4)),
            ("bare_soil", (0.12, 0.05), (0.08, 0.04), (-0.18, 0.05), (4, 3)),
        ]
        X_rows, y_rows = [], []
        for label, n_p, e_p, w_p, c_p in classes:
            for _ in range(100):
                X_rows.append(
                    [
                        float(np.clip(rng.normal(*n_p), -1, 1)),
                        float(np.clip(rng.normal(*e_p), -1, 1)),
                        float(np.clip(rng.normal(*w_p), -1, 1)),
                        float(np.clip(rng.normal(*c_p), 0, 100)),
                    ]
                )
                y_rows.append(label)

        X = np.array(X_rows)
        y = np.array(y_rows)
        X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=seed, stratify=y)
        clf = RandomForestClassifier(n_estimators=70, random_state=seed)
        clf.fit(X_tr, y_tr)
        preds = clf.predict(X_te)
        return cls(
            clf=clf,
            metrics={
                "accuracy": round(float(accuracy_score(y_te, preds)), 4),
                "dataset_provenance": "synthetic_spectral_simulation",
            },
        )

    def classify(self, ndvi: float, evi: float, ndwi: float, cloud_cover_pct: float) -> str:
        return str(self.clf.predict([[ndvi, evi, ndwi, cloud_cover_pct]])[0])


@dataclass
class IoTAnomalyAndMaintenanceModel:
    """MODELS 14 & 15: Agricultural IoT Anomaly Detection & Predictive Maintenance."""

    detector: IsolationForest
    version: str = "iot-iforest-v1.0.0"

    @classmethod
    def train(cls, seed: int = 42) -> "IoTAnomalyAndMaintenanceModel":
        rng = np.random.default_rng(seed)
        # Nominal sensor readings [moisture_pct, temp_c, battery_pct]
        nominal = np.column_stack(
            [
                rng.normal(32.0, 6.0, 500),
                rng.normal(24.0, 4.5, 500),
                rng.uniform(40.0, 100.0, 500),
            ]
        )
        detector = IsolationForest(contamination=0.04, random_state=seed)
        detector.fit(nominal)
        return cls(detector=detector)

    def evaluate_reading(self, metric_name: str, metric_value: float, battery_pct: float = 95.0) -> Dict[str, Any]:
        is_anomaly = False
        if metric_name == "soil_moisture" and (metric_value < 4.0 or metric_value > 92.0):
            is_anomaly = True
        elif metric_name == "temperature" and (metric_value < -20.0 or metric_value > 60.0):
            is_anomaly = True
        elif metric_name == "ph" and (metric_value < 2.5 or metric_value > 10.0):
            is_anomaly = True
        else:
            score = self.detector.predict([[metric_value if metric_name == "soil_moisture" else 30.0, metric_value if metric_name == "temperature" else 24.0, battery_pct]])[0]
            if score == -1 and battery_pct < 20.0:
                is_anomaly = True

        maintenance_risk = "high" if battery_pct < 20.0 else ("moderate" if battery_pct < 40.0 or is_anomaly else "low")
        return {
            "is_anomaly": is_anomaly,
            "maintenance_risk": maintenance_risk,
            "recommended_action": "Inspect sensor calibration & battery" if maintenance_risk != "low" else "Nominal operation",
        }


_CACHED_SAT: SatelliteAndStressClassifier | None = None
_CACHED_IOT: IoTAnomalyAndMaintenanceModel | None = None


def get_satellite_model() -> SatelliteAndStressClassifier:
    global _CACHED_SAT
    if _CACHED_SAT is None:
        _CACHED_SAT = SatelliteAndStressClassifier.train()
    return _CACHED_SAT


def get_iot_model() -> IoTAnomalyAndMaintenanceModel:
    global _CACHED_IOT
    if _CACHED_IOT is None:
        _CACHED_IOT = IoTAnomalyAndMaintenanceModel.train()
    return _CACHED_IOT
