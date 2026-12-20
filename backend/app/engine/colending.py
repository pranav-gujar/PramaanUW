"""Automated Co-Lending Dual-Policy Router (RBI Co-Lending Model — 80:20 Split).

Grounded in Hero Housing Finance's published Co-Lending Policy (herohousingfinance.com) and
RBI Co-Lending Guidelines (80% Partner Bank / 20% HHFL minimum skin-in-the-game).

Evaluates every loan simultaneously against:
1. HHFL Internal Credit Policy (already run in policy.py)
2. Configurable Partner Bank CLM Reference Templates (PSU Bank PSL-HL & Private Bank HL/LAP)
"""

from typing import Any, Dict, List

from app.engine.policy import compute_emi

PARTNER_TEMPLATES: List[Dict[str, Any]] = [
    {
        "id": "PSU_PSL_HL",
        "name": "PSU Bank Partner — PSL Home Loan (CLM 80:20)",
        "bank_share": 0.80,
        "hhfl_share": 0.20,
        "products": ["HL"],
        "max_loan": 3_500_000,         # Priority Sector Housing ceiling
        "max_ltv_hl": 0.80,
        "max_ltv_lap": 0.0,
        "max_foir": 0.55,
        "min_cibil": 700,
        "max_dpd": 0,
        "max_pd": 0.04,
        "allowed_titles": ["rera_flat", "freehold"],
        "residential_only": True,
        "partner_rate_hl": 8.65,
        "partner_rate_lap": 10.25,
    },
    {
        "id": "PVT_PRIME_MORTGAGE",
        "name": "Private Bank Partner — HL & Residential LAP (CLM 80:20)",
        "bank_share": 0.80,
        "hhfl_share": 0.20,
        "products": ["HL", "LAP"],
        "max_loan": 7_500_000,
        "max_ltv_hl": 0.80,
        "max_ltv_lap": 0.60,
        "max_foir": 0.55,
        "min_cibil": 710,
        "max_dpd": 0,
        "max_pd": 0.045,
        "allowed_titles": ["rera_flat", "freehold", "society_patta"],
        "residential_only": True,
        "partner_rate_hl": 8.95,
        "partner_rate_lap": 10.40,
    },
]


