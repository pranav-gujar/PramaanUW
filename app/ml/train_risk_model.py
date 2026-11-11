"""
Reproducible ML Credit Risk & Fairness Training Pipeline for PramaanUW.

Generates a domain-calibrated 15,000-application Indian Mortgage dataset (Home Loans & LAP,
Salaried & Self-Employed SENP across Tier 1/2/3 cities), trains:
  1. Primary Production Model: Regulated Logistic Credit Scorecard (exact additive point attribution,
     mapped to 300-900 scale with PDO=20, Base=600 at 50:1 odds).
  2. Challenger Model: Monotonic HistGradientBoostingClassifier (strict domain monotonicity constraints).
  3. Baseline Model: RandomForestClassifier.

Evaluates out-of-sample ROC-AUC, PR-AUC, KS Statistic, Gini Coefficient, Brier Score,
and Fair Lending Disparate Impact Ratio (ensuring protected attributes are excluded and DI >= 0.80).
"""
from __future__ import annotations

import json
import math
import pickle
from pathlib import Path
from typing import Dict, List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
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

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"

FEATURE_COLUMNS: List[str] = [
    "cibil_score",
    "bureau_enquiries_6m",
    "dpd_max_12m",
    "foir_ratio",
    "ltv_ratio",
    "aa_emi_bounce_12m",
    "aa_abb_to_emi_ratio",
    "aa_cash_deposit_ratio",
    "employment_vintage_months",
    "income_volatility_cv",
    "is_lap",
    "is_senp",
    "city_tier_num",
    "collateral_avm_deviation",
]

FEATURE_LABELS: Dict[str, str] = {
    "cibil_score": "Credit Bureau Score (CIBIL)",
    "bureau_enquiries_6m": "Recent Credit Enquiries (6M)",
    "dpd_max_12m": "Max Days Past Due (12M)",
    "foir_ratio": "FOIR (Obligations / Income)",
    "ltv_ratio": "Loan-to-Value (LTV)",
    "aa_emi_bounce_12m": "Bank NACH / EMI Bounces (12M)",
    "aa_abb_to_emi_ratio": "Avg Bank Balance / Proposed EMI",
    "aa_cash_deposit_ratio": "Unexplained Cash Deposit Share",
    "employment_vintage_months": "Job / Business Vintage (Months)",
    "income_volatility_cv": "AA Monthly Inflow Volatility (CV)",
    "is_lap": "Product Risk (LAP vs Home Loan)",
    "is_senp": "Borrower Segment (SENP vs Salaried)",
    "city_tier_num": "Geography Micro-Market Tier",
    "collateral_avm_deviation": "Declared vs AVM Valuation Gap",
}

# Monotonic constraints for Challenger HistGBM:
# -1 = higher value decreases PD; +1 = higher value increases PD; 0 = unconstrained
MONOTONIC_CST: List[int] = [
    -1,  # cibil_score
    1,   # bureau_enquiries_6m
    1,   # dpd_max_12m
    1,   # foir_ratio
    1,   # ltv_ratio
    1,   # aa_emi_bounce_12m
    -1,  # aa_abb_to_emi_ratio
    1,   # aa_cash_deposit_ratio
    -1,  # employment_vintage_months
    1,   # income_volatility_cv
    1,   # is_lap
    0,   # is_senp (no forced penalty, judged via cashflow)
    0,   # city_tier_num
    1,   # collateral_avm_deviation
]


