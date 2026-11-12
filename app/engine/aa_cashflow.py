"""
Account Aggregator (AA) Cash-Flow Analytics Engine.
Derives surplus, volatility, EMI bounce count, and cash vs digital inflow mix
for both Salaried and Self-Employed (SENP) borrowers.
"""
from __future__ import annotations

import statistics
from typing import Any, Dict

from app.schemas.underwriting import AACashflowMetrics, LoanApplicationRequest


def analyze_aa_cashflow(req: LoanApplicationRequest, aa_payload: Dict[str, Any]) -> AACashflowMetrics:
    inflows = aa_payload["monthly_inflows_6m"]
    outflows = aa_payload["monthly_outflows_6m"]

    avg_inflow = sum(inflows) / len(inflows)
    avg_outflow = sum(outflows) / len(outflows)
    avg_surplus = max(0.0, avg_inflow - avg_outflow)
    abb = float(aa_payload["average_bank_balance"])
    digital_share = float(aa_payload["upi_gst_digital_share"])
    cash_ratio = float(aa_payload["cash_deposit_ratio"])
    bounces = int(aa_payload["emi_bounce_count_12m"])

    mean_in = max(1.0, statistics.mean(inflows))
    stdev_in = statistics.pstdev(inflows) if len(inflows) > 1 else 0.0
    cv = round(stdev_in / mean_in, 4)

    # Reconciled monthly income: for SENP, credit net effective bank surplus/margin; for Salaried, verified net credits
    if req.employment_type == "SALARIED":
        reconciled_income = min(req.declared_monthly_income, avg_inflow)
    else:
        # For SENP, bank inflows reflect turnover/receipts; apply conservative verified margin cap
        reconciled_income = min(req.declared_monthly_income, avg_inflow * 0.90)

    gap_pct = (
        (req.declared_monthly_income - avg_inflow) / max(1.0, req.declared_monthly_income)
    ) * 100.0

    return AACashflowMetrics(
        avg_monthly_inflow=round(avg_inflow, 2),
        avg_monthly_outflow=round(avg_outflow, 2),
        avg_monthly_surplus=round(avg_surplus, 2),
        average_bank_balance=round(abb, 2),
        upi_gst_digital_share=round(digital_share, 4),
        cash_deposit_ratio=round(cash_ratio, 4),
        emi_bounce_count_12m=bounces,
        income_volatility_cv=cv,
        reconciled_monthly_income=round(reconciled_income, 2),
        income_gap_pct=round(gap_pct, 2),
    )