def evaluate_colending(
    product_type: str,
    property_use: str,
    loan_amount: float,
    tenure_months: int,
    effective_ltv: float,
    effective_foir: float,
    cibil_score: int | None,
    dpd_12m: int,
    pd_scorecard: float,
    collateral_type: str,
    cersai_clear: bool,
    tamper_detected: bool,
    hhfl_rate_pct: float,
    outcome: str,
) -> Dict[str, Any]:
    if outcome == "REJECT" or tamper_detected or not cersai_clear:
        return {
            "routing": "NOT_APPLICABLE",
            "eligible": False,
            "headline": "Not Eligible — Application Declined",
            "matched_partner": None,
            "bank_share_amount": 0.0,
            "hhfl_share_amount": 0.0,
            "hhfl_capital_freed": 0.0,
            "blended_rate_pct": hhfl_rate_pct,
            "hhfl_rate_pct": hhfl_rate_pct,
            "monthly_emi_saving": 0.0,
            "partners": [],
        }

    partner_results: List[Dict[str, Any]] = []
    matched: Dict[str, Any] | None = None

    for tpl in PARTNER_TEMPLATES:
        max_ltv = tpl["max_ltv_hl"] if product_type == "HL" else tpl["max_ltv_lap"]
        checks = [
            {
                "rule": "Eligible Product",
                "observed": product_type,
                "limit": ", ".join(tpl["products"]),
                "passed": product_type in tpl["products"],
            },
            {
                "rule": "Ticket Size Cap",
                "observed": f"INR {loan_amount:,.0f}",
                "limit": f"≤ INR {tpl['max_loan']:,.0f}",
                "passed": loan_amount <= tpl["max_loan"],
            },
            {
                "rule": "Partner Max LTV",
                "observed": f"{effective_ltv*100:.1f}%",
                "limit": f"≤ {max_ltv*100:.0f}%",
                "passed": max_ltv > 0 and effective_ltv <= max_ltv,
            },
            {
                "rule": "Partner Max FOIR",
                "observed": f"{effective_foir*100:.1f}%",
                "limit": f"≤ {tpl['max_foir']*100:.0f}%",
                "passed": effective_foir <= tpl["max_foir"],
            },
            {
                "rule": "Min Credit Bureau (CIBIL)",
                "observed": str(cibil_score) if cibil_score is not None else "TIMEOUT",
                "limit": f"≥ {tpl['min_cibil']}",
                "passed": cibil_score is not None and cibil_score >= tpl["min_cibil"],
            },
            {
                "rule": "12M Max DPD",
                "observed": f"{dpd_12m}d",
                "limit": f"≤ {tpl['max_dpd']}d",
                "passed": dpd_12m <= tpl["max_dpd"],
            },
            {
                "rule": "Collateral Title",
                "observed": collateral_type.replace("_", " ").title(),
                "limit": ", ".join(t.replace("_", " ").title() for t in tpl["allowed_titles"]),
                "passed": collateral_type in tpl["allowed_titles"] and (not tpl["residential_only"] or property_use == "residential"),
            },
            {
                "rule": "Credit Risk (PD)",
                "observed": f"{pd_scorecard*100:.2f}%",
                "limit": f"≤ {tpl['max_pd']*100:.1f}%",
                "passed": pd_scorecard <= tpl["max_pd"],
            },
        ]
        all_ok = all(c["passed"] for c in checks)
        p_rate = tpl["partner_rate_hl"] if product_type == "HL" else tpl["partner_rate_lap"]
        blended = round(tpl["bank_share"] * p_rate + tpl["hhfl_share"] * hhfl_rate_pct, 2)
        emi_hhfl = compute_emi(loan_amount, hhfl_rate_pct, tenure_months)
        emi_blend = compute_emi(loan_amount, blended, tenure_months)
        res = {
            "id": tpl["id"],
            "name": tpl["name"],
            "bank_share_pct": int(tpl["bank_share"] * 100),
            "hhfl_share_pct": int(tpl["hhfl_share"] * 100),
            "partner_rate_pct": p_rate,
            "blended_rate_pct": blended,
            "monthly_emi_saving": round(max(0.0, emi_hhfl - emi_blend), 2),
            "eligible": all_ok,
            "failed_rules": [c["rule"] for c in checks if not c["passed"]],
            "checks": checks,
        }
        partner_results.append(res)
        if all_ok and matched is None:
            matched = res

    if matched:
        bank_amt = round(loan_amount * (matched["bank_share_pct"] / 100.0), 0)
        hhfl_amt = round(loan_amount - bank_amt, 0)
        return {
            "routing": "CO_LENDING_80_20",
            "eligible": True,
            "headline": f"Eligible — {matched['name']}",
            "matched_partner": matched,
            "bank_share_amount": bank_amt,
            "hhfl_share_amount": hhfl_amt,
            "hhfl_capital_freed": bank_amt,
            "blended_rate_pct": matched["blended_rate_pct"],
            "hhfl_rate_pct": hhfl_rate_pct,
            "monthly_emi_saving": matched["monthly_emi_saving"],
            "partners": partner_results,
        }

    return {
        "routing": "HHFL_ON_BOOK_100",
        "eligible": False,
        "headline": "HHFL On-Book Only (100% Funded)",
        "matched_partner": None,
        "bank_share_amount": 0.0,
        "hhfl_share_amount": loan_amount,
        "hhfl_capital_freed": 0.0,
        "blended_rate_pct": hhfl_rate_pct,
        "hhfl_rate_pct": hhfl_rate_pct,
        "monthly_emi_saving": 0.0,
        "partners": partner_results,
    }
