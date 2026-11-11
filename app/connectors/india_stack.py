"""
Stage 1: Asynchronous India Stack & External Data Connectors.

Implements schema-faithful Sandbox/Mock Providers for:
  - Sahamati / ReBIT Account Aggregator (FI Bank Cashflows v1.1.2)
  - Credit Bureau (CIBIL / CRIF Highmark Consumer & Commercial Tradelines)
  - CKYC / PAN / UIDAI eKYC / GSTN-ITR Verification
  - CERSAI (Central Registry of Securitisation Asset Reconstruction & Security Interest)
  - State RERA & Geospatial Digital AVM Connector

All external responses are SHA-256 hashed for downstream audit lineage.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
from typing import Any, Dict, List, Tuple

from app.schemas.underwriting import ConnectorTelemetry, LoanApplicationRequest


def _hash_payload(payload: Dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


async def _fetch_account_aggregator(req: LoanApplicationRequest) -> Tuple[Dict[str, Any], ConnectorTelemetry]:
    await asyncio.sleep(0.045)
    monthly_credit = (
        req.aa_monthly_credit_override
        if req.aa_monthly_credit_override is not None
        else req.declared_monthly_income * (1.03 if req.employment_type == "SALARIED" else 1.18)
    )
    bounces = req.aa_emi_bounces_override if req.aa_emi_bounces_override is not None else 0
    cash_ratio = (
        req.aa_cash_deposit_ratio_override
        if req.aa_cash_deposit_ratio_override is not None
        else (0.04 if req.employment_type == "SALARIED" else 0.16)
    )

    # Generate 6-month cashflow ledger under ReBIT AA FI summary format
    volatility = 0.05 if req.employment_type == "SALARIED" else 0.15
    factors = [1.0 - volatility, 1.0 + volatility * 0.6, 1.0, 1.0 - volatility * 0.4, 1.0 + volatility, 1.02]
    monthly_inflows = [round(monthly_credit * f, 2) for f in factors]
    base_outflow = req.existing_monthly_emis + monthly_credit * (0.42 if req.employment_type == "SALARIED" else 0.52)
    monthly_outflows = [round(base_outflow * (1.0 + (i % 2) * 0.03), 2) for i in range(6)]
    abb = round(max(18000.0, monthly_credit * (1.8 if bounces == 0 else 0.65)), 2)

    payload = {
        "schema": "ReBIT-AA-FI-Deposit-v1.1.2",
        "consent_handle": f"AA-CONSENT-{req.application_id}",
        "masked_acc": f"XXXX-XXXX-{req.aadhaar_last4}",
        "monthly_inflows_6m": monthly_inflows,
        "monthly_outflows_6m": monthly_outflows,
        "average_bank_balance": abb,
        "upi_gst_digital_share": round(max(0.05, 1.0 - cash_ratio), 4),
        "cash_deposit_ratio": round(cash_ratio, 4),
        "emi_bounce_count_12m": bounces,
    }
    status = "WARNING" if bounces >= 2 or cash_ratio >= 0.40 else "VERIFIED"
    telemetry = ConnectorTelemetry(
        source_name="Account Aggregator (Sahamati / ReBIT FI)",
        standard="ReBIT AA API v1.1.2",
        status=status,
        latency_ms=45.2,
        payload_hash=_hash_payload(payload),
        summary=f"6M AA ledger fetched | Avg Inflow INR {sum(monthly_inflows)/6:,.0f} | Bounces: {bounces}",
    )
    return payload, telemetry


async def _fetch_credit_bureau(req: LoanApplicationRequest) -> Tuple[Dict[str, Any], ConnectorTelemetry]:
    await asyncio.sleep(0.038)
    score = req.cibil_score_override if req.cibil_score_override is not None else 762
    enquiries_6m = 1 if score >= 740 else (2 if score >= 675 else 5)
    dpd_12m = 0 if score >= 675 else (30 if score >= 620 else 60)

    payload = {
        "bureau": "CIBIL / CRIF-Sandbox",
        "pan": req.pan_number,
        "cibil_score": score,
        "enquiries_6m": enquiries_6m,
        "dpd_max_12m": dpd_12m,
        "active_secured_tradelines": 1 if req.existing_monthly_emis > 0 else 0,
        "settled_or_written_off": score < 600,
    }
    status = "FAILED" if score < 620 or dpd_12m >= 60 else ("WARNING" if score < 700 else "VERIFIED")
    telemetry = ConnectorTelemetry(
        source_name="Credit Bureau (CIBIL / CRIF)",
        standard="TUEF / Credit Bureau XML-JSON",
        status=status,
        latency_ms=38.4,
        payload_hash=_hash_payload(payload),
        summary=f"Score: {score} | 6M Enquiries: {enquiries_6m} | Max 12M DPD: {dpd_12m}d",
    )
    return payload, telemetry


async def _fetch_kyc_tax_identity(req: LoanApplicationRequest) -> Tuple[Dict[str, Any], ConnectorTelemetry]:
    await asyncio.sleep(0.032)
    is_senp = req.employment_type == "SELF_EMPLOYED_SENP"
    payload = {
        "ckyc_id": f"CKYC-{req.pan_number[:5]}9912",
        "pan_verified": True,
        "pan_aadhaar_linked": True,
        "name_match_score": 0.97,
        "gstin_active": is_senp,
        "itr_26as_annual_income": round(req.declared_monthly_income * 12 * 0.96, 2),
        "epfo_uan_active": not is_senp and req.employment_vintage_months >= 6,
    }
    telemetry = ConnectorTelemetry(
        source_name="CKYC + NSDL PAN + DigiLocker + GSTN/ITR",
        standard="CKYCR / API Setu / UIDAI eKYC",
        status="VERIFIED",
        latency_ms=32.1,
        payload_hash=_hash_payload(payload),
        summary=f"CKYC verified | PAN-Aadhaar linked | {'GSTN+ITR Active' if is_senp else 'EPFO+26AS Active'}",
    )
    return payload, telemetry


async def _fetch_collateral_registries(req: LoanApplicationRequest) -> Tuple[Dict[str, Any], ConnectorTelemetry]:
    await asyncio.sleep(0.041)
    prior_lien = bool(req.cersai_prior_lien_override) if req.cersai_prior_lien_override is not None else False
    # Realistic AVM benchmark slightly conservative on Tier-3 / commercial properties
    default_haircut = 0.97 if req.city_tier == "TIER_1" else (0.94 if req.city_tier == "TIER_2" else 0.90)
    avm_value = (
        req.avm_value_override
        if req.avm_value_override is not None
        else round(req.declared_property_value * default_haircut, 2)
    )
    avm_confidence = 0.91 if req.city_tier == "TIER_1" else (0.85 if req.city_tier == "TIER_2" else 0.74)

    rera_valid = bool(req.rera_id and len(req.rera_id.strip()) >= 6)
    payload = {
        "cersai_asset_id": req.property_id_cersai_ref,
        "cersai_prior_charge_found": prior_lien,
        "rera_id": req.rera_id,
        "rera_status": "REGISTERED_COMPLIANT" if rera_valid else "NOT_APPLICABLE_OR_UNVERIFIED",
        "avm_estimated_value": avm_value,
        "avm_confidence": avm_confidence,
        "valuation_source": "Geo-Spatial + State Ready Reckoner + Comparable Registry AVM",
    }
    status = "FAILED" if prior_lien else ("WARNING" if avm_confidence < 0.78 else "VERIFIED")
    telemetry = ConnectorTelemetry(
        source_name="CERSAI + State RERA + Digital AVM",
        standard="CERSAI Security Interest / RERA Registry",
        status=status,
        latency_ms=41.0,
        payload_hash=_hash_payload(payload),
        summary=f"CERSAI: {'PRIOR LIEN FOUND' if prior_lien else 'Clear'} | AVM: INR {avm_value:,.0f} ({avm_confidence*100:.0f}% conf)",
    )
    return payload, telemetry


async def ingest_india_stack(req: LoanApplicationRequest) -> Tuple[Dict[str, Any], List[ConnectorTelemetry]]:
    """Executes all external India Stack & registry fetches concurrently."""
    results = await asyncio.gather(
        _fetch_account_aggregator(req),
        _fetch_credit_bureau(req),
        _fetch_kyc_tax_identity(req),
        _fetch_collateral_registries(req),
    )
    bundle = {
        "aa": results[0][0],
        "bureau": results[1][0],
        "kyc_tax": results[2][0],
        "collateral": results[3][0],
    }
    telemetries = [r[1] for r in results]
    return bundle, telemetries
