"""
Stage 2: Deterministic NHB / RBI HFC Eligibility & Internal Credit Policy Engine.

Implements actual RBI Master Direction (HFC) 2021 LTV slabs, Product Differentiation
(Home Loan vs LAP), Segment Differentiation (Salaried vs Self-Employed SENP),
FOIR / DSCR capacity math, and Age-at-Maturity constraints.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from app.schemas.underwriting import (
    AACashflowMetrics,
    LoanApplicationRequest,
    PolicyEvaluation,
    PolicyRuleResult,
    PropertyAssessment,
)


def compute_emi(principal: float, annual_rate_pct: float, tenure_months: int) -> float:
    if principal <= 0 or tenure_months <= 0:
        return 0.0
    r = (annual_rate_pct / 100.0) / 12.0
    if r == 0:
        return principal / tenure_months
    factor = (1.0 + r) ** tenure_months
    return principal * r * factor / (factor - 1.0)


def max_principal_from_emi(max_emi: float, annual_rate_pct: float, tenure_months: int) -> float:
    if max_emi <= 0 or tenure_months <= 0:
        return 0.0
    r = (annual_rate_pct / 100.0) / 12.0
    if r == 0:
        return max_emi * tenure_months
    factor = (1.0 + r) ** tenure_months
    return max_emi * (factor - 1.0) / (r * factor)


def get_rbi_ltv_cap(req: LoanApplicationRequest) -> float:
    """
    RBI Master Direction - NBFC-Housing Finance Company (2021):
      Home Loans:
        <= INR 30L -> 90%
        > 30L and <= 75L -> 80%
        > 75L -> 75%
      Loan Against Property (LAP - Non-Housing):
        Residential collateral -> 65%
        Commercial / Mixed-Use collateral -> 55%
    """
    if req.loan_product == "HOME_LOAN":
        if req.requested_loan_amount <= 3_000_000:
            return 0.90
        if req.requested_loan_amount <= 7_500_000:
            return 0.80
        return 0.75

    # LAP
    if req.property_type in ("COMMERCIAL_SHOP", "MIXED_USE"):
        return 0.55
    return 0.65


def get_foir_cap(req: LoanApplicationRequest, effective_income: float) -> float:
    if req.loan_product == "HOME_LOAN":
        if effective_income <= 50_000:
            return 0.50
        if effective_income <= 100_000:
            return 0.55
        return 0.60
    # Stricter FOIR for LAP
    return 0.50 if effective_income <= 75_000 else 0.55


def evaluate_policy(
    req: LoanApplicationRequest,
    aa_metrics: AACashflowMetrics,
    prop: PropertyAssessment,
    bureau_payload: Dict[str, Any],
) -> PolicyEvaluation:
    rules: List[PolicyRuleResult] = []
    hard_fails: List[str] = []
    refer_triggers: List[str] = []

    base_rate = 9.15 if req.loan_product == "HOME_LOAN" else 10.65

    # 1. LTV Cap Check (against Conservative Assessed Property Value, excluding stamp duty)
    ltv_cap = get_rbi_ltv_cap(req)
    assessed_val = prop.conservative_assessed_value
    computed_ltv = req.requested_loan_amount / max(1.0, assessed_val)
    max_loan_by_ltv = round(assessed_val * ltv_cap, 2)

    if computed_ltv <= ltv_cap:
        ltv_status = "PASS"
    elif computed_ltv <= ltv_cap + 0.05:
        ltv_status = "WARN"
        refer_triggers.append(
            f"Requested LTV ({computed_ltv*100:.1f}%) slightly exceeds RBI/Policy cap ({ltv_cap*100:.0f}%): eligible at reduced amount INR {max_loan_by_ltv:,.0f}"
        )
    else:
        ltv_status = "FAIL"
        hard_fails.append(
            f"LTV breach: {computed_ltv*100:.1f}% exceeds mandatory cap of {ltv_cap*100:.0f}% on assessed collateral INR {assessed_val:,.0f}"
        )

    rules.append(
        PolicyRuleResult(
            rule_id="NHB-LTV-01",
            category="NHB_RBI_REGULATORY",
            description=f"RBI/NHB Max LTV Cap ({req.loan_product} / {req.property_type}, excl. stamp duty)",
            measured_value=f"{computed_ltv*100:.1f}%",
            threshold=f"<= {ltv_cap*100:.0f}%",
            status=ltv_status,
        )
    )

    # 2. FOIR & Cash-Flow DSCR Check
    effective_income = aa_metrics.reconciled_monthly_income
    foir_cap = get_foir_cap(req, effective_income)
    est_emi = compute_emi(req.requested_loan_amount, base_rate, req.requested_tenure_months)
    total_obligations = req.existing_monthly_emis + est_emi
    computed_foir = total_obligations / max(1.0, effective_income)

    available_emi = max(0.0, effective_income * foir_cap - req.existing_monthly_emis)
    max_loan_by_income = round(max_principal_from_emi(available_emi, base_rate, req.requested_tenure_months), 2)

    if computed_foir <= foir_cap:
        foir_status = "PASS"
    elif computed_foir <= foir_cap + 0.07:
        foir_status = "WARN"
        refer_triggers.append(
            f"Borderline FOIR ({computed_foir*100:.1f}% vs {foir_cap*100:.0f}% cap); co-applicant or loan reduction to INR {max_loan_by_income:,.0f} advised"
        )
    else:
        foir_status = "FAIL"
        hard_fails.append(
            f"Repayment capacity breach: FOIR {computed_foir*100:.1f}% exceeds maximum {foir_cap*100:.0f}%"
        )

    rules.append(
        PolicyRuleResult(
            rule_id="POL-FOIR-02",
            category="INTERNAL_CREDIT_POLICY",
            description="FOIR against AA-Reconciled Monthly Income",
            measured_value=f"{computed_foir*100:.1f}%",
            threshold=f"<= {foir_cap*100:.0f}%",
            status=foir_status,
        )
    )

    # DSCR for Self-Employed (SENP)
    dscr: Optional[float] = None
    if req.employment_type == "SELF_EMPLOYED_SENP":
        dscr = round(aa_metrics.avg_monthly_surplus / max(1.0, est_emi), 2)
        dscr_status = "PASS" if dscr >= 1.25 else ("WARN" if dscr >= 1.05 else "FAIL")
        if dscr_status == "WARN":
            refer_triggers.append(f"SENP Cash-Flow DSCR ({dscr:.2f}x) between 1.05x and 1.25x requires credit officer review")
        elif dscr_status == "FAIL":
            hard_fails.append(f"Insufficient SENP Cash-Flow DSCR ({dscr:.2f}x < 1.05x minimum)")
        rules.append(
            PolicyRuleResult(
                rule_id="POL-SENP-DSCR-03",
                category="INTERNAL_CREDIT_POLICY",
                description="Self-Employed (SENP) Account Aggregator DSCR",
                measured_value=f"{dscr:.2f}x",
                threshold=">= 1.25x",
                status=dscr_status,
            )
        )

    # 3. Age at Maturity & Max Tenure
    max_tenure = 360 if req.loan_product == "HOME_LOAN" else 180
    max_age_at_mat = 60 if req.employment_type == "SALARIED" else 65
    age_at_mat = req.age + math.ceil(req.requested_tenure_months / 12.0)

    tenure_ok = req.requested_tenure_months <= max_tenure
    age_ok = req.age >= 21 and age_at_mat <= max_age_at_mat
    if not tenure_ok:
        hard_fails.append(f"Requested tenure {req.requested_tenure_months}m exceeds {req.loan_product} cap of {max_tenure}m")
    if not age_ok:
        hard_fails.append(f"Applicant age at maturity ({age_at_mat} yrs) violates policy limit ({max_age_at_mat} yrs)")

    rules.append(
        PolicyRuleResult(
            rule_id="POL-AGE-TENURE-04",
            category="INTERNAL_CREDIT_POLICY",
            description="Age at Maturity & Product Tenure Ceiling",
            measured_value=f"Age {age_at_mat}y / {req.requested_tenure_months}m",
            threshold=f"<= {max_age_at_mat}y / <= {max_tenure}m",
            status="PASS" if (tenure_ok and age_ok) else "FAIL",
        )
    )

    # 4. Employment / Business Vintage
    min_vintage = 12 if req.employment_type == "SALARIED" else 24
    vint_status = "PASS" if req.employment_vintage_months >= min_vintage else (
        "WARN" if req.employment_vintage_months >= 6 else "FAIL"
    )
    if vint_status == "WARN":
        refer_triggers.append(f"Short vintage ({req.employment_vintage_months}m < {min_vintage}m norm)")
    elif vint_status == "FAIL":
        hard_fails.append(f"Minimum employment/business stability not met ({req.employment_vintage_months}m < 6m)")
    rules.append(
        PolicyRuleResult(
            rule_id="POL-VINTAGE-05",
            category="INTERNAL_CREDIT_POLICY",
            description="Employment / Business Continuity Vintage",
            measured_value=f"{req.employment_vintage_months} months",
            threshold=f">= {min_vintage} months",
            status=vint_status,
        )
    )

    # 5. Bureau Hygiene & Settled/Write-Off Gate
    cibil = int(bureau_payload["cibil_score"])
    dpd_12m = int(bureau_payload["dpd_max_12m"])
    settled = bool(bureau_payload["settled_or_written_off"])
    if settled or cibil < 600 or dpd_12m >= 90:
        b_status = "FAIL"
        hard_fails.append(f"Severe bureau delinquency: CIBIL {cibil}, Max DPD {dpd_12m}d")
    elif cibil < 680 or dpd_12m >= 30:
        b_status = "WARN"
        refer_triggers.append(f"Moderate bureau risk (CIBIL {cibil}, DPD {dpd_12m}d) flagged for credit review")
    else:
        b_status = "PASS"

    rules.append(
        PolicyRuleResult(
            rule_id="POL-BUREAU-06",
            category="INTERNAL_CREDIT_POLICY",
            description="Credit Bureau Threshold & 12M Delinquency Gate",
            measured_value=f"CIBIL {cibil}, DPD {dpd_12m}d",
            threshold="CIBIL >= 680, DPD 0d",
            status=b_status,
        )
    )

    # 6. Collateral Legal & Valuation Variance Gate
    if not prop.cersai_encumbrance_clear:
        col_status = "FAIL"
        hard_fails.append("CERSAI Check Failed: Undisclosed prior mortgage/encumbrance registered on property")
    elif prop.avm_deviation_pct > 25.0 or prop.legal_title_status == "MANUAL_LEGAL_REVIEW":
        col_status = "WARN"
        refer_triggers.append(
            f"Collateral deviation (+{prop.avm_deviation_pct:.1f}% above AVM) or title age requires physical legal/technical check"
        )
    else:
        col_status = "PASS"

    rules.append(
        PolicyRuleResult(
            rule_id="NHB-COLLAT-07",
            category="COLLATERAL_CAP",
            description="CERSAI Encumbrance & AVM Valuation Variance (<= +25%)",
            measured_value=f"CERSAI {'Clear' if prop.cersai_encumbrance_clear else 'LIEN'} | Gap {prop.avm_deviation_pct:+.1f}%",
            threshold="Clear CERSAI & Gap <= +25%",
            status=col_status,
        )
    )

    recommended_max_loan = round(max(0.0, min(req.requested_loan_amount, max_loan_by_ltv, max_loan_by_income)), 2)

    return PolicyEvaluation(
        eligible=len(hard_fails) == 0,
        hard_fail_reasons=hard_fails,
        refer_triggers=refer_triggers,
        applicable_ltv_cap=ltv_cap,
        computed_ltv=round(computed_ltv, 4),
        max_loan_by_ltv=max_loan_by_ltv,
        applicable_foir_cap=foir_cap,
        computed_foir=round(computed_foir, 4),
        dscr=dscr,
        max_loan_by_income=max_loan_by_income,
        recommended_max_loan=recommended_max_loan,
        estimated_emi_at_base_rate=round(est_emi, 2),
        age_at_maturity=age_at_mat,
        rules=rules,
    )

