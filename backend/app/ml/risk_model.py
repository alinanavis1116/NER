"""Route-disruption risk model.

Predicts the probability that a corridor is disrupted (landslide, flood, road damage,
congestion collapse) in the next 24 hours from weather, terrain, asset-condition and
recent-incident features.

Training data: no historical disruption log is available inside this repository, so the
model is trained at start-up on a synthetic dataset generated from a physically-motivated
risk function (rain x slope x landslide susceptibility, flood-prone stretches, weak
bridges, ...). Replace `synthetic_dataset()` with real disruption records (BRO / PWD /
NDMA / field reports) and the rest of the pipeline stays unchanged.

Estimator: XGBoost when installed, otherwise scikit-learn RandomForest.
Explanations: SHAP TreeExplainer when available, otherwise a model-agnostic occlusion
approximation (probability change when one feature is reset to its training mean).

This module deliberately has no web / database imports so it can also run on Modal.
"""
from __future__ import annotations

import logging
from typing import Any

import numpy as np
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

log = logging.getLogger("ner.risk_model")

FEATURES = [
    "rain_24h",
    "rain_48h_forecast",
    "slope_deg",
    "landslide_susceptibility",
    "flood_prone",
    "road_condition",
    "bridge_condition",
    "traffic_index",
    "recent_incidents",
    "monsoon",
]

FEATURE_LABELS = {
    "rain_24h": "Rainfall, last 24 h",
    "rain_48h_forecast": "Forecast rainfall, next 48 h",
    "slope_deg": "Terrain slope",
    "landslide_susceptibility": "Landslide susceptibility",
    "flood_prone": "Flood-prone stretch",
    "road_condition": "Road condition",
    "bridge_condition": "Bridge condition",
    "traffic_index": "Traffic congestion",
    "recent_incidents": "Recent nearby incidents",
    "monsoon": "Monsoon season",
}

# Which disruption cause a dominant feature points to (keys of services.i18n causes).
FEATURE_CAUSE = {
    "rain_24h": "heavy_rain",
    "rain_48h_forecast": "heavy_rain",
    "slope_deg": "landslide",
    "landslide_susceptibility": "landslide",
    "flood_prone": "flood",
    "road_condition": "road_damage",
    "bridge_condition": "bridge_issue",
    "traffic_index": "traffic",
    "recent_incidents": "weather_terrain",
    "monsoon": "heavy_rain",
}


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


def synthetic_dataset(n: int = 6000, seed: int = 42) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    rain24 = np.clip(rng.gamma(0.7, 28.0, n), 0, 260)
    rain48 = np.clip(rng.gamma(0.7, 30.0, n), 0, 300)
    slope = rng.uniform(0, 14, n)
    landslide = rng.uniform(0, 1, n)
    flood = (rng.random(n) < 0.3).astype(float)
    road = rng.uniform(0.3, 1.0, n)
    bridge = np.where(rng.random(n) < 0.3, 1.0, rng.uniform(0.4, 1.0, n))
    traffic = rng.uniform(0, 1, n)
    recent = np.clip(rng.poisson(0.5, n), 0, 6).astype(float)
    monsoon = (rng.random(n) < 0.5).astype(float)

    saturation = np.clip(rain24 / 80.0, 0, 1)
    slide = landslide * (0.4 + slope / 20.0) * saturation**1.2 * 5.0
    flooding = flood * np.clip((rain24 + 0.6 * rain48) / 120.0, 0, 1.5) * 3.0
    structural = (1 - road) * 1.2 + (1 - bridge) * np.clip(rain24 / 60.0, 0, 1.5)
    logit = (
        -3.4
        + slide
        + flooding
        + structural
        + 0.9 * traffic * (rain24 > 20)
        + 0.35 * np.minimum(recent, 4)
        + 0.4 * monsoon
        + 0.012 * rain48
    )
    y = (rng.random(n) < _sigmoid(logit)).astype(int)
    X = np.column_stack([rain24, rain48, slope, landslide, flood, road, bridge, traffic, recent, monsoon])
    return X.astype(float), y


