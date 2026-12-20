"""Policy Shadow Impact Simulator — Backtest candidate policy rules over persisted DB portfolio.

Allows a Credit Head to change LTV, FOIR, DSCR, CIBIL, or Video-PD thresholds and IMMEDIATELY see:
- How many persisted applications flip outcome (Approve -> Refer, Refer -> Approve, etc.)
- STP %, Auto-Approve %, Smart Refer %, Reject %, Video-PD Trigger % deltas
- Estimated portfolio risk / expected PD delta on approved book
BEFORE publishing the new policy version live!
"""

from typing import Any, Dict, List
from sqlalchemy.orm import Session

from app.engine.policy import assess_collateral, evaluate_policy_rules, evaluate_video_pd_gate
from app.models import Application
from app.schemas import ApplicationInput


def _app_to_input(app: Application) -> ApplicationInput:
    return ApplicationInput(
        applicant_name=app.applicant_name,
        pan=app.pan,
        phone=app.phone,
        email=app.email or "",
        age=app.age,
        gender=app.gender if app.gender in ("Male", "Female", "Other", "Undisclosed") else "Undisclosed",
        city=app.city,
        city_tier=app.city_tier,
        segment=app.segment,
        vintage_months=app.vintage_months,
        employer_or_business=app.employer_or_business or "",
        device_fingerprint=app.device_fingerprint or "",
        dsa_code=app.dsa_code or "DIRECT",
        product_type=app.product_type,
        loan_amount=app.loan_amount,
        tenure_months=app.tenure_months,
        declared_monthly_income=app.declared_monthly_income,
        existing_monthly_emi=app.existing_monthly_emi,
        declared_gst_monthly_turnover=app.declared_gst_monthly_turnover,
        collateral_asset_id=app.collateral_asset_id,
        collateral_type=app.collateral_type,
        property_use=app.property_use or "residential",
        property_agreement_value=app.property_agreement_value,
        stamp_duty_registration=app.stamp_duty_registration,
        property_city=app.property_city or app.city,
        aa_consent_granted=app.aa_consent_granted,
        cibil_score_override=app.cibil_score,
        dpd_12m_override=app.dpd_12m,
        enquiries_6m_override=app.enquiries_6m,
        bureau_settled_override=app.bureau_settled_flag,
        cersai_clear_override=app.cersai_clear,
        rera_verified_override=app.rera_verified,
        avm_value_override=app.avm_value or app.property_agreement_value,
        aa_verified_income_override=app.aa_verified_income or app.declared_monthly_income,
        aa_abb_override=app.aa_abb,
        aa_bounces_override=app.aa_bounces_12m,
        aa_cash_deposit_pct_override=app.aa_cash_deposit_pct,
    )


def _sim_decision(app: Application, policy: Dict[str, Any]) -> Dict[str, Any]:
    inp = _app_to_input(app)
    prop_data = {
        "avm_estimated_value": app.avm_value or app.property_agreement_value,
        "avm_confidence": 0.91 if app.collateral_type == "rera_flat" else (0.62 if app.collateral_type in ("lal_dora", "gram_panchayat") else 0.82),
        "cersai_clear": app.cersai_clear,
        "rera_verified": app.rera_verified,
    }
    aa_data = {
        "verified_monthly_income": app.aa_verified_income or app.declared_monthly_income,
        "cash_deposit_pct": app.aa_cash_deposit_pct,
    }
    bureau_data = {
        "bureau_score": app.cibil_score,
        "dpd_12m": app.dpd_12m,
        "settled_flag": app.bureau_settled_flag,
    }
    col = assess_collateral(inp, prop_data, policy)
    pol_res = evaluate_policy_rules(
        inp=inp,
        aa_data=aa_data,
        bureau_data=bureau_data,
        bureau_status="SUCCESS" if app.cibil_score is not None else "TIMEOUT",
        collateral=col,
        policy=policy,
        annual_rate_pct=app.interest_rate_pct or 10.25,
    )
    vpd = evaluate_video_pd_gate(inp, app.scorecard_score, col, policy, pol_res)

    # Preserve critical fraud hard blocks (tamper / CERSAI lien)
    fraud_hard = app.tamper_detected or (not app.cersai_clear) or app.fraud_score >= 50
    if fraud_hard or pol_res["has_fail"] or app.pd_scorecard > float(policy.get("pd_refer_cutoff", 0.16)):
        outcome = "REJECT"
    elif pol_res["has_warn"] or app.pd_scorecard > float(policy.get("pd_approve_cutoff", 0.055)) or app.fraud_score >= 18:
        outcome = "REFER"
    else:
        outcome = "APPROVE"

    return {
        "outcome": outcome,
        "video_pd": vpd["video_pd_required"],
        "ltv": round(pol_res["effective_ltv"] * 100, 1),
        "foir": round(pol_res["effective_foir"] * 100, 1),
        "dscr": pol_res["dscr"],
    }


