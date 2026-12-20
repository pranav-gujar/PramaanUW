"""Versioned NHB/RBI Policy, Non-Standard Collateral Router & Smart Video-PD Gate.

Key real-world HHFL & RBI details built in:
- Consolidated RBI HFC Directions LTV slabs: 90% (<=30L), 80% (30-75L), 75% (>75L) for HL; 65%/55% for LAP
- **RBI Rs 10 Lakh Stamp Duty Exception**: excluded for properties > Rs 10L; allowed for EWS/LIG <= Rs 10L!
- **Real HHFL Collateral Classes**: rera_flat, freehold, society_patta, gram_panchayat, lal_dora
- **Confidence-Gated VideoCX-style Video PD**: only triggered for borderline/SENP/non-standard collateral cases
"""

import math
from typing import Any, Dict, List, Optional

from app.schemas import ApplicationInput


def compute_emi(principal: float, annual_rate_pct: float, tenure_months: int) -> float:
    if principal <= 0 or tenure_months <= 0:
        return 0.0
    r = (annual_rate_pct / 100.0) / 12.0
    if r == 0:
        return round(principal / tenure_months, 2)
    emi = principal * r * ((1 + r) ** tenure_months) / (((1 + r) ** tenure_months) - 1)
    return round(emi, 2)


def max_principal_from_emi(max_emi: float, annual_rate_pct: float, tenure_months: int) -> float:
    if max_emi <= 0 or tenure_months <= 0:
        return 0.0
    r = (annual_rate_pct / 100.0) / 12.0
    if r == 0:
        return round(max_emi * tenure_months, 0)
    p = max_emi * (((1 + r) ** tenure_months) - 1) / (r * ((1 + r) ** tenure_months))
    return round(max(0.0, p), -3)


def assess_collateral(
    inp: ApplicationInput, prop_data: Dict[str, Any], policy: Dict[str, Any]
) -> Dict[str, Any]:
    raw_avm = float(prop_data.get("avm_estimated_value", inp.property_agreement_value))
    avm_conf = float(prop_data.get("avm_confidence", 0.80))

    c_haircut = float(policy.get("collateral_haircuts", {}).get(inp.collateral_type, 0.05))
    t_haircut = float(policy.get("tier_haircuts", {}).get(inp.city_tier, 0.02))
    comm_haircut = float(policy.get("commercial_extra_haircut", 0.05)) if inp.property_use == "commercial" else 0.0
    low_conf_haircut = 0.03 if avm_conf < 0.70 else 0.0
    total_haircut = min(0.30, round(c_haircut + t_haircut + comm_haircut + low_conf_haircut, 4))

    avm_after_haircut = round(raw_avm * (1.0 - total_haircut), 0)

    # RBI HFC Master Direction rule: stamp duty & registration excluded for properties > Rs 10L,
    # ALLOWED for EWS/LIG dwelling units <= Rs 10L (HL only)
    stamp_limit = float(policy.get("stamp_duty_exception_limit_inr", 1_000_000))
    include_stamp = (
        inp.product_type == "HL"
        and inp.property_agreement_value <= stamp_limit
        and inp.stamp_duty_registration > 0
    )
    declared_base = inp.property_agreement_value + (inp.stamp_duty_registration if include_stamp else 0.0)
    assessed_value = round(min(declared_base, avm_after_haircut), 0)
    val_gap_pct = round(((inp.property_agreement_value - raw_avm) / max(1.0, raw_avm)) * 100.0, 2)

    # Dynamic Collateral Routing (real-world HHFL differentiation)
    if inp.collateral_type in ("lal_dora", "gram_panchayat") or not prop_data.get("cersai_clear", True):
        route = "LEGAL_TECH_REFER"
        route_reason = f"Non-standard title ({inp.collateral_type}) or prior lien requires legal & physical technical valuation"
    elif inp.collateral_type == "society_patta" or avm_conf < 0.75 or abs(val_gap_pct) > 15.0:
        route = "HYBRID_DESK"
        route_reason = "Moderate title/AVM confidence — automated desktop valuation + regional legal title check"
    else:
        route = "DIGITAL_AVM"
        route_reason = "Clear standard title & high AVM confidence — zero physical valuation required"

    return {
        "collateral_type": inp.collateral_type,
        "agreement_value": inp.property_agreement_value,
        "stamp_duty_registration": inp.stamp_duty_registration,
        "stamp_duty_included_flag": include_stamp,
        "stamp_duty_rule_note": (
            f"INCLUDED per RBI EWS/LIG affordable housing exception (property ≤ INR {stamp_limit:,.0f})"
            if include_stamp
            else f"EXCLUDED per RBI HFC Directions (property > INR {stamp_limit:,.0f} or LAP)"
        ),
        "raw_avm_value": raw_avm,
        "avm_confidence": avm_conf,
        "haircut_breakdown": {
            "collateral_type_haircut_pct": round(c_haircut * 100, 1),
            "city_tier_haircut_pct": round(t_haircut * 100, 1),
            "commercial_extra_pct": round(comm_haircut * 100, 1),
            "low_confidence_pct": round(low_conf_haircut * 100, 1),
            "total_haircut_pct": round(total_haircut * 100, 1),
        },
        "avm_after_haircut": avm_after_haircut,
        "assessed_value": assessed_value,
        "declared_vs_avm_gap_pct": val_gap_pct,
        "cersai_clear": bool(prop_data.get("cersai_clear", True)),
        "rera_verified": bool(prop_data.get("rera_verified", True)),
        "collateral_route": route,
        "collateral_route_reason": route_reason,
    }


