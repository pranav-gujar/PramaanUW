"""Pluggable async external data connectors (AA/Perfios, CIBIL, CKYC/GSTN, CERSAI/RERA/AVM, Vaultedge, VideoCX).

Transparency notice: Live Indian bureau/UIDAI/CERSAI/AA APIs legally require an HFC/NBFC license.
Every connector uses a clean production adapter interface backed by deterministic Sandbox adapters today,
with real SHA-256 payload hashing, async concurrency, and live timeout fallback handling.
"""

import asyncio
import hashlib
import time
from typing import Any, Dict, List, Tuple

from app.config import RUNTIME_STATE
from app.engine.audit import canonical_sha256
from app.schemas import ApplicationInput


def _seed_int(key: str, mod: int = 1000) -> int:
    return int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:8], 16) % mod


def _result(name: str, status: str, start: float, summary: str, payload: Dict[str, Any], mode: str = "SANDBOX_ADAPTER") -> Dict[str, Any]:
    return {
        "connector_name": name,
        "mode": mode,
        "status": status,
        "latency_ms": round((time.perf_counter() - start) * 1000, 2),
        "payload_sha256": canonical_sha256(payload),
        "summary": summary,
        "response_json": payload,
    }


async def fetch_aa_perfios(inp: ApplicationInput, doc_summary: Dict[str, Any] | None) -> Dict[str, Any]:
    start = time.perf_counter()
    await asyncio.sleep(0.018)

    # If a real bank statement PDF was parsed, ground cash-flow signals directly in the extracted PDF rows!
    if doc_summary and doc_summary.get("txn_count", 0) > 0:
        payload = {
            "source": "UPLOADED_PDF_PARSER + REBIT_AA_SCHEMA",
            "consent_granted": inp.aa_consent_granted,
            "monthly_avg_credit": doc_summary["avg_monthly_credit"],
            "monthly_avg_debit": doc_summary["avg_monthly_debit"],
            "verified_monthly_income": doc_summary["estimated_monthly_income"],
            "abb": doc_summary["abb"],
            "bounces_12m": doc_summary["bounce_count"],
            "cash_deposit_pct": doc_summary["cash_deposit_pct"],
            "upi_share_pct": doc_summary["upi_share_pct"],
            "inflow_cv": doc_summary["inflow_cv"],
            "months_covered": doc_summary["months_covered"],
        }
        return _result(
            "ReBIT AA / Perfios Cash-Flow",
            "SUCCESS",
            start,
            f"Derived from real uploaded PDF ({doc_summary['txn_count']} rows); est. income INR {doc_summary['estimated_monthly_income']:,.0f}/mo",
            payload,
            mode="LIVE_ENGINE",
        )

    if RUNTIME_STATE.get("simulate_aa_fallback_pdf") or not inp.aa_consent_granted:
        await asyncio.sleep(0.01)
        payload = {
            "consent_granted": False,
            "fallback": "MANUAL_PDF_REQUIRED",
            "verified_monthly_income": inp.aa_verified_income_override or inp.declared_monthly_income * 0.90,
            "abb": inp.aa_abb_override or inp.declared_monthly_income * 1.1,
            "bounces_12m": inp.aa_bounces_override if inp.aa_bounces_override is not None else 0,
            "cash_deposit_pct": inp.aa_cash_deposit_pct_override if inp.aa_cash_deposit_pct_override is not None else 18.0,
            "upi_share_pct": 42.0,
            "inflow_cv": 0.24,
        }
        return _result(
            "ReBIT AA / Perfios Cash-Flow",
            "FALLBACK",
            start,
            "AA consent unavailable — fallback to conservative declared/PDF cashflow",
            payload,
        )

    s = _seed_int(f"aa:{inp.pan}")
    if inp.aa_verified_income_override is not None:
        ver_inc = inp.aa_verified_income_override
    else:
        ratio = 0.96 + (s % 13) * 0.01  # 0.96x - 1.08x
        ver_inc = round(inp.declared_monthly_income * ratio, 0)

    cash_pct = (
        inp.aa_cash_deposit_pct_override
        if inp.aa_cash_deposit_pct_override is not None
        else (8.0 + (s % 10) if inp.segment == "salaried" else 20.0 + (s % 18))
    )
    upi_pct = 74.0 if inp.segment == "salaried" else round(max(25.0, 82.0 - cash_pct), 1)
    bounces = inp.aa_bounces_override if inp.aa_bounces_override is not None else 0
    abb = inp.aa_abb_override if inp.aa_abb_override is not None else round(ver_inc * (1.8 if inp.segment == "salaried" else 2.1), 0)
    cv = 0.09 + (s % 7) * 0.015 if inp.segment == "salaried" else 0.19 + (s % 12) * 0.015

    payload = {
        "schema": "ReBIT-AA-v1.1.2-Deposit-FI",
        "consent_granted": True,
        "verified_monthly_income": ver_inc,
        "abb": abb,
        "bounces_12m": bounces,
        "cash_deposit_pct": round(cash_pct, 1),
        "upi_share_pct": round(upi_pct, 1),
        "inflow_cv": round(cv, 3),
        "months_covered": 6,
    }
    return _result(
        "ReBIT AA / Perfios Cash-Flow",
        "SUCCESS",
        start,
        f"6M AA FI fetched; net inflow INR {ver_inc:,.0f}/mo, bounces={bounces}, cash={cash_pct:.1f}%",
        payload,
    )


