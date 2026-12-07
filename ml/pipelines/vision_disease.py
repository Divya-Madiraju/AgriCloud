"""MODELS 04 & 05: Crop Disease Detection (PyTorch + Image Feature Extractor) & Pest Identification."""

from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Any, Dict

import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split

DISEASE_CLASSES = ["Healthy Leaf", "Nitrogen Chlorosis", "Leaf Blight", "Powdery Mildew", "Rust Spot"]
TREATMENT_PLANS = {
    "Healthy Leaf": "No disease intervention required. Continue routine scouting.",
    "Nitrogen Chlorosis": "Apply foliar urea (1-2%) or top-dress nitrogen based on soil sample.",
    "Leaf Blight": "Remove heavily infected leaves, improve airflow, and apply copper/Trichoderma bio-fungicide.",
    "Powdery Mildew": "Apply sulfur-based or potassium bicarbonate spray during cool morning hours.",
    "Rust Spot": "Monitor humidity and apply recommended triazole/strobilurin or neem-based fungicide.",
}


class LeafDiseaseNet(nn.Module):
    """Lightweight PyTorch neural classifier operating on extracted RGB/lesion image descriptors."""

    def __init__(self, in_features: int = 8, num_classes: int = 5) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_features, 32),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(32, 16),
            nn.ReLU(),
            nn.Linear(16, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


def extract_leaf_features(image_bytes: bytes) -> Dict[str, float]:
    """Extract normalized color, greenness, chlorosis, and lesion variance features from leaf image."""
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB").resize((96, 96))
    arr = np.asarray(img, dtype=np.float32) / 255.0
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]

    excess_green = float(np.mean(2.0 * g - r - b))
    yellow_ratio = float(np.mean((r > 0.55) & (g > 0.55) & (b < 0.35)))
    brown_spot_ratio = float(np.mean((r > 0.4) & (g < 0.38) & (b < 0.28)))
    bright_mildew_ratio = float(np.mean((r > 0.78) & (g > 0.78) & (b > 0.78)))
    rust_ratio = float(np.mean((r > 0.6) & (g > 0.25) & (g < 0.5) & (b < 0.25)))

    return {
        "mean_r": round(float(np.mean(r)), 4),
        "mean_g": round(float(np.mean(g)), 4),
        "mean_b": round(float(np.mean(b)), 4),
        "excess_green": round(excess_green, 4),
        "yellow_ratio": round(yellow_ratio, 4),
        "brown_spot_ratio": round(brown_spot_ratio, 4),
        "bright_mildew_ratio": round(bright_mildew_ratio, 4),
        "rust_ratio": round(rust_ratio, 4),
    }


@dataclass
class DiseaseVisionModel:
    model: LeafDiseaseNet
    metrics: Dict[str, Any]
    version: str = "torch-leafnet-v1.0.0"

    @classmethod
    def train(cls, seed: int = 42) -> "DiseaseVisionModel":
        torch.manual_seed(seed)
        rng = np.random.default_rng(seed)

        # Synthetic visual feature descriptors per disease class
        prototypes = [
            [0.22, 0.58, 0.20, 0.74, 0.02, 0.02, 0.01, 0.01],  # Healthy
            [0.58, 0.60, 0.20, 0.42, 0.45, 0.04, 0.02, 0.03],  # Chlorosis
            [0.45, 0.32, 0.20, -0.01, 0.12, 0.48, 0.03, 0.10], # Blight
            [0.72, 0.72, 0.70, 0.02, 0.05, 0.04, 0.52, 0.02],  # Mildew
            [0.64, 0.35, 0.18, -0.12, 0.10, 0.14, 0.02, 0.50], # Rust
        ]
        X_list, y_list = [], []
        for label, proto in enumerate(prototypes):
            for _ in range(120):
                noise = rng.normal(0, 0.06, size=8)
                X_list.append(np.clip(np.array(proto) + noise, -1.0, 1.0))
                y_list.append(label)

        X = np.array(X_list, dtype=np.float32)
        y = np.array(y_list, dtype=np.int64)
        X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=seed, stratify=y)

        net = LeafDiseaseNet()
        opt = torch.optim.Adam(net.parameters(), lr=0.02)
        criterion = nn.CrossEntropyLoss()

        net.train()
        tx = torch.tensor(X_tr)
        ty = torch.tensor(y_tr)
        for _ in range(80):
            opt.zero_grad()
            loss = criterion(net(tx), ty)
            loss.backward()
            opt.step()

        net.eval()
        with torch.no_grad():
            preds = torch.argmax(net(torch.tensor(X_te)), dim=1).numpy()

        metrics = {
            "accuracy": round(float(accuracy_score(y_te, preds)), 4),
            "f1_macro": round(float(f1_score(y_te, preds, average="macro")), 4),
            "test_samples": int(len(y_te)),
            "dataset_provenance": "synthetic_leaf_descriptor_simulation",
        }
        return cls(model=net, metrics=metrics)

    def predict_image(self, image_bytes: bytes) -> Dict[str, Any]:
        feats = extract_leaf_features(image_bytes)
        vec = np.array(
            [[
                feats["mean_r"],
                feats["mean_g"],
                feats["mean_b"],
                feats["excess_green"],
                feats["yellow_ratio"],
                feats["brown_spot_ratio"],
                feats["bright_mildew_ratio"],
                feats["rust_ratio"],
            ]],
            dtype=np.float32,
        )
        self.model.eval()
        with torch.no_grad():
            logits = self.model(torch.tensor(vec))
            probs = torch.softmax(logits, dim=1).numpy()[0]

        idx = int(np.argmax(probs))
        disease = DISEASE_CLASSES[idx]
        conf = round(float(probs[idx]), 4)
        severity = "none" if disease == "Healthy Leaf" else ("high" if conf > 0.78 else "moderate")
        return {
            "predicted_disease": disease,
            "confidence": conf,
            "severity": severity,
            "treatment_plan": TREATMENT_PLANS[disease],
            "visual_features": feats,
            "model_version": self.version,
        }


