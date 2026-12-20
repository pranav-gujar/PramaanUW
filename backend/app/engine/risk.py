"""Risk Scorecard Inference, Exact Additive Point Attribution & Challenger Guard."""

import json
import math
import pickle
from typing import Any, Dict, List

import numpy as np

from app.config import ARTIFACTS_DIR
from app.ml.train import FACTOR, FEATURE_LABELS, FEATURE_NAMES, MODEL_VERSION, OFFSET, train_and_save
from app.schemas import ApplicationInput

_CACHE: Dict[str, Any] = {}

COLLATERAL_RISK_MAP = {
    "rera_flat": 0.0,
    "freehold": 1.0,
    "society_patta": 2.0,
    "gram_panchayat": 3.0,
    "lal_dora": 4.0,
}

TIER_NUM_MAP = {"tier1": 0.0, "tier2": 1.0, "tier3": 2.0}


def _ensure_loaded() -> Dict[str, Any]:
    if "artifacts" in _CACHE:
        return _CACHE["artifacts"]
    pkl_path = ARTIFACTS_DIR / "scorecard_artifacts.pkl"
    art = None
    if pkl_path.exists():
        try:
            with open(pkl_path, "rb") as f:
                art = pickle.load(f)
        except Exception:
            # Handle cross-OS / scikit-learn version mismatch cleanly by retraining in-place
            art = None
    if art is None:
        train_and_save(ARTIFACTS_DIR)
        with open(pkl_path, "rb") as f:
            art = pickle.load(f)
    _CACHE["artifacts"] = art
    return art


def load_model_metrics() -> Dict[str, Any]:
    m_path = ARTIFACTS_DIR / "metrics.json"
    if not m_path.exists():
        return train_and_save(ARTIFACTS_DIR)
    with open(m_path, "r", encoding="utf-8") as f:
        return json.load(f)


def score_application(
    inp: ApplicationInput,
    bureau_data: Dict[str, Any],
    aa_data: Dict[str, Any],
    collateral: Dict[str, Any],
    effective_foir: float,
    effective_ltv: float,
    proposed_emi: float,
    policy: Dict[str, Any],
) -> Dict[str, Any]:
    art = _ensure_loaded()
    scaler = art["scaler"]
    lr = art["scorecard"]
    hgb = art["challenger"]

    # When bureau times out, use neutral conservative score=670 for estimate (policy rule still forces Smart Refer!)
    cibil = float(bureau_data.get("bureau_score") if bureau_data.get("bureau_score") is not None else 670.0)
    abb = float(aa_data.get("abb", inp.declared_monthly_income * 1.5))
    abb_emi_cover = min(10.0, abb / max(1.0, proposed_emi))

    raw_vec = {
        "cibil_score": cibil,
        "enquiries_6m": float(bureau_data.get("enquiries_6m", 1)),
        "dpd_12m": float(bureau_data.get("dpd_12m", 0)),
        "effective_foir": float(effective_foir),
        "effective_ltv": float(effective_ltv),
        "aa_bounces_12m": float(aa_data.get("bounces_12m", 0)),
        "abb_emi_cover": float(abb_emi_cover),
        "cash_deposit_pct": float(aa_data.get("cash_deposit_pct", 10.0)),
        "vintage_months": float(inp.vintage_months),
        "inflow_cv": float(aa_data.get("inflow_cv", 0.18)),
        "is_lap": 1.0 if inp.product_type == "LAP" else 0.0,
        "is_senp": 1.0 if inp.segment == "senp" else 0.0,
        "city_tier_num": TIER_NUM_MAP.get(inp.city_tier, 1.0),
        "collateral_risk_num": COLLATERAL_RISK_MAP.get(inp.collateral_type, 1.0),
        "avm_gap_pct": float(collateral.get("declared_vs_avm_gap_pct", 0.0)),
    }
    x = np.array([[raw_vec[f] for f in FEATURE_NAMES]], dtype=float)
    x_s = scaler.transform(x)

    # Exact logistic scorecard log-odds & point attribution (ZERO approximation error!)
    coefs = lr.coef_[0]
    intercept = float(lr.intercept_[0])
    contribs_logodds = x_s[0] * coefs
    total_logodds = intercept + float(np.sum(contribs_logodds))
    pd_scorecard = float(1.0 / (1.0 + math.exp(-max(-20, min(20, total_logodds)))))

    # Score = Offset - Factor * log_odds_bad
    raw_score = OFFSET - FACTOR * total_logodds
    scorecard_score = int(max(300, min(900, round(raw_score))))

    # Monotonic HistGBM Challenger
    pd_challenger = float(hgb.predict_proba(x)[0, 1])
    divergence = abs(pd_scorecard - pd_challenger)
    div_limit = float(policy.get("challenger_divergence_refer", 0.08))
    challenger_status = "DIVERGED_REFER" if divergence >= div_limit else "CONVERGED"

    # Per-feature exact additive point impact (-coef * x_s * FACTOR)
    attributions: List[Dict[str, Any]] = []
    for fname, val, c_lo in zip(FEATURE_NAMES, x[0], contribs_logodds):
        pts = round(float(-FACTOR * c_lo), 1)
        attributions.append({
            "feature": fname,
            "label": FEATURE_LABELS[fname],
            "observed": round(float(val), 3),
            "points_impact": pts,
            "direction": "favorable" if pts >= 0 else "adverse",
        })
    attributions.sort(key=lambda a: abs(a["points_impact"]), reverse=True)

    # PD-monotonic Risk Band & HHFL-realistic pricing
    if pd_scorecard <= 0.025:
        band = "A"
    elif pd_scorecard <= float(policy.get("pd_approve_cutoff", 0.055)):
        band = "B"
    elif pd_scorecard <= 0.11:
        band = "C"
    elif pd_scorecard <= float(policy.get("pd_refer_cutoff", 0.16)):
        band = "D"
    else:
        band = "E"

    base_rate = float(policy.get("hl_base_rate_pct", 9.25) if inp.product_type == "HL" else policy.get("lap_base_rate_pct", 11.25))
    spread_bps = float(policy.get("pricing_spreads_bps", {}).get(band, 195))
    interest_rate_pct = round(base_rate + spread_bps / 100.0, 2)

    favorable = [a for a in attributions if a["points_impact"] > 0][:3]
    adverse = [a for a in attributions if a["points_impact"] < 0][:3]

    return {
        "model_version": MODEL_VERSION,
        "scorecard_score": scorecard_score,
        "pd_scorecard": round(pd_scorecard, 4),
        "pd_challenger": round(pd_challenger, 4),
        "challenger_divergence": round(divergence, 4),
        "challenger_status": challenger_status,
        "risk_band": band,
        "base_rate_pct": base_rate,
        "risk_spread_bps": int(spread_bps),
        "interest_rate_pct": interest_rate_pct,
        "attributions": attributions,
        "top_favorable": favorable,
        "top_adverse": adverse,
    }
