"""Counterfactual 'Path to Approval' Optimizer.

Instead of merely telling a borrower 'Declined / Under Review', calculates concrete, actionable
adjustments that flip the loan into policy compliance without compromising credit risk:
- Larger down payment (lower loan amount)
- Extending loan tenure (within age/product cap)
- Adding a co-applicant income
- Closing existing monthly EMI obligations
"""

import math
from typing import Any, Dict, List

from app.engine.policy import compute_emi, max_principal_from_emi
from app.schemas import ApplicationInput


def compute_paths_to_approval(
    inp: ApplicationInput,
    outcome: str,
    effective_income: float,
    effective_ltv: float,
    ltv_cap: float,
    effective_foir: float,
    foir_cap: float,
    assessed_value: float,
    annual_rate_pct: float,
    policy: Dict[str, Any],
    fraud_hard_reject: bool,
) -> List[Dict[str, Any]]:
    if outcome == "APPROVE":
        return []

    paths: List[Dict[str, Any]] = []

    if fraud_hard_reject:
        paths.append({
            "id": "resolve_fraud",
            "title": "Submit Original Verified Documents",
            "action_label": "Resolve integrity block before re-applying",
            "impact": "Automated fraud/lien/tamper blocks cannot be overridden by changing loan amount or tenure.",
            "feasible": False,
        })
        return paths

    proposed_emi = compute_emi(inp.loan_amount, annual_rate_pct, inp.tenure_months)

    # 1. Down Payment / Reduce Loan Amount (fixes LTV and/or FOIR)
    max_by_ltv = math.floor(assessed_value * ltv_cap / 1000.0) * 1000.0
    max_emi_allowed = max(0.0, effective_income * foir_cap - inp.existing_monthly_emi)
    max_by_foir = max_principal_from_emi(max_emi_allowed, annual_rate_pct, inp.tenure_months)
    safe_loan = max(0.0, min(max_by_ltv, max_by_foir))

    if 50_000 < safe_loan < inp.loan_amount:
        extra_dp = round(inp.loan_amount - safe_loan, -3)
        new_ltv = round(safe_loan / max(1.0, assessed_value) * 100, 1)
        new_emi = compute_emi(safe_loan, annual_rate_pct, inp.tenure_months)
        new_foir = round((inp.existing_monthly_emi + new_emi) / max(1.0, effective_income) * 100, 1)
        paths.append({
            "id": "down_payment",
            "title": f"Increase Down Payment by ₹{extra_dp:,.0f}",
            "action_label": f"Adjust loan to ₹{safe_loan:,.0f}",
            "impact": f"Brings LTV from {effective_ltv*100:.1f}% → {new_ltv:.1f}% (cap {ltv_cap*100:.0f}%) and FOIR to {new_foir:.1f}% (cap {foir_cap*100:.0f}%).",
            "feasible": True,
            "patch": {"loan_amount": safe_loan},
        })

    # 2. Extend Tenure (if FOIR is the bottleneck and age/product allows)
    max_tenure = (
        int(policy.get("max_tenure_lap_months", 180))
        if inp.product_type == "LAP"
        else int(policy.get("max_tenure_hl_salaried_months", 360) if inp.segment == "salaried" else policy.get("max_tenure_hl_senp_months", 300))
    )
    max_age = int(policy.get("max_age_maturity_salaried", 60) if inp.segment == "salaried" else policy.get("max_age_maturity_senp", 65))
    allowed_tenure_by_age = max(0, int((max_age - inp.age) * 12))
    target_cap_tenure = min(max_tenure, allowed_tenure_by_age)

    if effective_foir > foir_cap and target_cap_tenure > inp.tenure_months:
        for test_t in range(inp.tenure_months + 12, target_cap_tenure + 1, 12):
            test_emi = compute_emi(inp.loan_amount, annual_rate_pct, test_t)
            test_foir = (inp.existing_monthly_emi + test_emi) / max(1.0, effective_income)
            if test_foir <= foir_cap:
                paths.append({
                    "id": "extend_tenure",
                    "title": f"Extend Tenure to {test_t} Months ({test_t/12:.0f} yrs)",
                    "action_label": f"Lower EMI from ₹{proposed_emi:,.0f} → ₹{test_emi:,.0f}",
                    "impact": f"Reduces FOIR from {effective_foir*100:.1f}% → {test_foir*100:.1f}% (within {foir_cap*100:.0f}% limit).",
                    "feasible": True,
                    "patch": {"tenure_months": test_t},
                })
                break

    # 3. Add Co-Applicant Income (if FOIR exceeds cap)
    if effective_foir > foir_cap:
        req_income = math.ceil(((inp.existing_monthly_emi + proposed_emi) / max(0.05, foir_cap)) / 1000.0) * 1000.0
        extra_inc = max(1000.0, req_income - effective_income)
        paths.append({
            "id": "co_applicant",
            "title": f"Add Co-Applicant Earning ≥ ₹{extra_inc:,.0f}/mo",
            "action_label": f"Combined income becomes ₹{effective_income + extra_inc:,.0f}/mo",
            "impact": f"Brings FOIR safely down to ≤ {foir_cap*100:.0f}% while keeping your requested ₹{inp.loan_amount:,.0f} loan.",
            "feasible": True,
            "patch": {"declared_monthly_income": inp.declared_monthly_income + extra_inc},
        })

    # 4. Close Existing EMI (if existing EMI pushes FOIR over cap)
    if effective_foir > foir_cap and inp.existing_monthly_emi > 0:
        max_total_emi = effective_income * foir_cap
        emi_to_clear = math.ceil(max(0.0, (inp.existing_monthly_emi + proposed_emi) - max_total_emi) / 500.0) * 500.0
        if 0 < emi_to_clear <= inp.existing_monthly_emi:
            new_existing = max(0.0, inp.existing_monthly_emi - emi_to_clear)
            paths.append({
                "id": "close_emi",
                "title": f"Pre-Close ₹{emi_to_clear:,.0f}/mo of Existing EMIs",
                "action_label": f"Existing obligations drop to ₹{new_existing:,.0f}/mo",
                "impact": f"Frees monthly repayment headroom to meet the {foir_cap*100:.0f}% FOIR cap.",
                "feasible": True,
                "patch": {"existing_monthly_emi": new_existing},
            })

    # 5. Non-standard title / Video PD guidance
    if inp.collateral_type in ("lal_dora", "gram_panchayat"):
        paths.append({
            "id": "complete_video_pd",
            "title": "Complete Legal Title & Video PD Verification",
            "action_label": "Schedule Video Personal Discussion + site check",
            "impact": f"Non-standard property title ({inp.collateral_type.replace('_', ' ').title()}) requires manual legal clearance before final sanction.",
            "feasible": True,
        })

    return paths[:4]
