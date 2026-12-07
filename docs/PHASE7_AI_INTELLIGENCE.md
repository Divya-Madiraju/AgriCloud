# AgriCloud Phase 7: Advanced AI/ML & Predictive Agriculture Intelligence

## 1. Architecture Summary

Phase 7 integrates multimodal predictive intelligence, spatial computer vision, leak-free model selection, experiment reproducibility, rollback-capable MLOps governance, a 6-domain recommendation engine, and a tenant-isolated RAG assistant on top of Phases 1–6.

| Capability | Module | Key Features | Database / Artifacts |
| :--- | :--- | :--- | :--- |
| **Multimodal Fusion** | [`fusion_pipeline.py`](file:///c:/Users/JK/Desktop/AI-POWERED%20AGRICULTURE%20INTELLIGENCE%20CLOUD/ml/multimodal/fusion_pipeline.py) | Fuses Satellite (`NDVI`, `EVI`), Weather (`temp`, `rain`, `GDD`), Soil (`NPK`, `pH`, `suitability`), IoT moisture, Crop history & Market signals + cross-modal indices; fit strictly on `X_train` via `StandardScaler` Pipeline | Pulls from `FeatureStoreRecord`, `FactAgriObservation`, `SatelliteObservation`, `MarketPrice` |
| **Leak-Free Evaluation & Time-Series** | [`model_selector.py`](file:///c:/Users/JK/Desktop/AI-POWERED%20AGRICULTURE%20INTELLIGENCE%20CLOUD/ml/evaluation/model_selector.py) | Causal commodity `lag_1`, `lag_7`, `rolling_mean_7` evaluated via `TimeSeriesSplit(n_splits=4)`; 7-task evaluation suite; SHA-256 `joblib` save/load verification | `data/models/*.joblib` |
| **Production Computer Vision** | [`disease_vision_pipeline.py`](file:///c:/Users/JK/Desktop/AI-POWERED%20AGRICULTURE%20INTELLIGENCE%20CLOUD/ml/vision/disease_vision_pipeline.py) | Strict image validation, deterministic augmentation, `SpatialLeafCNN` (PyTorch `Conv2d`), precision/recall/F1 + confusion matrix, Shannon entropy certainty & `8x8` spatial occlusion saliency | `data/models/*.pt` + `/api/v1/disease/analyze-explain` |
| **MLOps Lifecycle & Rollback** | [`model_manager.py`](file:///c:/Users/JK/Desktop/AI-POWERED%20AGRICULTURE%20INTELLIGENCE%20CLOUD/ml/mlops/model_manager.py) | Reproducible seed & hyperparameter tracking, artifact checksum persistence, promotion to production & one-click rollback | `ml_experiment_runs` (`8db74d1b1d46`), `model_versions`, `ai_models` |
| **Explainable AI (XAI)** | [`explainability.py`](file:///c:/Users/JK/Desktop/AI-POWERED%20AGRICULTURE%20INTELLIGENCE%20CLOUD/ml/mlops/explainability.py) | Symmetric marginal Shapley attribution across crop, yield, soil, multimodal & weather-risk models + counterfactual intervention search | `/api/v1/mlops/explain`, `/api/v1/mlops/explain/counterfactual` |
| **6-Domain Recommendations** | [`recommendation_service.py`](file:///c:/Users/JK/Desktop/AI-POWERED%20AGRICULTURE%20INTELLIGENCE%20CLOUD/backend/app/services/recommendation_service.py) | Unified recommendations across crop, irrigation, fertilizer, disease prevention, harvest & profitability with confidence, supporting data, assumptions & limitations | `/api/v1/recommendations/holistic/{field_id}` |
| **Grounded RAG Assistant** | [`rag_service.py`](file:///c:/Users/JK/Desktop/AI-POWERED%20AGRICULTURE%20INTELLIGENCE%20CLOUD/backend/app/services/rag_service.py) | Global KB + verified tenant-isolated SOP retrieval (`tenant_knowledge_docs`), RBAC economic scoping, live farm context & out-of-domain safe abstention | `knowledge_articles`, `tenant_knowledge_docs` |

## 2. Dataset Provenance & Governance

All tabular and vision simulators are explicitly labeled with `synthetic_*` provenance metadata alongside deterministic physics/agronomy formulas (ET0, NDVI/EVI/NDWI/SAVI, NPK nutrient balance, break-even economics), cleanly separated from live tenant field observations and uploaded lab/sensor measurements.