@dataclass
class PestIdentificationModel:
    """MODEL 05: Pest Identification & Infestation Severity Classification."""

    clf: RandomForestClassifier
    metrics: Dict[str, Any]
    version: str = "pest-rf-v1.0.0"

    @classmethod
    def train(cls, seed: int = 42) -> "PestIdentificationModel":
        rng = np.random.default_rng(seed)
        pests = ["Aphids", "Fall Armyworm", "Whitefly", "Stem Borer", "Low Risk / None"]
        # [trap_count, leaf_damage_pct, humidity_pct]
        centers = [(18, 15, 76), (32, 38, 70), (24, 22, 82), (14, 30, 68), (2, 3, 55)]
        X_rows, y_rows = [], []
        for name, c in zip(pests, centers):
            for _ in range(90):
                X_rows.append(
                    [
                        max(0, c[0] + rng.normal(0, 4)),
                        np.clip(c[1] + rng.normal(0, 5), 0, 100),
                        np.clip(c[2] + rng.normal(0, 6), 15, 99),
                    ]
                )
                y_rows.append(name)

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
                "f1_macro": round(float(f1_score(y_te, preds, average="macro")), 4),
                "dataset_provenance": "synthetic_ipm_simulation",
            },
        )

    def predict(self, trap_count: int, leaf_damage_pct: float, humidity_pct: float, species_hint: str | None = None) -> Dict[str, Any]:
        vec = np.array([[trap_count, leaf_damage_pct, humidity_pct]])
        probs = self.clf.predict_proba(vec)[0]
        idx = int(np.argmax(probs))
        pest = species_hint or str(self.clf.classes_[idx])
        conf = round(float(probs[idx]), 4)
        if trap_count >= 25 or leaf_damage_pct >= 25:
            level = "high"
            rec = f"Immediate IPM action for {pest}: deploy biological controls and targeted treatment."
        elif trap_count >= 10 or leaf_damage_pct >= 10:
            level = "moderate"
            rec = f"Monitor {pest} traps every 48h and apply neem/biopesticide buffer."
        else:
            level = "low"
            rec = "Below economic threshold; continue weekly scouting."
        return {
            "pest_species": pest,
            "infestation_level": level,
            "confidence": conf,
            "ipm_recommendation": rec,
        }


_CACHED_DISEASE: DiseaseVisionModel | None = None
_CACHED_PEST: PestIdentificationModel | None = None


def get_disease_model() -> DiseaseVisionModel:
    global _CACHED_DISEASE
    if _CACHED_DISEASE is None:
        _CACHED_DISEASE = DiseaseVisionModel.train()
    return _CACHED_DISEASE


def get_pest_model() -> PestIdentificationModel:
    global _CACHED_PEST
    if _CACHED_PEST is None:
        _CACHED_PEST = PestIdentificationModel.train()
    return _CACHED_PEST