def get_ltv_cap(inp: ApplicationInput, policy: Dict[str, Any]) -> float:
    if inp.product_type == "LAP":
        return float(
            policy["lap_ltv_commercial"]
            if inp.property_use == "commercial"
            else policy["lap_ltv_residential"]
        )
    if inp.loan_amount <= 3_000_000:
        return float(policy["hl_ltv_up_to_30l"])
    elif inp.loan_amount <= 7_500_000:
        return float(policy["hl_ltv_30l_to_75l"])
    return float(policy["hl_ltv_above_75l"])


def get_foir_cap(inp: ApplicationInput, verified_income: float, policy: Dict[str, Any]) -> float:
    if inp.product_type == "LAP":
        return float(policy.get("lap_foir_cap", 0.55))
    if verified_income <= 50_000:
        return float(policy.get("foir_cap_low_income", 0.50))
    elif verified_income <= 100_000:
        return float(policy.get("foir_cap_mid_income", 0.55))
    return float(policy.get("foir_cap_high_income", 0.60))


def evaluate_policy_rules(
    inp: ApplicationInput,
    aa_data: Dict[str, Any],
    bureau_data: Dict[str, Any],
    bureau_status: str,
    collateral: Dict[str, Any],
    policy: Dict[str, Any],
    annual_rate_pct: float,
) -> Dict[str, Any]:
    rules: List[Dict[str, Any]] = []

    verified_income = float(aa_data.get("verified_monthly_income", inp.declared_monthly_income))
    # SENP income triangulation: blend AA verified cashflow with GST margin proxy (conservative)
    gst_proxy = inp.declared_gst_monthly_turnover * 0.14 if (inp.segment == "senp" and inp.declared_gst_monthly_turnover > 0) else 0.0
    if inp.segment == "senp" and gst_proxy > 0:
        effective_income = round(0.65 * verified_income + 0.35 * max(verified_income * 0.75, gst_proxy), 0)
    else:
        effective_income = round(min(inp.declared_monthly_income * 1.15, verified_income), 0)

    proposed_emi = compute_emi(inp.loan_amount, annual_rate_pct, inp.tenure_months)
    ltv_cap = get_ltv_cap(inp, policy)
    foir_cap = get_foir_cap(inp, effective_income, policy)
    effective_ltv = round(inp.loan_amount / max(1.0, collateral["assessed_value"]), 4)
    effective_foir = round((inp.existing_monthly_emi + proposed_emi) / max(1.0, effective_income), 4)

    # Rule 1: LTV
    ltv_tol = float(policy.get("ltv_edge_tolerance", 0.05))
    if effective_ltv <= ltv_cap:
        ltv_status = "PASS"
        ltv_msg = f"LTV {effective_ltv*100:.1f}% ≤ RBI/HHFL slab {ltv_cap*100:.0f}%"
    elif effective_ltv <= ltv_cap + ltv_tol:
        ltv_status = "WARN"
        ltv_msg = f"Edge LTV {effective_ltv*100:.1f}% slightly exceeds {ltv_cap*100:.0f}% (within +{ltv_tol*100:.0f}% refer band)"
    else:
        ltv_status = "FAIL"
        ltv_msg = f"Hard LTV breach: {effective_ltv*100:.1f}% > {ltv_cap*100:.0f}% regulatory cap"
    rules.append({
        "rule_id": "RBI-LTV-01",
        "title": f"{inp.product_type} LTV Ceiling & Stamp Duty Norm",
        "status": ltv_status,
        "observed": f"{effective_ltv*100:.1f}%",
        "threshold": f"≤ {ltv_cap*100:.0f}%",
        "detail": f"{ltv_msg}. Stamp duty: {collateral['stamp_duty_rule_note']}",
    })

    # Rule 2: FOIR
    foir_tol = float(policy.get("foir_edge_tolerance", 0.06))
    if effective_foir <= foir_cap:
        foir_status = "PASS"
        foir_msg = f"FOIR {effective_foir*100:.1f}% ≤ policy cap {foir_cap*100:.0f}%"
    elif effective_foir <= foir_cap + foir_tol:
        foir_status = "WARN"
        foir_msg = f"Stretched FOIR {effective_foir*100:.1f}% vs {foir_cap*100:.0f}% — Smart Refer eligible"
    else:
        foir_status = "FAIL"
        foir_msg = f"Over-leveraged: FOIR {effective_foir*100:.1f}% exceeds {foir_cap*100:.0f}% cap"
    rules.append({
        "rule_id": "POL-FOIR-02",
        "title": "Repayment Capacity (FOIR)",
        "status": foir_status,
        "observed": f"{effective_foir*100:.1f}%",
        "threshold": f"≤ {foir_cap*100:.0f}%",
        "detail": foir_msg,
    })

    # Rule 3: SENP Cash-Flow DSCR
    dscr: Optional[float] = None
    if inp.segment == "senp":
        surplus = max(0.0, effective_income - inp.existing_monthly_emi)
        dscr = round(surplus / max(1.0, proposed_emi), 2)
        target = float(policy.get("senp_dscr_target", 1.25))
        floor = float(policy.get("senp_dscr_hard_floor", 1.05))
        if dscr >= target:
            d_status = "PASS"
        elif dscr >= floor:
            d_status = "WARN"
        else:
            d_status = "FAIL"
        rules.append({
            "rule_id": "HHFL-SENP-03",
            "title": "Self-Employed Cash-Flow DSCR",
            "status": d_status,
            "observed": f"{dscr:.2f}x",
            "threshold": f"≥ {target:.2f}x (floor {floor:.2f}x)",
            "detail": f"Monthly AA/GST triangulated surplus INR {surplus:,.0f} vs proposed EMI INR {proposed_emi:,.0f}",
        })

    # Rule 4: Age & Tenure
    max_tenure = (
        int(policy.get("max_tenure_lap_months", 180))
        if inp.product_type == "LAP"
        else int(policy.get("max_tenure_hl_salaried_months", 360) if inp.segment == "salaried" else policy.get("max_tenure_hl_senp_months", 300))
    )
    max_age_mat = int(
        policy.get("max_age_maturity_salaried", 60)
        if inp.segment == "salaried"
        else policy.get("max_age_maturity_senp", 65)
    )
    age_at_maturity = round(inp.age + inp.tenure_months / 12.0, 1)
    if inp.tenure_months <= max_tenure and age_at_maturity <= max_age_mat:
        at_status = "PASS"
    elif age_at_maturity <= max_age_mat + 2 and inp.tenure_months <= max_tenure:
        at_status = "WARN"
    else:
        at_status = "FAIL"
    rules.append({
        "rule_id": "POL-AGE-04",
        "title": "Tenure & Age at Maturity",
        "status": at_status,
        "observed": f"{inp.tenure_months}m / {age_at_maturity}y",
        "threshold": f"≤ {max_tenure}m / ≤ {max_age_mat}y",
        "detail": f"{inp.product_type} ({inp.segment.upper()}) maturity check",
    })

    # Rule 5: Vintage
    min_vin = int(
        policy.get("min_vintage_salaried_months", 12)
        if inp.segment == "salaried"
        else policy.get("min_vintage_senp_months", 24)
    )
    v_status = "PASS" if inp.vintage_months >= min_vin else ("WARN" if inp.vintage_months >= min_vin // 2 else "FAIL")
    rules.append({
        "rule_id": "POL-VIN-05",
        "title": "Employment / Business Vintage",
        "status": v_status,
        "observed": f"{inp.vintage_months}m",
        "threshold": f"≥ {min_vin}m",
        "detail": f"Stability continuity check for {inp.segment.upper()} segment",
    })

    # Rule 6: Bureau Gate (handles live timeout gracefully!)
    if bureau_status == "TIMEOUT" or bureau_data.get("bureau_score") is None:
        rules.append({
            "rule_id": "POL-BUR-06",
            "title": "Credit Bureau Health (CIBIL/CRIF)",
            "status": "WARN",
            "observed": "TIMEOUT",
            "threshold": f"≥ {policy.get('min_cibil_auto_approve', 680)}",
            "detail": "Primary bureau timed out — fail-safe Smart Refer (never blind-approve without bureau)",
        })
    else:
        cibil = int(bureau_data["bureau_score"])
        dpd = int(bureau_data.get("dpd_12m", 0))
        settled = bool(bureau_data.get("settled_flag", False))
        min_app = int(policy.get("min_cibil_auto_approve", 680))
        min_rej = int(policy.get("min_cibil_hard_reject", 600))
        dpd_app = int(policy.get("max_dpd_12m_auto_approve", 29))
        dpd_rej = int(policy.get("max_dpd_12m_hard_reject", 89))
        if settled or cibil < min_rej or dpd > dpd_rej:
            b_status = "FAIL"
        elif cibil < min_app or dpd > dpd_app:
            b_status = "WARN"
        else:
            b_status = "PASS"
        rules.append({
            "rule_id": "POL-BUR-06",
            "title": "Credit Bureau Health (CIBIL/CRIF)",
            "status": b_status,
            "observed": f"CIBIL {cibil} / DPD {dpd}d",
            "threshold": f"≥ {min_app}, DPD ≤ {dpd_app}d",
            "detail": f"Settled/written-off flag: {settled}",
        })

    # Rule 7: Collateral Title & CERSAI
    if not collateral["cersai_clear"]:
        c_status = "FAIL"
        c_msg = "ACTIVE PRIOR CHARGE / LIEN on CERSAI registry"
    elif collateral["collateral_route"] == "LEGAL_TECH_REFER":
        c_status = "WARN"
        c_msg = f"Non-standard title ({inp.collateral_type}) requires legal & physical technical verification"
    elif not collateral["rera_verified"] and inp.collateral_type == "rera_flat":
        c_status = "WARN"
        c_msg = "RERA registration unverified — legal hold"
    else:
        c_status = "PASS"
        c_msg = f"CERSAI clear; route = {collateral['collateral_route']}"
    rules.append({
        "rule_id": "NHB-COL-07",
        "title": "CERSAI Encumbrance & Title Routing",
        "status": c_status,
        "observed": collateral["collateral_route"],
        "threshold": "CERSAI Clear",
        "detail": c_msg,
    })

    # Calculate max eligible loan (minimum of LTV cap and FOIR cap)
    max_by_ltv = math.floor(collateral["assessed_value"] * ltv_cap / 1000.0) * 1000.0
    max_emi_allowed = max(0.0, effective_income * foir_cap - inp.existing_monthly_emi)
    max_by_foir = max_principal_from_emi(max_emi_allowed, annual_rate_pct, inp.tenure_months)
    recommended_max_loan = max(0.0, min(max_by_ltv, max_by_foir))

    return {
        "rules": rules,
        "effective_income": effective_income,
        "proposed_emi": proposed_emi,
        "ltv_cap": ltv_cap,
        "effective_ltv": effective_ltv,
        "foir_cap": foir_cap,
        "effective_foir": effective_foir,
        "dscr": dscr,
        "max_by_ltv": max_by_ltv,
        "max_by_foir": max_by_foir,
        "recommended_max_loan": recommended_max_loan,
        "has_fail": any(r["status"] == "FAIL" for r in rules),
        "has_warn": any(r["status"] == "WARN" for r in rules),
    }


def evaluate_video_pd_gate(
    inp: ApplicationInput,
    scorecard_score: int,
    collateral: Dict[str, Any],
    policy: Dict[str, Any],
    policy_res: Dict[str, Any],
) -> Dict[str, Any]:
    """Confidence-gated trigger for HHFL's existing VideoCX.io Video PD platform."""
    threshold = int(policy.get("video_pd_score_threshold", 755))
    reasons: List[str] = []
    if inp.segment == "senp" and scorecard_score < threshold:
        reasons.append(f"SENP scorecard ({scorecard_score}) below fast-track threshold ({threshold})")
    if inp.collateral_type in ("lal_dora", "gram_panchayat"):
        reasons.append(f"Non-standard collateral ({inp.collateral_type}) warrants remote property/owner PD")
    if policy_res.get("dscr") is not None and policy_res["dscr"] < float(policy.get("senp_dscr_target", 1.25)):
        reasons.append(f"Borderline SENP DSCR ({policy_res['dscr']}x)")
    if inp.loan_amount >= 5_000_000 and inp.segment == "senp":
        reasons.append("High-ticket SENP exposure (≥ INR 50L)")

    return {
        "video_pd_required": len(reasons) > 0,
        "platform": "VideoCX.io Bridge (Existing HHFL Stack)",
        "reason": "; ".join(reasons) if reasons else "Skipped — high confidence digital proof satisfies STP criteria",
        "reasons": reasons,
    }
