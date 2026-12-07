# AI/ML Models & MLOps Governance

## Model Inventory (18 Models)
All 18 models are registered in `ml/mlops/registry.py` and exposed at `GET /api/v1/mlops/models`.

| ID | Model | Algorithm | Dataset Provenance |
|---|---|---|---|
| MODEL-01 | Crop Recommendation | `RandomForestClassifier` | `synthetic_agronomic_simulation` |
| MODEL-02 | Soil Fertility Classification | `GradientBoostingClassifier` | `synthetic_agronomic_simulation` |
| MODEL-03 | Soil Suitability Prediction | `GradientBoostingRegressor` | `synthetic_agronomic_simulation` |
| MODEL-04 | Crop Disease Detection | `PyTorch LeafDiseaseNet` | `synthetic_leaf_descriptor_simulation` |
| MODEL-05 | Pest Identification | `RandomForestClassifier` | `synthetic_ipm_simulation` |
| MODEL-06 | Crop Yield Forecasting | `GradientBoostingRegressor` | `synthetic_agronomic_simulation` |
| MODEL-07 | Weather Risk Prediction | `RandomForestClassifier` | `synthetic_weather_simulation` |
| MODEL-08 | Market Price Forecasting | `GradientBoostingRegressor` | `synthetic_market_simulation` |
| MODEL-09 | Irrigation Optimization | `ET0 + GradientBoostingRegressor` | `synthetic_evapotranspiration_simulation` |
| MODEL-10 | Fertilizer Recommendation | `NutrientBalanceEngine` | `agronomic_npk_reference` |
| MODEL-11 | Crop Stress Detection | `RandomForestClassifier` | `synthetic_spectral_simulation` |
| MODEL-12 | Satellite Image Classification | `RandomForestClassifier` | `synthetic_spectral_simulation` |
| MODEL-13 | Vegetation Index Analysis | `NDVI/EVI/NDWI Physics Engine` | `optical_reflectance_physics` |
| MODEL-14 | Agricultural Anomaly Detection | `IsolationForest` | `synthetic_iot_simulation` |
| MODEL-15 | IoT Predictive Maintenance | `IsolationForest + Battery Scoring` | `synthetic_iot_simulation` |
| MODEL-16 | Harvest Time Estimation | `GradientBoostingRegressor` | `synthetic_agronomic_simulation` |
| MODEL-17 | Agricultural Demand Forecasting | `GradientBoostingRegressor` | `synthetic_market_simulation` |
| MODEL-18 | Farm Profitability Prediction | `FinancialBreakEvenModel` | `agronomic_economics` |

## Drift Monitoring & Retraining
- `ml/mlops/drift.py` computes Population Stability Index (PSI) and two-sample Kolmogorov-Smirnov (KS) p-values (`POST /api/v1/mlops/drift-check`).
- Drift events (`psi >= 0.2` or `ks_p < 0.01`) are persisted in `drift_reports` with `retrain_triggered = True`.
- `ml/mlops/retraining.py` (`POST /api/v1/mlops/retrain`) executes drift-gated retraining, validates holdout metrics (`accuracy >= 0.85` or `r2 >= 0.80`), and registers versioned `ModelVersion` records in PostgreSQL/SQLite.

## Explainable AI (XAI) & Multi-Model Benchmarking
- `ml/mlops/explainability.py` (`POST /api/v1/mlops/explain`) computes symmetric marginal Shapley-style local feature attributions and counterfactual yield sensitivities.
- `ml/mlops/benchmarking.py` (`POST /api/v1/mlops/benchmark`) runs 4-fold cross-validation comparisons across `RandomForest`, `ExtraTrees`, `GradientBoosting`, `LogisticRegression`, and `Ridge` and selects the champion model.
