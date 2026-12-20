"""Full Amortization Schedule & RBI Floating-Rate Repo-Hike Stress Test.

Grounded in RBI's 'Reset of Floating Interest Rate on EMI-based Personal Loans' circular (Aug 2023):
Shows borrowers & credit officers exact EMI, FOIR, extra interest, and policy-buffer impact
under +0, +100, +200, and +250 bps benchmark rate shifts.
"""

from typing import Any, Dict, List
from app.engine.policy import compute_emi


def build_full_amortization(loan_amount: float, annual_rate_pct: float, tenure_months: int) -> Dict[str, Any]:
    emi = compute_emi(loan_amount, annual_rate_pct, tenure_months)
    r_m = (annual_rate_pct / 100.0) / 12.0
    bal = float(loan_amount)
    monthly_rows: List[Dict[str, Any]] = []
    yearly_map: Dict[int, Dict[str, Any]] = {}

    for m in range(1, tenure_months + 1):
        interest_part = round(bal * r_m, 2)
        if m == tenure_months or bal + interest_part <= emi:
            principal_part = round(bal, 2)
            actual_emi = round(principal_part + interest_part, 2)
            bal = 0.0
        else:
            principal_part = round(emi - interest_part, 2)
            actual_emi = round(emi, 2)
            bal = round(max(0.0, bal - principal_part), 2)

        monthly_rows.append({
            "month": m,
            "emi": actual_emi,
            "principal": principal_part,
            "interest": interest_part,
            "closing_balance": bal,
        })

        yr = ((m - 1) // 12) + 1
        if yr not in yearly_map:
            yearly_map[yr] = {"year": f"Y{yr}", "principal": 0.0, "interest": 0.0, "closing_balance": bal}
        yearly_map[yr]["principal"] = round(yearly_map[yr]["principal"] + principal_part, 0)
        yearly_map[yr]["interest"] = round(yearly_map[yr]["interest"] + interest_part, 0)
        yearly_map[yr]["closing_balance"] = round(bal, 0)

    return {
        "monthly": monthly_rows,
        "yearly": list(yearly_map.values()),
    }


def build_repo_stress_test(
    loan_amount: float,
    base_rate_pct: float,
    tenure_months: int,
    effective_income: float,
    existing_monthly_emi: float,
    foir_cap: float,
) -> List[Dict[str, Any]]:
    base_emi = compute_emi(loan_amount, base_rate_pct, tenure_months)
    base_total_int = round(max(0.0, base_emi * tenure_months - loan_amount), 0)
    scenarios = [0, 100, 200, 250]  # basis points
    out: List[Dict[str, Any]] = []

    for bps in scenarios:
        rate = round(base_rate_pct + bps / 100.0, 2)
        emi = compute_emi(loan_amount, rate, tenure_months)
        total_int = round(max(0.0, emi * tenure_months - loan_amount), 0)
        foir = round((existing_monthly_emi + emi) / max(1.0, effective_income) * 100, 1)
        breaches = foir > (foir_cap * 100.0)
        out.append({
            "shock_label": "Current Rate" if bps == 0 else f"+{bps} bps (+{bps/100:.2f}%)",
            "bps": bps,
            "rate_pct": rate,
            "emi": emi,
            "emi_delta": round(emi - base_emi, 2),
            "foir_pct": foir,
            "foir_cap_pct": round(foir_cap * 100, 1),
            "extra_interest": round(total_int - base_total_int, 0),
            "status": "BREACH" if breaches else "SAFE",
        })
    return out
