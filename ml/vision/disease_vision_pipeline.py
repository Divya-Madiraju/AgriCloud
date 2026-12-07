"""Production Computer Vision Leaf Health Pipeline with Spatial CNN, Augmentation & Occlusion Saliency."""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch
import torch.nn as nn
from PIL import Image, ImageEnhance, ImageOps, UnidentifiedImageError
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split

from ml.pipelines.vision_disease import DISEASE_CLASSES, TREATMENT_PLANS, extract_leaf_features

MAX_IMAGE_BYTES = 10 * 1024 * 1024
MIN_IMAGE_DIM = 16
TARGET_SIZE = (48, 48)


def validate_leaf_image(image_bytes: bytes) -> Tuple[int, int, str]:
    """Validate uploaded leaf image buffer for size, readability, and minimum dimensions."""
    if not image_bytes:
        raise ValueError("Empty image buffer supplied")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise ValueError(f"Image exceeds max size of {MAX_IMAGE_BYTES} bytes")
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(image_bytes)) as img2:
            fmt = img2.format or "UNKNOWN"
            w, h = img2.size
            if w < MIN_IMAGE_DIM or h < MIN_IMAGE_DIM:
                raise ValueError(f"Image dimensions ({w}x{h}) below minimum {MIN_IMAGE_DIM}x{MIN_IMAGE_DIM}")
            return int(w), int(h), str(fmt)
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        if "below minimum" in str(exc) or "Empty image" in str(exc) or "exceeds max" in str(exc):
            raise
        raise ValueError(f"Corrupt or unsupported image payload: {exc}") from exc


def preprocess_and_augment(
    image_bytes: bytes,
    augment: bool = False,
    seed: int = 42,
    size: Tuple[int, int] = TARGET_SIZE,
) -> np.ndarray:
    """Validate, convert to RGB, optionally augment, and return normalized float32 tensor (3, H, W)."""
    validate_leaf_image(image_bytes)
    rng = np.random.default_rng(seed)

    with Image.open(io.BytesIO(image_bytes)) as img:
        rgb = img.convert("RGB").resize(size)
        if augment:
            if rng.random() > 0.5:
                rgb = ImageOps.mirror(rgb)
            angle = float(rng.uniform(-12.0, 12.0))
            rgb = rgb.rotate(angle, fillcolor=(45, 95, 45))
            rgb = ImageEnhance.Brightness(rgb).enhance(float(rng.uniform(0.88, 1.12)))
            rgb = ImageEnhance.Contrast(rgb).enhance(float(rng.uniform(0.90, 1.12)))

        arr = np.asarray(rgb, dtype=np.float32) / 255.0
    # CHW layout
    return np.transpose(arr, (2, 0, 1))


def _synthesize_leaf_tensor(class_idx: int, rng: np.random.Generator, size: int = 48) -> np.ndarray:
    """Synthesize spatial 3xHxW RGB leaf patches with localized visual pathology patterns."""
    img = np.zeros((3, size, size), dtype=np.float32)
    # Healthy green base canopy
    img[0] = rng.normal(0.20, 0.04, (size, size))
    img[1] = rng.normal(0.58, 0.05, (size, size))
    img[2] = rng.normal(0.19, 0.04, (size, size))

    if class_idx == 1:  # Nitrogen Chlorosis -> broad yellowing across leaf lamina
        img[0] += 0.42
        img[1] += 0.14
        img[2] -= 0.04
    elif class_idx == 2:  # Leaf Blight -> dark necrotic circular/elliptic lesions
        for _ in range(4):
            cy = int(rng.integers(8, size - 8))
            cx = int(rng.integers(8, size - 8))
            r = int(rng.integers(4, 9))
            img[0, cy - r : cy + r, cx - r : cx + r] = 0.44
            img[1, cy - r : cy + r, cx - r : cx + r] = 0.22
            img[2, cy - r : cy + r, cx - r : cx + r] = 0.12
    elif class_idx == 3:  # Powdery Mildew -> bright white fungal dusting clusters
        for _ in range(5):
            cy = int(rng.integers(6, size - 6))
            cx = int(rng.integers(6, size - 6))
            r = int(rng.integers(3, 8))
            img[:, cy - r : cy + r, cx - r : cx + r] = 0.88
    elif class_idx == 4:  # Rust Spot -> orange-red pustule clusters
        for _ in range(5):
            cy = int(rng.integers(6, size - 6))
            cx = int(rng.integers(6, size - 6))
            r = int(rng.integers(3, 6))
            img[0, cy - r : cy + r, cx - r : cx + r] = 0.78
            img[1, cy - r : cy + r, cx - r : cx + r] = 0.30
            img[2, cy - r : cy + r, cx - r : cx + r] = 0.08

    return np.clip(img, 0.0, 1.0)