def run_shadow_simulation(
    db: Session, baseline_policy: Dict[str, Any], candidate_policy: Dict[str, Any]
) -> Dict[str, Any]:
    apps: List[Application] = db.query(Application).order_by(Application.id.desc()).all()
    if not apps:
        return {"total_apps": 0, "baseline": {}, "candidate": {}, "flipped_cases": []}

    def _agg(results: List[Dict[str, Any]], apps_list: List[Application]) -> Dict[str, Any]:
        n = len(results)
        cnt_a = sum(1 for r in results if r["outcome"] == "APPROVE")
        cnt_r = sum(1 for r in results if r["outcome"] == "REFER")
        cnt_x = sum(1 for r in results if r["outcome"] == "REJECT")
        cnt_vpd = sum(1 for r in results if r["video_pd"])
        app_pds = [a.pd_scorecard for r, a in zip(results, apps_list) if r["outcome"] == "APPROVE"]
        avg_app_pd = round((sum(app_pds) / len(app_pds) * 100), 2) if app_pds else 0.0
        return {
            "approve_count": cnt_a,
            "refer_count": cnt_r,
            "reject_count": cnt_x,
            "approve_pct": round(cnt_a / n * 100, 1),
            "refer_pct": round(cnt_r / n * 100, 1),
            "reject_pct": round(cnt_x / n * 100, 1),
            "stp_pct": round((cnt_a + cnt_x) / n * 100, 1),
            "video_pd_pct": round(cnt_vpd / n * 100, 1),
            "avg_approved_pd_pct": avg_app_pd,
        }

    base_res = [_sim_decision(a, baseline_policy) for a in apps]
    cand_res = [_sim_decision(a, candidate_policy) for a in apps]

    flipped = []
    for a, br, cr in zip(apps, base_res, cand_res):
        if br["outcome"] != cr["outcome"] or br["video_pd"] != cr["video_pd"]:
            flipped.append({
                "app_ref": a.app_ref,
                "applicant_name": a.applicant_name,
                "product_type": a.product_type,
                "segment": a.segment,
                "loan_amount": a.loan_amount,
                "from_outcome": br["outcome"],
                "to_outcome": cr["outcome"],
                "video_pd_changed": br["video_pd"] != cr["video_pd"],
                "to_video_pd": cr["video_pd"],
                "ltv_pct": cr["ltv"],
                "foir_pct": cr["foir"],
            })

    b_agg = _agg(base_res, apps)
    c_agg = _agg(cand_res, apps)

    return {
        "total_apps": len(apps),
        "baseline": b_agg,
        "candidate": c_agg,
        "delta": {
            "approve_pct": round(c_agg["approve_pct"] - b_agg["approve_pct"], 1),
            "refer_pct": round(c_agg["refer_pct"] - b_agg["refer_pct"], 1),
            "reject_pct": round(c_agg["reject_pct"] - b_agg["reject_pct"], 1),
            "stp_pct": round(c_agg["stp_pct"] - b_agg["stp_pct"], 1),
            "video_pd_pct": round(c_agg["video_pd_pct"] - b_agg["video_pd_pct"], 1),
            "avg_approved_pd_pct": round(c_agg["avg_approved_pd_pct"] - b_agg["avg_approved_pd_pct"], 2),
        },
        "flipped_count": len(flipped),
        "flipped_cases": flipped[:25],
    }