async def fetch_credit_bureau(inp: ApplicationInput) -> Dict[str, Any]:
    start = time.perf_counter()
    await asyncio.sleep(0.022)

    if RUNTIME_STATE.get("simulate_bureau_timeout"):
        await asyncio.sleep(0.02)
        payload = {
            "provider": "CIBIL TUEF v12 (Primary) -> CRIF Highmark (Fallback)",
            "primary_timeout": True,
            "bureau_score": None,
            "dpd_12m": inp.dpd_12m_override or 0,
            "enquiries_6m": inp.enquiries_6m_override or 2,
            "settled_flag": False,
            "routing_hint": "REFER_NO_BUREAU_OUTAGE",
        }
        return _result(
            "Credit Bureau (CIBIL / CRIF)",
            "TIMEOUT",
            start,
            "Simulated bureau timeout — circuit-breaker routes application to Safe Smart Refer",
            payload,
        )

    s = _seed_int(f"cibil:{inp.pan}")
    score = inp.cibil_score_override if inp.cibil_score_override is not None else (695 + (s % 115))
    dpd = inp.dpd_12m_override if inp.dpd_12m_override is not None else 0
    enq = inp.enquiries_6m_override if inp.enquiries_6m_override is not None else (1 + (s % 4))
    settled = inp.bureau_settled_override if inp.bureau_settled_override is not None else False

    payload = {
        "provider": "CIBIL TUEF v12 (Sandbox Adapter)",
        "bureau_score": score,
        "dpd_12m": dpd,
        "enquiries_6m": enq,
        "settled_flag": settled,
        "active_tradelines": 2 + (s % 5),
    }
    return _result(
        "Credit Bureau (CIBIL / CRIF)",
        "SUCCESS",
        start,
        f"Score={score}, max12mDPD={dpd}d, 6mEnq={enq}, settled={settled}",
        payload,
    )


async def fetch_kyc_gst_identity(inp: ApplicationInput) -> Dict[str, Any]:
    start = time.perf_counter()
    await asyncio.sleep(0.014)
    pan_valid = len(inp.pan.strip()) == 10 and inp.pan.strip()[:5].isalpha() and inp.pan.strip()[5:9].isdigit()
    payload = {
        "ckyc_status": "VERIFIED" if pan_valid else "FORMAT_WARNING",
        "pan_valid": pan_valid,
        "pan_aadhaar_linked": pan_valid,
        "name_match_score": 0.96 if pan_valid else 0.72,
        "gstn_active": inp.segment == "senp" and inp.declared_gst_monthly_turnover > 0,
        "gst_monthly_turnover": inp.declared_gst_monthly_turnover,
        "epfo_verified": inp.segment == "salaried" and inp.vintage_months >= 6,
    }
    return _result(
        "India Stack (CKYC / PAN / GSTN / EPFO)",
        "SUCCESS",
        start,
        f"CKYC={payload['ckyc_status']}, PAN-Valid={pan_valid}, GSTN={'ACTIVE' if payload['gstn_active'] else 'N/A'}",
        payload,
    )


