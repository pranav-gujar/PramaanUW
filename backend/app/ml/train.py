"""Reproducible ML Risk Scorecard & Monotonic Challenger Training Pipeline.

DATA TRANSPARENCY DISCLOSURE (Model Card):
- Because proprietary HHFL loan-level vintage default data is non-public, this pipeline generates
  16,000 reproducible synthetic Indian HFC applications calibrated to Hero Housing Finance's
  public FY26 disclosures (~61% SENP, ~34% LAP, ~INR 20.6L avg ticket, Tier-1/2/3 footprint,
  non-standard collateral classes, and realistic credit risk drivers).
- Protected attributes (gender, religion, caste) are STRICTLY EXCLUDED from training & inference.
  Gender is retained ONLY in a separate post-hoc audit array to compute the Disparate Impact Ratio.
"""

import json
import pickle
from pathlib import Path
from typing import Dict, List

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from app.config import ARTIFACTS_DIR

MODEL_VERSION = "pramaan-scorecard"

FEATURE_NAMES: List[str] = [
    "cibil_score",
    "enquiries_6m",
    "dpd_12m",
    "effective_foir",
    "effective_ltv",
    "aa_bounces_12m",
    "abb_emi_cover",
    "cash_deposit_pct",
    "vintage_months",
    "inflow_cv",
    "is_lap",
    "is_senp",
    "city_tier_num",
    "collateral_risk_num",
    "avm_gap_pct",
]

FEATURE_LABELS: Dict[str, str] = {
    "cibil_score": "Credit Bureau Score (CIBIL)",
    "enquiries_6m": "Recent Credit Enquiries (6M)",
    "dpd_12m": "Max Days Past Due (12M)",
    "effective_foir": "FOIR (Obligations / Income)",
    "effective_ltv": "Loan-to-Value (LTV)",
    "aa_bounces_12m": "Bank NACH / EMI Bounces (12M)",
    "abb_emi_cover": "Avg Bank Balance / Proposed EMI",
    "cash_deposit_pct": "Cash Deposit Share (%)",
    "vintage_months": "Employment / Business Vintage (M)",
    "inflow_cv": "AA Monthly Inflow Volatility (CV)",
    "is_lap": "Product Risk (LAP vs HL)",
    "is_senp": "Borrower Segment (SENP vs Salaried)",
    "city_tier_num": "Geography Micro-Market Tier",
    "collateral_risk_num": "Collateral Title Risk Tier",
    "avm_gap_pct": "Declared vs AVM Valuation Gap (%)",
}

# Monotonic constraints for HistGBM challenger (+1 = higher feature raises default risk, -1 = lowers)
MONOTONIC_CST = [
    -1,  # cibil_score
    1,   # enquiries_6m
    1,   # dpd_12m
    1,   # effective_foir
    1,   # effective_ltv
    1,   # aa_bounces_12m
    -1,  # abb_emi_cover
    1,   # cash_deposit_pct
    -1,  # vintage_months
    1,   # inflow_cv
    1,   # is_lap
    1,   # is_senp
    1,   # city_tier_num
    1,   # collateral_risk_num
    1,   # avm_gap_pct
]

PDO = 30.0
BASE_SCORE = 740.0
BASE_ODDS = 50.0  # 50:1 good:bad odds at score 740
FACTOR = PDO / np.log(2.0)
OFFSET = BASE_SCORE - FACTOR * np.log(BASE_ODDS)


