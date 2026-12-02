"""Client for the optional Modal-hosted risk inference endpoint (see /modal_app)."""
from __future__ import annotations

import numpy as np


def predict(url: str, X: np.ndarray, timeout: float = 30.0) -> tuple[np.ndarray, list[list[dict]]]:
    import httpx

    rows = np.atleast_2d(np.asarray(X, dtype=float))
    resp = httpx.post(url, json={"rows": rows.tolist()}, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()
    risk = np.asarray(data["risk"], dtype=float)
    factors = data["factors"]
    if len(risk) != len(rows) or len(factors) != len(rows):
        raise ValueError("Modal endpoint returned an unexpected number of rows")
    return risk, factors