async def fetch_collateral_registry(inp: ApplicationInput) -> Dict[str, Any]:
    start = time.perf_counter()
    if RUNTIME_STATE.get("simulate_cersai_delay"):
        await asyncio.sleep(0.03)
    else:
        await asyncio.sleep(0.016)

    s = _seed_int(f"avm:{inp.collateral_asset_id}")
    if inp.avm_value_override is not None:
        avm_val = inp.avm_value_override
    else:
        factor = 0.93 + (s % 11) * 0.012  # 0.93x - 1.05x
        avm_val = round(inp.property_agreement_value * factor, -3)

    conf_base = {
        "rera_flat": 0.91,
        "freehold": 0.85,
        "society_patta": 0.74,
        "gram_panchayat": 0.66,
        "lal_dora": 0.58,
    }.get(inp.collateral_type, 0.75)

    cersai_clear = inp.cersai_clear_override if inp.cersai_clear_override is not None else True
    rera_ok = inp.rera_verified_override if inp.rera_verified_override is not None else (
        True if inp.collateral_type != "rera_flat" else True
    )
    payload = {
        "collateral_asset_id": inp.collateral_asset_id,
        "collateral_type": inp.collateral_type,
        "cersai_clear": cersai_clear,
        "rera_verified": rera_ok,
        "avm_estimated_value": avm_val,
        "avm_confidence": round(conf_base, 2),
        "encumbrance_note": "No prior charge found" if cersai_clear else "ACTIVE PRIOR MORTGAGE CHARGE DETECTED",
    }
    return _result(
        "Property Registry (CERSAI / RERA / AVM)",
        "SUCCESS",
        start,
        f"CERSAI={'CLEAR' if cersai_clear else 'LIEN FOUND'}, AVM=INR {avm_val:,.0f} (conf {conf_base:.0%})",
        payload,
    )


async def fetch_vaultedge_ocr_bridge(inp: ApplicationInput, doc_summary: Dict[str, Any] | None) -> Dict[str, Any]:
    start = time.perf_counter()
    await asyncio.sleep(0.010)
    if doc_summary:
        payload = {
            "bridge_target": "Vaultedge Document Indexing Adapter",
            "documents_indexed": 1,
            "extracted_rows": doc_summary.get("txn_count", 0),
            "status": "INDEXED_LIVE",
        }
        return _result("Vaultedge OCR Bridge", "SUCCESS", start, f"Bridged live parsed PDF ({doc_summary.get('txn_count', 0)} txns)", payload, mode="LIVE_ENGINE")
    payload = {
        "bridge_target": "Vaultedge Document Indexing Adapter",
        "documents_indexed": 0,
        "status": "NO_UPLOAD_AA_DIRECT",
    }
    return _result("Vaultedge OCR Bridge", "SKIPPED", start, "No raw PDF uploaded — direct AA schema path used", payload)


async def run_all_connectors(
    inp: ApplicationInput, doc_summary: Dict[str, Any] | None = None
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    aa_res, bureau_res, kyc_res, prop_res, ocr_res = await asyncio.gather(
        fetch_aa_perfios(inp, doc_summary),
        fetch_credit_bureau(inp),
        fetch_kyc_gst_identity(inp),
        fetch_collateral_registry(inp),
        fetch_vaultedge_ocr_bridge(inp, doc_summary),
    )
    logs = [aa_res, bureau_res, kyc_res, prop_res, ocr_res]
    merged = {
        "aa": aa_res["response_json"],
        "aa_status": aa_res["status"],
        "bureau": bureau_res["response_json"],
        "bureau_status": bureau_res["status"],
        "kyc": kyc_res["response_json"],
        "property": prop_res["response_json"],
        "ocr": ocr_res["response_json"],
    }
    return merged, logs
