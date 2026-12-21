"""Phase-2 report routes: serve precomputed analysis files; never fabricate data."""
import json
from pathlib import Path
from fastapi import APIRouter, HTTPException

from src.api.config import settings

router = APIRouter(tags=["Phase 2 Analysis"])

_REPORTS = {
    "model-comparison": "phase2_model_comparison.json",
    "policy-comparison": "phase2_policy_comparison.json",
    "anomalies": "phase2_anomalies.json",
    "feature-importance": "phase2_feature_importance.json",
}


def _load(key: str) -> dict:
    path: Path = settings.base_dir / "reports" / _REPORTS[key]
    if not path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"Phase-2 report '{_REPORTS[key]}' not generated yet. "
                   "Run run_phase2_models.py and run_phase2_analysis.py first.",
        )
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/phase2/model-comparison")
async def model_comparison() -> dict:
    """Phase-1 vs Phase-2 model metrics against persistence/majority baselines."""
    return {"system_label": "DATASET REPLAY / SIMULATION", **_load("model-comparison")}


@router.get("/phase2/policy-comparison")
async def policy_comparison() -> dict:
    """Fan/light strategy comparison with ASSUMPTION-BASED energy proxy (not measured)."""
    return {"system_label": "DATASET REPLAY / SIMULATION", **_load("policy-comparison")}


@router.get("/phase2/anomalies")
async def anomalies() -> dict:
    """Unsupervised sensor-jump anomaly summary (no ground-truth labels exist)."""
    return {"system_label": "DATASET REPLAY / SIMULATION", **_load("anomalies")}



@router.get("/phase2/feature-importance")
async def feature_importance() -> dict:
    """Permutation importance of the Phase-2 occupancy model (validation split)."""
    return {"system_label": "DATASET REPLAY / SIMULATION", **_load("feature-importance")}
