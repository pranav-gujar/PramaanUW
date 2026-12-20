"""Loan Purpose Intelligence matching Hero Housing Finance's real website products:

1. PMAY-U 2.0 Interest Subsidy Scheme (ISS) Indicative Estimator (EWS / LIG / MIG)
2. Home Loan Balance Transfer Savings & Break-Even Calculator
3. Self-Construction Milestone Tranche Disbursal Plan (geo-tagged inspection gates)
"""

from typing import Any, Dict, List, Optional
from app.engine.policy import compute_emi


def evaluate_pmay_eligibility(
    product_type: str,
    loan_purpose: str,
    annual_income: float,
    loan_amount: float,
    tenure_months: int,
    interest_rate_pct: float,
    first_home_flag: bool,
) -> Dict[str, Any]:
    if product_type != "HL" or loan_purpose not in ("home_purchase", "self_construction", "home_extension"):
        return {"eligible": False, "category": "N/A", "note": "PMAY subsidy applies only to residential Home Loans."}
    if not first_home_flag:
        return {"eligible": False, "category": "N/A", "note": "Applicant indicated this is not a first pucca house purchase."}

    if annual_income <= 300_000:
        cat = "EWS"
    elif annual_income <= 600_000:
        cat = "LIG"
    elif annual_income <= 900_000:
        cat = "MIG"
    else:
        return {
            "eligible": False,
            "category": "Above Cap",
            "annual_income": annual_income,
            "note": f"Annual household income (INR {annual_income:,.0f}) exceeds PMAY-U 2.0 ISS ceiling of INR 9,00,000.",
        }

    # Indicative PMAY-U 2.0 ISS template (4% subsidy on first ₹8L, capped at ₹1.80L total)
    eligible_principal = min(loan_amount, 800_000.0)
    indicative_subsidy = round(min(180_000.0, eligible_principal * 0.225), 0)
    net_principal = max(0.0, loan_amount - indicative_subsidy)
    emi_std = compute_emi(loan_amount, interest_rate_pct, tenure_months)
    emi_sub = compute_emi(net_principal, interest_rate_pct, tenure_months)
    return {
        "eligible": True,
        "category": cat,
        "annual_income": annual_income,
        "indicative_subsidy": indicative_subsidy,
        "net_effective_loan": net_principal,
        "standard_emi": emi_std,
        "subsidized_emi": emi_sub,
        "monthly_emi_saving": round(max(0.0, emi_std - emi_sub), 2),
        "note": f"Indicative {cat} eligibility under PMAY-U 2.0 ISS template (subject to Govt. portal approval & carpet-area norms).",
    }


def evaluate_balance_transfer(
    loan_amount: float,
    tenure_months: int,
    hhfl_rate_pct: float,
    existing_lender_rate_pct: Optional[float],
    upfront_fees: float,
) -> Optional[Dict[str, Any]]:
    if not existing_lender_rate_pct or existing_lender_rate_pct <= 0:
        return None
    old_emi = compute_emi(loan_amount, existing_lender_rate_pct, tenure_months)
    new_emi = compute_emi(loan_amount, hhfl_rate_pct, tenure_months)
    monthly_saving = round(old_emi - new_emi, 2)
    lifetime_saving = round(monthly_saving * tenure_months - upfront_fees, 0)
    breakeven = round(upfront_fees / monthly_saving, 1) if monthly_saving > 0 else None
    return {
        "old_rate_pct": existing_lender_rate_pct,
        "new_rate_pct": hhfl_rate_pct,
        "old_emi": old_emi,
        "new_emi": new_emi,
        "monthly_saving": monthly_saving,
        "switching_fees": round(upfront_fees, 0),
        "net_lifetime_saving": lifetime_saving,
        "breakeven_months": breakeven,
        "worth_switching": lifetime_saving > 0 and monthly_saving > 0,
    }


def build_construction_tranches(loan_amount: float) -> List[Dict[str, Any]]:
    stages = [
        ("Stage 1 — Plinth & Foundation", 0.25, "Geo-tagged site photo + architect foundation certificate"),
        ("Stage 2 — Walls & Lintel Level", 0.25, "Remote Video inspection + structural progress report"),
        ("Stage 3 — Roof Slab Casting", 0.30, "Technical valuer slab check + material bill verification"),
        ("Stage 4 — Finishing & Completion", 0.20, "Completion / Occupancy Certificate + final insurance"),
    ]
    return [
        {
            "stage": name,
            "share_pct": int(pct * 100),
            "amount": round(loan_amount * pct, 0),
            "verification_gate": gate,
        }
        for name, pct, gate in stages
    ]


def evaluate_loan_purpose_intelligence(
    product_type: str,
    loan_purpose: str,
    declared_monthly_income: float,
    loan_amount: float,
    tenure_months: int,
    hhfl_rate_pct: float,
    upfront_fees: float,
    first_home_pmay_flag: bool,
    existing_lender_rate_pct: Optional[float] = None,
) -> Dict[str, Any]:
    pmay = evaluate_pmay_eligibility(
        product_type=product_type,
        loan_purpose=loan_purpose,
        annual_income=declared_monthly_income * 12.0,
        loan_amount=loan_amount,
        tenure_months=tenure_months,
        interest_rate_pct=hhfl_rate_pct,
        first_home_flag=first_home_pmay_flag,
    )
    bt = (
        evaluate_balance_transfer(loan_amount, tenure_months, hhfl_rate_pct, existing_lender_rate_pct or 11.25, upfront_fees)
        if loan_purpose == "balance_transfer"
        else None
    )
    tranches = (
        build_construction_tranches(loan_amount)
        if loan_purpose in ("self_construction", "home_extension")
        else []
    )
    return {
        "loan_purpose": loan_purpose,
        "pmay": pmay,
        "balance_transfer": bt,
        "construction_tranches": tranches,
    }