def _make_estimator(seed: int) -> tuple[str, Any]:
    try:
        from xgboost import XGBClassifier

        return "xgboost", XGBClassifier(
            n_estimators=160,
            max_depth=4,
            learning_rate=0.08,
            subsample=0.9,
            colsample_bytree=0.9,
            eval_metric="logloss",
            random_state=seed,
            n_jobs=1,
        )
    except Exception:  # xgboost missing or broken -> Random Forest
        from sklearn.ensemble import RandomForestClassifier

        return "random_forest", RandomForestClassifier(
            n_estimators=200, max_depth=8, min_samples_leaf=5, random_state=seed, n_jobs=1
        )


def positive_class_values(values: Any) -> np.ndarray:
    """Normalise the different shapes SHAP returns to an (n_samples, n_features) array."""
    if isinstance(values, list):  # older SHAP: one array per class
        values = values[-1]
    arr = np.asarray(values, dtype=float)
    if arr.ndim == 3:  # newer SHAP: (n_samples, n_features, n_classes)
        arr = arr[:, :, -1]
    return arr


class RiskModel:
    def __init__(self, seed: int = 42):
        self.seed = seed
        self.model: Any = None
        self.backend = "untrained"
        self.metrics: dict[str, Any] = {}
        self.baseline = np.zeros(len(FEATURES))
        self.explainer: Any = None

    # ------------------------------------------------------------------ training
    def train(self, n: int = 6000) -> "RiskModel":
        X, y = synthetic_dataset(n, self.seed)
        X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=self.seed, stratify=y)
        self.backend, self.model = _make_estimator(self.seed)
        self.model.fit(X_tr, y_tr)
        auc = float(roc_auc_score(y_te, self.model.predict_proba(X_te)[:, 1]))
        self.baseline = X_tr.mean(axis=0)
        self.metrics = {"backend": self.backend, "auc": round(auc, 4), "train_rows": int(len(X_tr))}
        try:
            import shap

            self.explainer = shap.TreeExplainer(self.model)
            self.metrics["explainer"] = "shap"
        except Exception as exc:
            self.explainer = None
            self.metrics["explainer"] = "occlusion"
            log.info("SHAP unavailable (%s); using occlusion explanations", exc)
        log.info("Risk model ready: %s", self.metrics)
        return self

    # ---------------------------------------------------------------- prediction
    def predict(self, X: np.ndarray) -> np.ndarray:
        X = np.atleast_2d(np.asarray(X, dtype=float))
        return self.model.predict_proba(X)[:, 1]

    def contributions(self, X: np.ndarray) -> np.ndarray:
        X = np.atleast_2d(np.asarray(X, dtype=float))
        if self.explainer is not None:
            try:
                arr = positive_class_values(self.explainer.shap_values(X))
                if arr.shape == X.shape:
                    return arr
            except Exception as exc:
                log.warning("SHAP failed (%s); falling back to occlusion", exc)
        return self._occlusion(X)

    def _occlusion(self, X: np.ndarray) -> np.ndarray:
        base = self.predict(X)
        out = np.zeros_like(X, dtype=float)
        for j in range(X.shape[1]):
            Xb = X.copy()
            Xb[:, j] = self.baseline[j]
            out[:, j] = base - self.predict(Xb)
        return out

    def top_factors(self, X: np.ndarray, k: int = 3) -> list[list[dict]]:
        X = np.atleast_2d(np.asarray(X, dtype=float))
        contrib = self.contributions(X)
        result: list[list[dict]] = []
        for i in range(X.shape[0]):
            order = np.argsort(-np.abs(contrib[i]))[:k]
            factors = []
            for j in order:
                if abs(contrib[i, j]) < 1e-4:
                    continue
                factors.append(
                    {
                        "feature": FEATURES[j],
                        "label": FEATURE_LABELS[FEATURES[j]],
                        "value": round(float(X[i, j]), 2),
                        "impact": round(float(contrib[i, j]), 4),
                    }
                )
            result.append(factors)
        return result

    def predict_and_explain(self, X: np.ndarray) -> tuple[np.ndarray, list[list[dict]]]:
        return self.predict(X), self.top_factors(X)
