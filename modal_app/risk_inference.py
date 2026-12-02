"""Modal deployment of the disruption-risk model (scalable AI inference).

Deploy (from the repository root):
    pip install modal && modal setup
    modal deploy modal_app/risk_inference.py

Copy the printed endpoint URL into the backend setting MODAL_INFERENCE_URL. The backend then
sends corridor feature rows here and falls back to its local model if the call fails.
"""
import sys
from pathlib import Path

import modal

APP_DIR = Path(__file__).resolve().parent.parent / "backend" / "app"

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(
        "numpy>=1.26,<3",
        "scikit-learn>=1.5,<2",
        "xgboost>=2.1,<3",
        "shap>=0.46,<0.48",
        "fastapi[standard]",
    )
    .add_local_dir(str(APP_DIR), remote_path="/root/app")
)

app = modal.App("ner-risk-inference", image=image)


@app.cls()
class RiskService:
    @modal.enter()
    def load(self) -> None:
        sys.path.insert(0, "/root")
        from app.ml.risk_model import FEATURES, RiskModel

        self.features = FEATURES
        self.model = RiskModel().train()

    @modal.fastapi_endpoint(method="POST")
    def predict(self, payload: dict) -> dict:
        import numpy as np
        from fastapi import HTTPException

        rows = np.asarray(payload.get("rows", []), dtype=float)
        if rows.ndim != 2 or rows.shape[0] == 0 or rows.shape[1] != len(self.features):
            raise HTTPException(status_code=422, detail=f"rows must be a non-empty list of {len(self.features)}-value rows")
        risk, factors = self.model.predict_and_explain(rows)
        return {"risk": [float(x) for x in risk], "factors": factors, "backend": self.model.backend}
