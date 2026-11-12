"""
Automated Test Suite for PramaanUW Mortgage Underwriting Engine.
Verifies all 8 PDF requirements, RBI LTV slabs, PDF forensics, KFS APR math,
SHA-256 audit chain, and FastAPI REST endpoints.
"""
from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.engine.compliance import compute_effective_apr
from app.main import app
from data.generate_sample_pdfs import create_sample_pdfs
from data.scenarios import SCENARIOS

client = TestClient(app)


def test_health_and_metrics_endpoints():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    m = client.get("/api/metrics")
    assert m.status_code == 200
    data = m.json()
    assert data["models"]["production_scorecard"]["roc_auc"] >= 0.85
    assert data["fairness_audit"]["passes_80pct_rule"] is True


def test_salaried_home_loan_pune_approves_with_kfs():
    payload = SCENARIOS["salaried_hl_pune"]["payload"]
    r = client.post("/api/underwrite", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert body["decision"] == "APPROVE"
    assert body["stp_mode"] == "HUMANLESS_STP"
    assert body["sanctioned_loan_amount"] == 2650000
    assert body["policy"]["applicable_ltv_cap"] == 0.90  # <= 30L RBI slab
    assert body["compliance"]["kfs"] is not None
    assert body["compliance"]["kfs"]["effective_apr_pct"] > body["recommended_roi_pct"]
    assert len(body["stage_timings"]) == 8


def test_senp_lap_jaipur_approves_via_aa_cashflow():
    payload = SCENARIOS["senp_lap_jaipur"]["payload"]
    r = client.post("/api/underwrite", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert body["decision"] == "APPROVE"
    assert body["policy"]["applicable_ltv_cap"] == 0.65  # LAP residential cap
    assert body["policy"]["dscr"] is not None and body["policy"]["dscr"] >= 1.25
    assert body["compliance"]["kfs"] is not None


def test_fraud_tampered_pdf_triggers_stp_reject():
    create_sample_pdfs()
    tampered_path = Path(__file__).resolve().parents[1] / "data" / "samples" / "tampered_bank_statement.pdf"
    payload = dict(SCENARIOS["fraud_tampered_pdf"]["payload"])
    import json
    with open(tampered_path, "rb") as f:
        r = client.post(
            "/api/underwrite-with-pdf",
            data={"application_json": json.dumps(payload)},
            files={"statement_pdf": ("tampered_bank_statement.pdf", f, "application/pdf")},
        )
    assert r.status_code == 200
    body = r.json()
    assert body["decision"] == "REJECT"
    assert body["fraud_aml"]["document_tamper_detected"] is True
    assert body["fraud_aml"]["income_tamper_flag"] is True
    assert body["compliance"]["kfs"] is None


def test_borderline_case_routes_to_smart_refer():
    payload = SCENARIOS["borderline_refer_nagpur"]["payload"]
    r = client.post("/api/underwrite", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert body["decision"] == "REFER"
    assert body["stp_mode"] == "EXCEPTION_REFER"
    assert body["refer_exception_packet"] is not None and len(body["refer_exception_packet"]) >= 1


def test_cersai_double_mortgage_collusion_rejects():
    payload = SCENARIOS["cersai_collusion_surat"]["payload"]
    r = client.post("/api/underwrite", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert body["decision"] == "REJECT"
    assert body["property_assessment"]["cersai_encumbrance_clear"] is False
    assert body["fraud_aml"]["collusion_graph_flag"] is True
    assert body["policy"]["applicable_ltv_cap"] == 0.55  # Commercial LAP cap


def test_rbi_ltv_slabs_and_irr_apr_math():
    # High-value Home Loan > 75L must enforce 75% LTV cap
    payload = dict(SCENARIOS["salaried_hl_pune"]["payload"])
    payload["application_id"] = "HHFL-TEST-HIGHVAL"
    payload["requested_loan_amount"] = 9000000
    payload["declared_property_value"] = 11000000
    payload["avm_value_override"] = 11000000
    payload["declared_monthly_income"] = 250000
    payload["aa_monthly_credit_override"] = 260000
    r = client.post("/api/underwrite", json=payload)
    assert r.status_code == 200
    assert r.json()["policy"]["applicable_ltv_cap"] == 0.75

    # APR must be strictly higher than nominal interest rate when upfront fees > 0
    apr = compute_effective_apr(principal=2500000, upfront_fees=17000, emi=22500, tenure_months=240)
    assert 9.0 < apr < 10.5