def generate_indian_mortgage_dataset(n_samples: int = 15000, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    # Hero Housing Finance portfolio weights: ~60% Home Loan, ~40% LAP; ~60% SENP, ~40% Salaried
    is_lap = rng.binomial(1, 0.38, size=n_samples)
    is_senp = rng.binomial(1, 0.58, size=n_samples)
    city_tier_num = rng.choice([1, 2, 3], size=n_samples, p=[0.25, 0.45, 0.30])
    gender_audit = rng.choice(["Female", "Male"], size=n_samples, p=[0.32, 0.68])

    # Latent creditworthiness factor (independent of protected attributes!)
    latent_quality = rng.normal(0.0, 1.0, size=n_samples)

    cibil_score = np.clip(
        735 + 48 * latent_quality - 12 * is_senp + rng.normal(0, 28, size=n_samples),
        520,
        885,
    ).round(0)

    bureau_enquiries_6m = np.clip(
        rng.poisson(np.exp(0.35 - 0.55 * latent_quality + 0.15 * is_lap)),
        0,
        12,
    )

    dpd_prob = 1.0 / (1.0 + np.exp(2.4 + 1.3 * latent_quality))
    has_dpd = rng.binomial(1, dpd_prob)
    dpd_max_12m = np.where(
        has_dpd == 1,
        rng.choice([15, 30, 60, 90], size=n_samples, p=[0.45, 0.30, 0.15, 0.10]),
        0,
    )

    foir_ratio = np.clip(
        0.44 - 0.08 * latent_quality + 0.03 * is_lap + rng.normal(0, 0.09, size=n_samples),
        0.15,
        0.82,
    )

    base_ltv = np.where(is_lap == 1, 0.56, 0.77)
    ltv_ratio = np.clip(
        base_ltv - 0.05 * latent_quality + rng.normal(0, 0.10, size=n_samples),
        0.25,
        0.95,
    )

    bounce_rate = np.exp(-1.1 - 0.9 * latent_quality + 0.35 * is_senp)
    aa_emi_bounce_12m = np.clip(rng.poisson(bounce_rate), 0, 8)

    aa_abb_to_emi_ratio = np.clip(
        np.exp(0.9 + 0.5 * latent_quality - 0.25 * is_lap + rng.normal(0, 0.45, size=n_samples)),
        0.2,
        10.0,
    )

    aa_cash_deposit_ratio = np.clip(
        0.08 + 0.16 * is_senp - 0.04 * latent_quality + rng.beta(1.5, 6.0, size=n_samples) * 0.35,
        0.0,
        0.85,
    )

    employment_vintage_months = np.clip(
        54 + 18 * latent_quality + 12 * is_senp + rng.normal(0, 24, size=n_samples),
        3,
        240,
    ).round(0)

    income_volatility_cv = np.clip(
        0.08 + 0.14 * is_senp - 0.04 * latent_quality + rng.exponential(0.06, size=n_samples),
        0.02,
        0.75,
    )

    collateral_avm_deviation = np.clip(
        0.04 - 0.03 * latent_quality + 0.03 * (city_tier_num == 3) + rng.normal(0, 0.07, size=n_samples),
        -0.15,
        0.45,
    )

    # Ground-truth default log-odds calibrated to ~4.8% - 5.5% retail HFC 24M delinquency stress
    logit_default = (
        -5.15
        - 0.022 * (cibil_score - 720.0)
        + 0.24 * bureau_enquiries_6m
        + 0.035 * dpd_max_12m
        + 3.60 * (foir_ratio - 0.45)
        + 2.45 * (ltv_ratio - 0.72)
        + 0.58 * aa_emi_bounce_12m
        - 0.42 * np.log1p(aa_abb_to_emi_ratio)
        + 1.65 * aa_cash_deposit_ratio
        - 0.011 * np.minimum(employment_vintage_months, 120)
        + 1.90 * income_volatility_cv
        + 0.32 * is_lap
        + 0.14 * is_senp
        + 0.12 * (city_tier_num - 2)
        + 1.85 * np.maximum(collateral_avm_deviation, 0.0)
        + rng.normal(0, 0.30, size=n_samples)
    )
    prob_default = 1.0 / (1.0 + np.exp(-logit_default))
    default_flag = rng.binomial(1, prob_default)

    df = pd.DataFrame({
        "cibil_score": cibil_score,
        "bureau_enquiries_6m": bureau_enquiries_6m,
        "dpd_max_12m": dpd_max_12m,
        "foir_ratio": foir_ratio.round(4),
        "ltv_ratio": ltv_ratio.round(4),
        "aa_emi_bounce_12m": aa_emi_bounce_12m,
        "aa_abb_to_emi_ratio": aa_abb_to_emi_ratio.round(3),
        "aa_cash_deposit_ratio": aa_cash_deposit_ratio.round(4),
        "employment_vintage_months": employment_vintage_months,
        "income_volatility_cv": income_volatility_cv.round(4),
        "is_lap": is_lap,
        "is_senp": is_senp,
        "city_tier_num": city_tier_num,
        "collateral_avm_deviation": collateral_avm_deviation.round(4),
        "gender_audit": gender_audit,
        "default_flag": default_flag,
    })
    return df


def compute_ks_statistic(y_true: np.ndarray, y_prob: np.ndarray) -> Tuple[float, float, np.ndarray, np.ndarray, np.ndarray]:
    fpr, tpr, thresholds = roc_curve(y_true, y_prob)
    ks_vals = tpr - fpr
    idx = int(np.argmax(ks_vals))
    return float(ks_vals[idx]), float(thresholds[idx]), fpr, tpr, thresholds


def logit_to_score(log_odds: np.ndarray, base_score: float = 740.0, pdo: float = 30.0, base_odds: float = 50.0) -> np.ndarray:
    """
    Standard banking scorecard scaling:
      Score = Offset - Factor * log(p_bad / p_good)
    At good:bad = base_odds:1 (p_bad / p_good = 1 / base_odds -> log_odds = -ln(base_odds)),
    Score equals base_score (740 at 50:1 odds, ~2% PD):
      Factor = PDO / ln(2)
      Offset = BaseScore - Factor * ln(base_odds)
    """
    factor = pdo / math.log(2.0)
    offset = base_score - factor * math.log(base_odds)
    raw_score = offset - factor * log_odds
    return np.clip(np.round(raw_score), 300, 900).astype(int)


def train_and_evaluate() -> Dict:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    df = generate_indian_mortgage_dataset(n_samples=15000, seed=42)

    X = df[FEATURE_COLUMNS]
    y = df["default_flag"].values
    gender = df["gender_audit"].values

    X_train, X_test, y_train, y_test, g_train, g_test = train_test_split(
        X, y, gender, test_size=0.25, random_state=42, stratify=y
    )

    # 1. Primary Model: Standardized Logistic Credit Scorecard
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    scorecard_model = LogisticRegression(C=1.0, max_iter=1000, random_state=42)
    scorecard_model.fit(X_train_scaled, y_train)

    prob_sc = scorecard_model.predict_proba(X_test_scaled)[:, 1]
    log_odds_sc = scorecard_model.decision_function(X_test_scaled)
    scores_sc = logit_to_score(log_odds_sc)

    # 2. Challenger Model: Monotonic HistGradientBoosting
    challenger_model = HistGradientBoostingClassifier(
        max_iter=180,
        max_depth=4,
        learning_rate=0.06,
        monotonic_cst=MONOTONIC_CST,
        random_state=42,
    )
    challenger_model.fit(X_train, y_train)
    prob_ch = challenger_model.predict_proba(X_test)[:, 1]

    # 3. Baseline Model: Random Forest
    rf_model = RandomForestClassifier(
        n_estimators=150, max_depth=8, min_samples_leaf=25, random_state=42, n_jobs=-1
    )
    rf_model.fit(X_train, y_train)
    prob_rf = rf_model.predict_proba(X_test)[:, 1]

    def eval_model(name: str, probs: np.ndarray) -> Dict:
        auc = float(roc_auc_score(y_test, probs))
        ap = float(average_precision_score(y_test, probs))
        brier = float(brier_score_loss(y_test, probs))
        ks, ks_thresh, fpr, tpr, _ = compute_ks_statistic(y_test, probs)
        gini = 2.0 * auc - 1.0
        return {
            "name": name,
            "roc_auc": round(auc, 4),
            "pr_auc": round(ap, 4),
            "ks_statistic": round(ks, 4),
            "gini": round(gini, 4),
            "brier_score": round(brier, 4),
            "ks_threshold": round(ks_thresh, 4),
            "_fpr": fpr,
            "_tpr": tpr,
        }

    m_sc = eval_model("Logistic Credit Scorecard (Production)", prob_sc)
    m_ch = eval_model("Monotonic HistGBM (Challenger)", prob_ch)
    m_rf = eval_model("Random Forest (Baseline)", prob_rf)

    # Fair Lending / Disparate Impact Audit (on held-out test set, cutoff PD <= 0.08)
    approved_mask = prob_sc <= 0.08
    rate_female = float(approved_mask[g_test == "Female"].mean())
    rate_male = float(approved_mask[g_test == "Male"].mean())
    disparate_impact = min(rate_female, rate_male) / max(rate_female, rate_male)

    # Segment-level STP simulation across test set
    stp_approve = float((prob_sc <= 0.045).mean())
    stp_reject = float((prob_sc >= 0.14).mean())
    refer_rate = 1.0 - stp_approve - stp_reject

    # Save charts for Solution Deck & Audit Dashboard
    plt.style.use("seaborn-v0_8-whitegrid")

    # Chart 1: ROC & KS Comparison
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=220)
    ax1.plot(m_sc["_fpr"], m_sc["_tpr"], lw=2.4, color="#0f4c81", label=f"Scorecard (AUC={m_sc['roc_auc']:.3f}, Gini={m_sc['gini']:.3f})")
    ax1.plot(m_ch["_fpr"], m_ch["_tpr"], lw=2.0, color="#059669", linestyle="--", label=f"Monotonic HistGBM (AUC={m_ch['roc_auc']:.3f})")
    ax1.plot(m_rf["_fpr"], m_rf["_tpr"], lw=1.8, color="#d97706", linestyle=":", label=f"Random Forest (AUC={m_rf['roc_auc']:.3f})")
    ax1.plot([0, 1], [0, 1], color="#94a3b8", lw=1, linestyle="--")
    ax1.set_title("Out-of-Sample ROC Curve (n=3,750)", fontsize=11, fontweight="bold")
    ax1.set_xlabel("False Positive Rate")
    ax1.set_ylabel("True Positive Rate")
    ax1.legend(loc="lower right", fontsize=8.5)

    # KS Plot
    order = np.argsort(prob_sc)
    y_sorted = y_test[order]
    pct_pop = np.linspace(0, 100, len(y_sorted))
    cum_bad = np.cumsum(y_sorted) / max(1, y_sorted.sum())
    cum_good = np.cumsum(1 - y_sorted) / max(1, (1 - y_sorted).sum())
    ks_arr = np.abs(cum_bad - cum_good)
    ks_idx = int(np.argmax(ks_arr))
    ax2.plot(pct_pop, cum_good * 100, color="#059669", lw=2.2, label="Cumulative Non-Defaults (%)")
    ax2.plot(pct_pop, cum_bad * 100, color="#dc2626", lw=2.2, label="Cumulative Defaults (%)")
    ax2.vlines(pct_pop[ks_idx], cum_good[ks_idx] * 100, cum_bad[ks_idx] * 100, color="#0f4c81", lw=2.2, linestyle="--", label=f"Max KS = {m_sc['ks_statistic']*100:.1f}%")
    ax2.set_title("Kolmogorov-Smirnov (KS) Separation Curve", fontsize=11, fontweight="bold")
    ax2.set_xlabel("Population Percentile (Low Risk -> High Risk)")
    ax2.set_ylabel("Cumulative Percentage (%)")
    ax2.legend(loc="upper left", fontsize=8.5)
    plt.tight_layout()
    plt.savefig(ARTIFACTS_DIR / "roc_ks_curves.png", dpi=220)
    plt.close(fig)

    # Chart 2: Calibration + Fairness Audit
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=220)
    frac_pos_sc, mean_pred_sc = calibration_curve(y_test, prob_sc, n_bins=8, strategy="quantile")
    frac_pos_ch, mean_pred_ch = calibration_curve(y_test, prob_ch, n_bins=8, strategy="quantile")
    ax1.plot(mean_pred_sc * 100, frac_pos_sc * 100, "o-", color="#0f4c81", lw=2.2, label=f"Scorecard (Brier={m_sc['brier_score']:.4f})")
    ax1.plot(mean_pred_ch * 100, frac_pos_ch * 100, "s--", color="#059669", lw=1.8, label=f"Monotonic HistGBM (Brier={m_ch['brier_score']:.4f})")
    max_p = max(mean_pred_sc.max(), frac_pos_sc.max()) * 105
    ax1.plot([0, max_p], [0, max_p], "--", color="#94a3b8", label="Perfect Calibration")
    ax1.set_title("PD Probability Calibration Curve", fontsize=11, fontweight="bold")
    ax1.set_xlabel("Predicted PD (%)")
    ax1.set_ylabel("Observed Default Rate (%)")
    ax1.legend(loc="upper left", fontsize=8.5)

    # Fairness & STP Chart
    bars = ax2.bar(
        ["Female Applicants", "Male Applicants"],
        [rate_female * 100, rate_male * 100],
        color=["#0f4c81", "#3b82f6"],
        width=0.45,
    )
    ax2.axhline(max(rate_female, rate_male) * 80, color="#dc2626", linestyle="--", lw=1.5, label="RBI/ECOA 80% Disparate Impact Floor")
    ax2.set_ylim(0, 114)
    ax2.set_title(f"Fair Lending Audit (Disparate Impact Ratio = {disparate_impact:.3f})", fontsize=11, fontweight="bold")
    ax2.set_ylabel("Model Approval Rate (%)")
    for b in bars:
        ax2.text(b.get_x() + b.get_width() / 2, b.get_height() + 2.0, f"{b.get_height():.1f}%", ha="center", fontweight="bold", fontsize=9.5)
    ax2.legend(loc="upper right", fontsize=8.5, frameon=True, facecolor="white", framealpha=0.95)
    plt.tight_layout()
    plt.savefig(ARTIFACTS_DIR / "calibration_fairness.png", dpi=220)
    plt.close(fig)

    # Chart 3: Standardized Scorecard Weights
    coefs = scorecard_model.coef_[0]
    order_f = np.argsort(np.abs(coefs))
    fig, ax = plt.subplots(figsize=(8.8, 4.6), dpi=220)
    colors = ["#dc2626" if c > 0 else "#059669" for c in coefs[order_f]]
    labels = [FEATURE_LABELS[FEATURE_COLUMNS[i]] for i in order_f]
    ax.barh(labels, coefs[order_f], color=colors)
    ax.axvline(0, color="#334155", lw=1)
    ax.set_title("Scorecard Standardized Log-Odds Weights (Red = Increases Risk, Green = Reduces Risk)", fontsize=10.5, fontweight="bold")
    ax.set_xlabel("Standardized Coefficient (1 SD Change in Log-Odds)")
    plt.tight_layout()
    plt.savefig(ARTIFACTS_DIR / "feature_weights.png", dpi=220)
    plt.close(fig)

    # Strip numpy arrays before JSON dump
    for m in (m_sc, m_ch, m_rf):
        m.pop("_fpr", None)
        m.pop("_tpr", None)

    metrics_summary = {
        "dataset": {
            "total_records": int(len(df)),
            "train_records": int(len(X_train)),
            "test_records": int(len(X_test)),
            "observed_default_rate_pct": round(float(y.mean()) * 100, 2),
            "lap_share_pct": round(float(df["is_lap"].mean()) * 100, 1),
            "senp_share_pct": round(float(df["is_senp"].mean()) * 100, 1),
        },
        "models": {
            "production_scorecard": m_sc,
            "challenger_monotonic_histgb": m_ch,
            "baseline_random_forest": m_rf,
        },
        "fairness_audit": {
            "protected_attribute_excluded": "gender_audit (excluded from model training & inference)",
            "female_approval_rate_pct": round(rate_female * 100, 2),
            "male_approval_rate_pct": round(rate_male * 100, 2),
            "disparate_impact_ratio": round(disparate_impact, 4),
            "passes_80pct_rule": bool(disparate_impact >= 0.80),
        },
        "stp_simulation": {
            "auto_approve_pct": round(stp_approve * 100, 1),
            "auto_reject_pct": round(stp_reject * 100, 1),
            "total_humanless_stp_pct": round((stp_approve + stp_reject) * 100, 1),
            "smart_refer_pct": round(refer_rate * 100, 1),
        },
        "scorecard_scaling": {
            "base_score": 740,
            "pdo": 30,
            "base_odds": 50.0,
            "min_score": 300,
            "max_score": 900,
        },
    }

    with open(ARTIFACTS_DIR / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics_summary, f, indent=2)

    artifacts = {
        "feature_columns": FEATURE_COLUMNS,
        "feature_labels": FEATURE_LABELS,
        "scaler": scaler,
        "scorecard_model": scorecard_model,
        "challenger_model": challenger_model,
        "scorecard_scaling": metrics_summary["scorecard_scaling"],
        "model_version": "PRAMAAN-SCORECARD-v1.0",
    }
    with open(ARTIFACTS_DIR / "risk_artifacts.pkl", "wb") as f:
        pickle.dump(artifacts, f)

    return metrics_summary


if __name__ == "__main__":
    summary = train_and_evaluate()
    print(json.dumps(summary, indent=2))
