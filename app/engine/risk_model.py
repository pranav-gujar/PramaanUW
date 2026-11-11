"""
Stage 4: Explainable Credit Risk Scoring Engine.

Uses the trained Regulated Logistic Credit Scorecard (300-900 scale) alongside the
Monotonic HistGBM Challenger model. Computes exact additive log-odds and point
contributions per feature (no black-box approximation error) and maps Risk Bands
to Risk-Based Interest Rates.
"""
from __future__ import annotations

import math
import pickle
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from app.ml.train_risk_model import FEATURE_COLUMNS, FEATURE_LABELS, logit_to_score
from app.schemas.underwriting import (
    AACashflowMetrics,
    FeatureContribution,
    LoanApplicationRequest,
    PolicyEvaluation,
    PropertyAssessment,
    RiskScoreResult,
)

ARTIFACTS_PATH = Path(__file__).resolve().parents[1] / "ml" / "artifacts" / "risk_artifacts.pkl"
_CACHED_ARTIFACTS: Dict[str, Any] | None = None


def _load_artifacts() -> Dict[str, Any]:
    global _CACHED_ARTIFACTS
    if _CACHED_ARTIFACTS is None:
        with open(ARTIFACTS_PATH, "rb") as f:
            _CACHED_ARTIFACTS = pickle.load(f)
    return _CACHED_ARTIFACTS


def preload_risk_artifacts() -> None:
    """Preload and warm up scorecard & challenger models at server startup."""
    art = _load_artifacts()
    dummy = pd.DataFrame([[0.0] * len(FEATURE_COLUMNS)], columns=FEATURE_COLUMNS)
    X_s = art["scaler"].transform(dummy)
    art["scorecard_model"].predict_proba(X_s)
    art["challenger_model"].predict_proba(dummy)


def _city_tier_num(tier: str) -> int:
    return {"TIER_1": 1, "TIER_2": 2, "TIER_3": 3}.get(tier, 2)


def _format_raw_value(col: str, val: float) -> str:
    if col in ("foir_ratio", "ltv_ratio", "aa_cash_deposit_ratio", "income_volatility_cv", "collateral_avm_deviation"):
        return f"{val*100:.1f}%"
    if col == "aa_abb_to_emi_ratio":
        return f"{val:.2f}x EMI"
    if col == "is_lap":
        return "LAP" if val >= 0.5 else "Home Loan"
    if col == "is_senp":
        return "Self-Employed (SENP)" if val >= 0.5 else "Salaried"
    if col == "city_tier_num":
        return f"Tier-{int(val)}"
    return f"{int(round(val))}"


def score_application(
    req: LoanApplicationRequest,
    aa_metrics: AACashflowMetrics,
    policy: PolicyEvaluation,
    prop: PropertyAssessment,
    bureau_payload: Dict[str, Any],
) -> RiskScoreResult:
    art = _load_artifacts()
    scaler = art["scaler"]
    sc_model = art["scorecard_model"]
    ch_model = art["challenger_model"]
    scaling = art["scorecard_scaling"]

    emi_est = max(1.0, policy.estimated_emi_at_base_rate)
    abb_to_emi = min(10.0, aa_metrics.average_bank_balance / emi_est)

    feature_dict = {
        "cibil_score": float(bureau_payload["cibil_score"]),
        "bureau_enquiries_6m": float(bureau_payload["enquiries_6m"]),
        "dpd_max_12m": float(bureau_payload["dpd_max_12m"]),
        "foir_ratio": float(policy.computed_foir),
        "ltv_ratio": float(policy.computed_ltv),
        "aa_emi_bounce_12m": float(aa_metrics.emi_bounce_count_12m),
        "aa_abb_to_emi_ratio": float(abb_to_emi),
        "aa_cash_deposit_ratio": float(aa_metrics.cash_deposit_ratio),
        "employment_vintage_months": float(req.employment_vintage_months),
        "income_volatility_cv": float(aa_metrics.income_volatility_cv),
        "is_lap": 1.0 if req.loan_product == "LAP" else 0.0,
        "is_senp": 1.0 if req.employment_type == "SELF_EMPLOYED_SENP" else 0.0,
        "city_tier_num": float(_city_tier_num(req.city_tier)),
        "collateral_avm_deviation": float(prop.avm_deviation_pct / 100.0),
    }

    X_row = pd.DataFrame([[feature_dict[c] for c in FEATURE_COLUMNS]], columns=FEATURE_COLUMNS)
    X_scaled = scaler.transform(X_row)

    pd_prob = float(sc_model.predict_proba(X_scaled)[0, 1])
    log_odds = float(sc_model.decision_function(X_scaled)[0])
    score = int(
        logit_to_score(
            np.array([log_odds]),
            base_score=scaling["base_score"],
            pdo=scaling["pdo"],
            base_odds=scaling["base_odds"],
        )[0]
    )

    challenger_pd = float(ch_model.predict_proba(X_row)[0, 1])
    challenger_agree = abs(pd_prob - challenger_pd) <= 0.08 or (
        (pd_prob <= 0.08 and challenger_pd <= 0.08) or (pd_prob >= 0.12 and challenger_pd >= 0.12)
    )

    # Exact additive log-odds & scorecard point attribution per feature
    factor = scaling["pdo"] / math.log(2.0)
    coefs = sc_model.coef_[0]
    z_vec = X_scaled[0]

    contributions: List[FeatureContribution] = []
    for idx, col in enumerate(FEATURE_COLUMNS):
        lo_impact = float(coefs[idx] * z_vec[idx])
        pts_impact = float(-factor * lo_impact)
        direction = "NEUTRAL"
        if pts_impact >= 1.5:
            direction = "FAVORABLE"
        elif pts_impact <= -1.5:
            direction = "ADVERSE"

        contributions.append(
            FeatureContribution(
                feature=col,
                label=FEATURE_LABELS[col],
                raw_value=_format_raw_value(col, feature_dict[col]),
                points_impact=round(pts_impact, 2),
                log_odds_impact=round(lo_impact, 4),
                direction=direction,
            )
        )

    contributions.sort(key=lambda c: abs(c.points_impact), reverse=True)
    pos_drivers = [f"{c.label} ({c.raw_value}): +{c.points_impact:.1f} pts" for c in contributions if c.points_impact > 1.0][:3]
    adv_drivers = [f"{c.label} ({c.raw_value}): {c.points_impact:.1f} pts" for c in contributions if c.points_impact < -1.0][:3]

    # Risk Band & Risk-Based Pricing (strictly monotonic with calibrated PD & Score)
    base_roi = 8.95 if req.loan_product == "HOME_LOAN" else 10.35
    if pd_prob <= 0.025:
        band, spread = "A", 0.00
    elif pd_prob <= 0.055:
        band, spread = "B", 0.45
    elif pd_prob <= 0.110:
        band, spread = "C", 1.10
    elif pd_prob <= 0.180:
        band, spread = "D", 1.85
    else:
        band, spread = "E", 2.75

    return RiskScoreResult(
        model_version=str(art["model_version"]),
        score=score,
        probability_of_default=round(pd_prob, 5),
        risk_band=band,
        recommended_interest_rate_pct=round(base_roi + spread, 2),
        feature_contributions=contributions,
        top_positive_drivers=pos_drivers,
        top_adverse_drivers=adv_drivers,
        challenger_pd=round(challenger_pd, 5),
        challenger_agreement=challenger_agree,
    )
