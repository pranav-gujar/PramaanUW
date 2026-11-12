"""
Stage 5: Unified Digital Document Verification & Collateral Property Assessment.
Combines document parsing/verification with AVM + CERSAI + RERA legal/technical checks
inside the same automated flow.
"""
from __future__ import annotations

from typing import Any, Dict

from app.schemas.underwriting import LoanApplicationRequest, PropertyAssessment


def assess_property_and_collateral(
    req: LoanApplicationRequest,
    collateral_payload: Dict[str, Any],
) -> PropertyAssessment:
    declared_val = float(req.declared_property_value)
    avm_val = float(collateral_payload["avm_estimated_value"])
    avm_conf = float(collateral_payload["avm_confidence"])
    prior_lien = bool(collateral_payload["cersai_prior_charge_found"])
    rera_ok = collateral_payload["rera_status"] == "REGISTERED_COMPLIANT"

    # Deviation: positive when borrower declared value exceeds AVM estimate
    deviation_pct = ((declared_val - avm_val) / max(1.0, avm_val)) * 100.0

    # Conservative risk haircut for LAP / Commercial / Tier-3 / Lower AVM confidence
    haircut = 0.0
    if req.loan_product == "LAP":
        haircut += 5.0
    if req.property_type in ("COMMERCIAL_SHOP", "MIXED_USE"):
        haircut += 5.0
    if req.city_tier == "TIER_3":
        haircut += 4.0
    if avm_conf < 0.80:
        haircut += 3.0

    # RBI/NHB norm: exclude stamp duty & registration; value collateral conservatively at min(Agreement, Assessed)
    effective_avm = avm_val * (1.0 - haircut / 100.0)
    conservative_value = round(min(declared_val, effective_avm), 2)

    if prior_lien:
        legal_status = "ENCUMBERED"
    elif req.property_age_years > 30 or (req.property_type == "RESIDENTIAL_FLAT" and not rera_ok and req.property_age_years < 5):
        legal_status = "MANUAL_LEGAL_REVIEW"
    else:
        legal_status = "CLEAR"

    return PropertyAssessment(
        declared_property_value=round(declared_val, 2),
        avm_estimated_value=round(avm_val, 2),
        avm_confidence=round(avm_conf, 3),
        conservative_assessed_value=conservative_value,
        avm_deviation_pct=round(deviation_pct, 2),
        cersai_encumbrance_clear=not prior_lien,
        rera_verified=rera_ok,
        legal_title_status=legal_status,
        collateral_haircut_pct=round(haircut, 2),
        valuation_method=str(collateral_payload["valuation_source"]),
    )

