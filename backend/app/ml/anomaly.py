"""Vehicle telemetry anomaly detection (Isolation Forest).

Flags vehicles whose GPS behaviour is unusual compared with normal movement: large
deviation from the planned corridor, or a long unexplained stop. Trained on synthetic
"normal" telemetry at start-up; retrain on real GPS history when available.
"""
from __future__ import annotations

import logging

import numpy as np
from sklearn.ensemble import IsolationForest

log = logging.getLogger("ner.anomaly")

OFF_ROUTE_LIMIT_KM = 2.0
STOP_LIMIT_MIN = 45.0
# A sample that already breaches an operational limit is reported unless the forest
# scores it as clearly normal (decision_function >= margin).
SCORE_MARGIN = 0.05


class TelemetryAnomalyModel:
    def __init__(self, seed: int = 7) -> None:
        self.seed = seed
        self.model: IsolationForest | None = None

    @staticmethod
    def _row(speed_kmph: float, expected_kmph: float, off_route_km: float, stationary_min: float) -> list[float]:
        ratio = speed_kmph / expected_kmph if expected_kmph > 0 else 0.0
        return [speed_kmph, min(ratio, 3.0), off_route_km, stationary_min]

    def train(self, n: int = 3000) -> "TelemetryAnomalyModel":
        rng = np.random.default_rng(self.seed)
        expected = rng.uniform(20, 60, n)
        speed = np.clip(expected * rng.normal(0.9, 0.12, n), 0, None)
        ratio = np.clip(speed / expected, 0, 3.0)
        off_route = np.abs(rng.normal(0.0, 0.3, n))
        stationary = np.clip(rng.exponential(3.0, n), 0, 20)
        X = np.column_stack([speed, ratio, off_route, stationary])
        self.model = IsolationForest(n_estimators=150, contamination=0.02, random_state=self.seed)
        self.model.fit(X)
        log.info("Telemetry anomaly model trained")
        return self

    def is_anomalous(self, speed_kmph: float, expected_kmph: float, off_route_km: float, stationary_min: float) -> bool:
        """An operational limit must be exceeded (keeps false alarms low for normal stops such
        as fuel or checkpoints) AND the Isolation Forest must not consider the sample normal."""
        if off_route_km <= OFF_ROUTE_LIMIT_KM and stationary_min <= STOP_LIMIT_MIN:
            return False
        row = np.array([self._row(speed_kmph, expected_kmph, off_route_km, stationary_min)])
        return bool(self.model.decision_function(row)[0] < SCORE_MARGIN)