def _ks_stat(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    fpr, tpr, _ = roc_curve(y_true, y_prob)
    return float(np.max(tpr - fpr))


def _generate_hhfl_calibrated_dataset(n: int = 16000, seed: int = 42):
    rng = np.random.default_rng(seed)

    # Portfolio mix calibrated to HHFL FY26 disclosures
    is_senp = (rng.random(n) < 0.61).astype(float)
    is_lap = (rng.random(n) < 0.34).astype(float)
    city_tier_num = rng.choice([0.0, 1.0, 2.0], size=n, p=[0.28, 0.44, 0.28])  # Tier-1/2/3
    collateral_risk_num = rng.choice([0.0, 1.0, 2.0, 3.0, 4.0], size=n, p=[0.30, 0.36, 0.16, 0.11, 0.07])

    cibil_score = np.clip(rng.normal(738 - 18 * is_senp, 58, size=n), 500, 880)
    enquiries_6m = np.clip(rng.poisson(1.8 + 0.8 * is_senp + 0.4 * is_lap, size=n), 0, 12)
    dpd_12m = rng.choice([0, 15, 30, 60, 90], size=n, p=[0.78, 0.09, 0.06, 0.04, 0.03])
    effective_foir = np.clip(rng.normal(0.44 + 0.04 * is_lap, 0.11, size=n), 0.15, 0.85)
    effective_ltv = np.where(
        is_lap > 0.5,
        np.clip(rng.normal(0.56, 0.10, size=n), 0.25, 0.82),
        np.clip(rng.normal(0.76, 0.11, size=n), 0.35, 0.98),
    )
    aa_bounces_12m = np.clip(rng.poisson(0.35 + 0.35 * (cibil_score < 680), size=n), 0, 6)
    abb_emi_cover = np.clip(rng.lognormal(0.85, 0.55, size=n), 0.2, 10.0)
    cash_deposit_pct = np.clip(rng.normal(12.0 + 18.0 * is_senp, 11.0, size=n), 0.0, 75.0)
    vintage_months = np.clip(rng.normal(64 + 14 * is_senp, 34, size=n), 4, 240)
    inflow_cv = np.clip(rng.normal(0.11 + 0.14 * is_senp, 0.08, size=n), 0.02, 0.70)
    avm_gap_pct = np.clip(rng.normal(2.5 + 1.8 * (collateral_risk_num >= 3), 8.0, size=n), -15.0, 35.0)

    # Gender stored ONLY for post-hoc Disparate Impact fairness audit (NOT in X!)
    gender = rng.choice(["Male", "Female"], size=n, p=[0.66, 0.34])

    # Calibrated log-odds default generating process (realistic ~6.5% 24M default incidence overall, ~2-3% on prime STP)
    logit = (
        -3.15
        - 0.024 * (cibil_score - 730)
        + 0.26 * enquiries_6m
        + 0.032 * dpd_12m
        + 4.10 * (effective_foir - 0.45)
        + 3.60 * (effective_ltv - 0.70)
        + 0.58 * aa_bounces_12m
        - 0.20 * np.minimum(abb_emi_cover, 5.0)
        + 0.016 * (cash_deposit_pct - 15.0)
        - 0.012 * (vintage_months - 48.0)
        + 1.80 * (inflow_cv - 0.15)
        + 0.42 * is_lap
        + 0.24 * is_senp
        + 0.16 * city_tier_num
        + 0.22 * collateral_risk_num
        + 0.028 * np.maximum(0.0, avm_gap_pct)
    )
    prob = 1.0 / (1.0 + np.exp(-logit))
    y = (rng.random(n) < prob).astype(int)

    X = np.column_stack([
        cibil_score,
        enquiries_6m,
        dpd_12m,
        effective_foir,
        effective_ltv,
        aa_bounces_12m,
        abb_emi_cover,
        cash_deposit_pct,
        vintage_months,
        inflow_cv,
        is_lap,
        is_senp,
        city_tier_num,
        collateral_risk_num,
        avm_gap_pct,
    ])
    return X, y, gender


def train_and_save(out_dir: Path = ARTIFACTS_DIR) -> Dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    X, y, gender = _generate_hhfl_calibrated_dataset()

    X_train, X_test, y_train, y_test, g_train, g_test = train_test_split(
        X, y, gender, test_size=0.25, stratify=y, random_state=42
    )

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)

    # 1. Production Model: Standardized Logistic Credit Scorecard
    lr = LogisticRegression(C=0.8, max_iter=1000, random_state=42)
    lr.fit(X_train_s, y_train)
    lr_probs = lr.predict_proba(X_test_s)[:, 1]

    # 2. Challenger Model: Monotonic HistGradientBoostingClassifier
    hgb = HistGradientBoostingClassifier(
        max_iter=180,
        max_depth=4,
        learning_rate=0.06,
        monotonic_cst=MONOTONIC_CST,
        random_state=42,
    )
    hgb.fit(X_train, y_train)
    hgb_probs = hgb.predict_proba(X_test)[:, 1]

    # 3. Baseline Benchmark: Random Forest
    rf = RandomForestClassifier(n_estimators=120, max_depth=8, random_state=42, n_jobs=-1)
    rf.fit(X_train, y_train)
    rf_probs = rf.predict_proba(X_test)[:, 1]

    def _eval(name: str, probs: np.ndarray) -> Dict:
        auc = roc_auc_score(y_test, probs)
        return {
            "name": name,
            "roc_auc": round(float(auc), 4),
            "pr_auc": round(float(average_precision_score(y_test, probs)), 4),
            "ks_pct": round(_ks_stat(y_test, probs) * 100.0, 2),
            "gini": round(float(2 * auc - 1), 4),
            "brier": round(float(brier_score_loss(y_test, probs)), 4),
        }

    # Build compact ROC curve points for frontend Recharts visualization
    fpr_lr, tpr_lr, _ = roc_curve(y_test, lr_probs)
    fpr_hgb, tpr_hgb, _ = roc_curve(y_test, hgb_probs)
    idx_grid = np.linspace(0, len(fpr_lr) - 1, 30).astype(int)
    idx_hgb = np.linspace(0, len(fpr_hgb) - 1, 30).astype(int)
    roc_points = [
        {
            "fpr": round(float(fpr_lr[i]), 3),
            "scorecard_tpr": round(float(tpr_lr[i]), 3),
            "challenger_tpr": round(float(tpr_hgb[j]), 3),
            "random": round(float(fpr_lr[i]), 3),
        }
        for i, j in zip(idx_grid, idx_hgb)
    ]

    # Calibration curve (8 quantile bins)
    bins = np.quantile(lr_probs, np.linspace(0, 1, 9))
    bins[0] = 0.0
    bins[-1] = 1.0
    calibration_points = []
    for b_lo, b_hi in zip(bins[:-1], bins[1:]):
        mask = (lr_probs >= b_lo) & (lr_probs <= b_hi)
        if mask.sum() > 0:
            calibration_points.append({
                "predicted_pd_pct": round(float(lr_probs[mask].mean() * 100), 2),
                "observed_default_pct": round(float(y_test[mask].mean() * 100), 2),
                "count": int(mask.sum()),
            })

    # Post-hoc Fair Lending Audit (Approval threshold PD <= 0.16)
    approved = (lr_probs <= 0.16).astype(int)
    female_rate = float(approved[g_test == "Female"].mean())
    male_rate = float(approved[g_test == "Male"].mean())
    di_ratio = round(min(female_rate, male_rate) / max(1e-6, max(female_rate, male_rate)), 4)

    # Feature standardized coefficients (positive = increases default risk)
    coef_list = sorted(
        [
            {
                "feature": fname,
                "label": FEATURE_LABELS[fname],
                "std_coef": round(float(c), 4),
            }
            for fname, c in zip(FEATURE_NAMES, lr.coef_[0])
        ],
        key=lambda x: abs(x["std_coef"]),
        reverse=True,
    )

    metrics = {
        "model_version": MODEL_VERSION,
        "dataset_summary": {
            "total_samples": int(len(y)),
            "train_samples": int(len(y_train)),
            "test_samples": int(len(y_test)),
            "base_default_rate_pct": round(float(y.mean() * 100), 2),
            "senp_share_pct": 61.0,
            "lap_share_pct": 34.0,
            "data_source_disclosure": (
                "Transparently calibrated synthetic Indian HFC dataset (16,000 profiles) reflecting HHFL FY26 public "
                "disclosures (61% SENP, 34% LAP, ~INR 20.6L ticket, non-standard collateral). "
                "No proprietary lender data or live PII used."
            ),
        },
        "models": [
            _eval("Standardized Logistic Scorecard (Production)", lr_probs),
            _eval("Monotonic HistGBM (Challenger)", hgb_probs),
            _eval("Random Forest (Baseline)", rf_probs),
        ],
        "fairness_audit": {
            "protected_attributes_excluded": ["gender", "religion", "caste"],
            "female_approval_rate_pct": round(female_rate * 100, 2),
            "male_approval_rate_pct": round(male_rate * 100, 2),
            "disparate_impact_ratio": di_ratio,
            "passes_80pct_rule": di_ratio >= 0.80,
        },
        "scorecard_params": {
            "base_score": BASE_SCORE,
            "base_odds": BASE_ODDS,
            "pdo": PDO,
            "offset": round(float(OFFSET), 4),
            "factor": round(float(FACTOR), 4),
        },
        "feature_weights": coef_list,
        "roc_curve": roc_points,
        "calibration_curve": calibration_points,
    }

    with open(out_dir / "scorecard_artifacts.pkl", "wb") as f:
        pickle.dump(
            {
                "scaler": scaler,
                "scorecard": lr,
                "challenger": hgb,
                "feature_names": FEATURE_NAMES,
                "model_version": MODEL_VERSION,
            },
            f,
        )
    with open(out_dir / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    return metrics


if __name__ == "__main__":
    m = train_and_save()
    print("Trained:", m["model_version"])
    for mod in m["models"]:
        print(f"  - {mod['name']}: AUC={mod['roc_auc']} KS={mod['ks_pct']}% Gini={mod['gini']} Brier={mod['brier']}")
    print("  - Fairness DI:", m["fairness_audit"]["disparate_impact_ratio"])
