"""5-Layer Fraud, KYC/AML & Live Database Collision Graph Engine."""

from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.config import SANCTIONS_PEP_WATCHLIST
from app.models import Application
from app.schemas import ApplicationInput


def _fuzzy_score(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower().strip(), b.lower().strip()).ratio()


def run_fraud_aml_checks(
    db: Session,
    inp: ApplicationInput,
    aa_data: Dict[str, Any],
    kyc_data: Dict[str, Any],
    prop_data: Dict[str, Any],
    doc_forensics: Optional[Dict[str, Any]],
    policy: Dict[str, Any],
    exclude_app_ref: Optional[str] = None,
) -> Dict[str, Any]:
    flags: List[Dict[str, Any]] = []
    score = 0.0  # 0 to 100 risk score
    hard_reject = False
    refer_required = False

    # Layer 1: KYC & Identity Linkage
    if not kyc_data.get("pan_valid", True):
        score += 30
        refer_required = True
        flags.append({
            "layer": "KYC-01",
            "severity": "HIGH",
            "title": "Invalid PAN Format / Linkage Warning",
            "detail": f"PAN '{inp.pan}' failed format/NSDL linkage check.",
        })

    # Layer 2: Document Forensics (Real PyMuPDF + Running-Balance Arithmetic!)
    tamper_detected = False
    if doc_forensics:
        if doc_forensics.get("overall_tamper_flag"):
            tamper_detected = True
            hard_reject = True
            score += 55
            is_stealth = doc_forensics.get("stealth_math_tamper_flag", False)
            flags.append({
                "layer": "DOC-02",
                "severity": "CRITICAL",
                "title": "STEALTH Running-Balance Tamper Detected" if is_stealth else "PDF Tampering / Forgery Detected",
                "detail": "; ".join(doc_forensics.get("tamper_reasons", ["Document integrity check failed."])),
            })

    # Layer 3: Cross-Source Income Reconciliation (Declared vs AA / Parsed Bank Credits)
    ver_inc = float(aa_data.get("verified_monthly_income", inp.declared_monthly_income))
    gap_pct = round(((inp.declared_monthly_income - ver_inc) / max(1.0, ver_inc)) * 100.0, 1)
    rej_gap = float(policy.get("income_mismatch_reject_pct", 25.0))
    ref_gap = float(policy.get("income_mismatch_refer_pct", 15.0))
    if gap_pct >= rej_gap:
        hard_reject = True
        score += 35
        flags.append({
            "layer": "INC-03",
            "severity": "CRITICAL",
            "title": "Income Inflation Mismatch (>25%)",
            "detail": f"Declared INR {inp.declared_monthly_income:,.0f}/mo vs verified INR {ver_inc:,.0f}/mo (+{gap_pct:.1f}% inflation).",
        })
    elif gap_pct >= ref_gap:
        refer_required = True
        score += 18
        flags.append({
            "layer": "INC-03",
            "severity": "MEDIUM",
            "title": "Income Reconciliation Variance",
            "detail": f"Declared INR {inp.declared_monthly_income:,.0f}/mo exceeds verified INR {ver_inc:,.0f}/mo by +{gap_pct:.1f}%.",
        })

    # Layer 4: PMLA / PEP Sanctions Fuzzy Screening + Cash Spike EDD
    best_pep = None
    best_sim = 0.0
    for entry in SANCTIONS_PEP_WATCHLIST:
        sim = _fuzzy_score(inp.applicant_name, entry["name"])
        if sim > best_sim:
            best_sim = sim
            best_pep = entry
    if best_pep and best_sim >= 0.84:
        hard_reject = True
        score += 60
        flags.append({
            "layer": "AML-04",
            "severity": "CRITICAL",
            "title": f"PMLA / PEP Watchlist Match ({best_sim*100:.0f}%)",
            "detail": f"Matched '{best_pep['name']}' on {best_pep['list']} ({best_pep['category']}). Escalate to MLRO.",
        })

    cash_pct = float(aa_data.get("cash_deposit_pct", 0.0))
    edd_threshold = float(policy.get("cash_deposit_edd_pct", 45.0))
    if cash_pct >= edd_threshold:
        refer_required = True
        score += 20
        flags.append({
            "layer": "AML-04",
            "severity": "MEDIUM",
            "title": "High Unexplained Cash Deposit Share (EDD)",
            "detail": f"Cash deposits are {cash_pct:.1f}% of total inflows (≥ {edd_threshold:.0f}% Enhanced Due Diligence trigger).",
        })

    # Layer 5: REAL Database Collision Graph (multi-funding / fraud-ring check across persisted apps!)
    q = db.query(Application)
    if exclude_app_ref:
        q = q.filter(Application.app_ref != exclude_app_ref)

    collateral_hits = q.filter(Application.collateral_asset_id == inp.collateral_asset_id).all()
    if collateral_hits:
        hard_reject = True
        score += 45
        refs = ", ".join([h.app_ref for h in collateral_hits[:3]])
        flags.append({
            "layer": "GRP-05",
            "severity": "CRITICAL",
            "title": "Duplicate Collateral Multi-Funding Collision",
            "detail": f"Collateral asset '{inp.collateral_asset_id}' already linked to existing application(s): {refs}.",
        })

    if not prop_data.get("cersai_clear", True):
        hard_reject = True
        score += 40
        flags.append({
            "layer": "GRP-05",
            "severity": "CRITICAL",
            "title": "CERSAI Undisclosed Prior Lien",
            "detail": f"Prior active charge found on asset '{inp.collateral_asset_id}'.",
        })

    phone_hits = q.filter(Application.phone == inp.phone, Application.pan != inp.pan.upper()).all()
    device_hits = (
        q.filter(Application.device_fingerprint == inp.device_fingerprint, Application.pan != inp.pan.upper()).all()
        if inp.device_fingerprint
        else []
    )
    if phone_hits or device_hits:
        refer_required = True
        score += 22
        refs = ", ".join(list({h.app_ref for h in (phone_hits + device_hits)})[:3])
        flags.append({
            "layer": "GRP-05",
            "severity": "HIGH",
            "title": "Shared Entity / Fraud-Ring Signal",
            "detail": f"Phone or device fingerprint shared with different PAN in application(s): {refs}.",
        })

    return {
        "fraud_score": round(min(100.0, score), 1),
        "tamper_detected": tamper_detected,
        "income_variance_pct": gap_pct,
        "pep_best_match_pct": round(best_sim * 100.0, 1),
        "collateral_collisions": len(collateral_hits),
        "shared_entity_hits": len(phone_hits) + len(device_hits),
        "hard_reject": hard_reject,
        "refer_required": refer_required,
        "flags": flags,
    }