class SpatialLeafCNN(nn.Module):
    """2D Convolutional Neural Network for spatially localized plant pathology classification."""

    def __init__(self, num_classes: int = 5) -> None:
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 12, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(12, 24, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.AdaptiveAvgPool2d((4, 4)),
        )
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Linear(24 * 4 * 4, 32),
            nn.ReLU(),
            nn.Linear(32, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.classifier(self.features(x))


@dataclass
class ProductionVisionPipeline:
    net: SpatialLeafCNN
    metrics: Dict[str, Any]
    version: str = "vision-spatial-cnn-v1.0.0"

    @classmethod
    def train(cls, seed: int = 42, epochs: int = 18) -> "ProductionVisionPipeline":
        torch.manual_seed(seed)
        rng = np.random.default_rng(seed)

        X_list, y_list = [], []
        for cls_idx in range(len(DISEASE_CLASSES)):
            for _ in range(60):
                X_list.append(_synthesize_leaf_tensor(cls_idx, rng, size=TARGET_SIZE[0]))
                y_list.append(cls_idx)

        X = np.stack(X_list, axis=0).astype(np.float32)
        y = np.array(y_list, dtype=np.int64)
        X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, random_state=seed, stratify=y)

        net = SpatialLeafCNN(num_classes=len(DISEASE_CLASSES))
        opt = torch.optim.Adam(net.parameters(), lr=0.015)
        crit = nn.CrossEntropyLoss()

        tx = torch.tensor(X_tr)
        ty = torch.tensor(y_tr)
        net.train()
        for _ in range(epochs):
            opt.zero_grad()
            loss = crit(net(tx), ty)
            loss.backward()
            opt.step()

        net.eval()
        with torch.no_grad():
            logits_te = net(torch.tensor(X_te))
            preds_te = torch.argmax(logits_te, dim=1).numpy()

        cm = confusion_matrix(y_te, preds_te, labels=list(range(len(DISEASE_CLASSES)))).tolist()
        metrics = {
            "accuracy": round(float(accuracy_score(y_te, preds_te)), 4),
            "precision_macro": round(float(precision_score(y_te, preds_te, average="macro", zero_division=0)), 4),
            "recall_macro": round(float(recall_score(y_te, preds_te, average="macro", zero_division=0)), 4),
            "f1_macro": round(float(f1_score(y_te, preds_te, average="macro", zero_division=0)), 4),
            "confusion_matrix": cm,
            "classes": DISEASE_CLASSES,
            "test_samples": int(len(y_te)),
            "dataset_provenance": "synthetic_spatial_leaf_lesion_simulation",
        }
        return cls(net=net, metrics=metrics)

    def save_weights(self, target_path: str | Path) -> Dict[str, Any]:
        fpath = Path(target_path)
        fpath.parent.mkdir(parents=True, exist_ok=True)
        torch.save(self.net.state_dict(), fpath)
        digest = hashlib.sha256(fpath.read_bytes()).hexdigest()
        return {"artifact_path": fpath.as_posix(), "sha256": digest}

    @classmethod
    def load_weights(
        cls,
        source_path: str | Path,
        metrics: Optional[Dict[str, Any]] = None,
        expected_sha256: Optional[str] = None,
    ) -> "ProductionVisionPipeline":
        fpath = Path(source_path)
        if not fpath.exists():
            raise FileNotFoundError(f"Vision weights not found: {source_path}")
        if expected_sha256:
            actual = hashlib.sha256(fpath.read_bytes()).hexdigest()
            if actual != expected_sha256:
                raise ValueError(f"Vision weights checksum mismatch: {actual} != {expected_sha256}")
        net = SpatialLeafCNN(num_classes=len(DISEASE_CLASSES))
        state = torch.load(fpath, map_location="cpu", weights_only=True)
        net.load_state_dict(state)
        net.eval()
        return cls(net=net, metrics=metrics or {"loaded_from_disk": True})

    def explain_and_predict(
        self,
        image_bytes: bytes,
        crop_name: str = "tomato",
        grid_size: int = 8,
    ) -> Dict[str, Any]:
        """Validate image, run Spatial CNN inference, compute certainty & 8x8 occlusion saliency heatmap."""
        w, h, fmt = validate_leaf_image(image_bytes)
        tensor_np = preprocess_and_augment(image_bytes, augment=False)
        visual_feats = extract_leaf_features(image_bytes)

        self.net.eval()
        with torch.no_grad():
            logits = self.net(torch.tensor(tensor_np[None, ...]))
            probs = torch.softmax(logits, dim=1).numpy()[0]

        top_idx = int(np.argmax(probs))
        top_prob = float(probs[top_idx])
        disease = DISEASE_CLASSES[top_idx]

        # Normalized Shannon entropy calibration certainty [0..1]
        entropy = -float(np.sum(probs * np.log(np.clip(probs, 1e-9, 1.0))))
        max_ent = float(np.log(len(DISEASE_CLASSES)))
        calibration_certainty = round(max(0.0, 1.0 - entropy / max_ent), 4)

        # Compute grid_size x grid_size spatial occlusion saliency
        ch, ph, pw = tensor_np.shape
        step_y = max(1, ph // grid_size)
        step_x = max(1, pw // grid_size)
        neutral = float(np.mean(tensor_np))

        raw_map = np.zeros((grid_size, grid_size), dtype=np.float32)
        with torch.no_grad():
            for gy in range(grid_size):
                for gx in range(grid_size):
                    occluded = tensor_np.copy()
                    y0, y1 = gy * step_y, min(ph, (gy + 1) * step_y)
                    x0, x1 = gx * step_x, min(pw, (gx + 1) * step_x)
                    occluded[:, y0:y1, x0:x1] = neutral
                    occ_logits = self.net(torch.tensor(occluded[None, ...]))
                    occ_prob = float(torch.softmax(occ_logits, dim=1).numpy()[0][top_idx])
                    raw_map[gy, gx] = max(0.0, top_prob - occ_prob)

        max_drop = float(np.max(raw_map))
        norm_map = raw_map / max_drop if max_drop > 1e-6 else raw_map
        heatmap = [[round(float(v), 3) for v in row] for row in norm_map]

        hotspots = []
        for gy in range(grid_size):
            for gx in range(grid_size):
                if norm_map[gy, gx] >= 0.55:
                    hotspots.append({"row": gy, "col": gx, "importance": round(float(norm_map[gy, gx]), 3)})
        hotspots.sort(key=lambda c: c["importance"], reverse=True)

        severity = "none" if disease == "Healthy Leaf" else ("high" if top_prob >= 0.72 else "moderate")
        return {
            "crop_name": crop_name,
            "image_metadata": {"width": w, "height": h, "format": fmt},
            "predicted_disease": disease,
            "confidence": round(top_prob, 4),
            "calibration_certainty": calibration_certainty,
            "class_probabilities": {
                cls_name: round(float(probs[i]), 4) for i, cls_name in enumerate(DISEASE_CLASSES)
            },
            "severity": severity,
            "treatment_plan": TREATMENT_PLANS[disease],
            "visual_features": visual_feats,
            "explainability": {
                "method": "spatial_occlusion_saliency",
                "grid_size": grid_size,
                "max_probability_drop": round(max_drop, 4),
                "heatmap": heatmap,
                "top_hotspots": hotspots[:6],
            },
            "model_version": self.version,
            "evaluation_metrics": self.metrics,
        }


_CACHED_VISION: ProductionVisionPipeline | None = None


def get_production_vision_pipeline() -> ProductionVisionPipeline:
    global _CACHED_VISION
    if _CACHED_VISION is None:
        _CACHED_VISION = ProductionVisionPipeline.train()
    return _CACHED_VISION
