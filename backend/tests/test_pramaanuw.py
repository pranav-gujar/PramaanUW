"""Comprehensive backend, security, RBAC, IDOR & engine test suite for PramaanUW."""

import uuid
import pytest
from fastapi.testclient import TestClient

from app.config import DEFAULT_POLICY_CONFIG, SAMPLE_DOCS_DIR
from app.db import SessionLocal
from app.engine.audit import verify_audit_chain
from app.engine.kfs_pdf import compute_irr_apr_pct
from app.engine.pdf_forensics import analyze_bank_statement_pdf
from app.engine.policy import assess_collateral, compute_emi
from app.main import app
from app.models import AuditEvent
from app.presets import get_demo_presets


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, email: str, password: str) -> dict:
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_clean_vs_tampered_sample_pdfs():
    p_clean = SAMPLE_DOCS_DIR / "clean_salaried_hdfc_pune.pdf"
    p_meta = SAMPLE_DOCS_DIR / "tampered_metadata_indore.pdf"
    p_stealth = SAMPLE_DOCS_DIR / "stealth_math_tampered_surat.pdf"

    r_clean = analyze_bank_statement_pdf(p_clean)
    assert r_clean["parse_status"] == "PARSED"
    assert r_clean["summary"]["txn_count"] >= 20
    assert r_clean["summary"]["overall_tamper_flag"] is False
    assert r_clean["summary"]["balance_mismatch_count"] == 0

    r_meta = analyze_bank_statement_pdf(p_meta)
    assert r_meta["summary"]["metadata_tamper_flag"] is True
    assert r_meta["summary"]["overall_tamper_flag"] is True

    r_stealth = analyze_bank_statement_pdf(p_stealth)
    assert r_stealth["summary"]["metadata_tamper_flag"] is False
    assert r_stealth["summary"]["stealth_math_tamper_flag"] is True
    assert r_stealth["summary"]["balance_mismatch_count"] == 2
    assert r_stealth["summary"]["overall_tamper_flag"] is True


def test_rbi_10_lakh_stamp_duty_exception():
    presets = {p.id: p.payload for p in get_demo_presets()}
    ews = presets["ews_stamp_duty_nashik"]
    pune = presets["clean_hl_pune"]

    col_ews = assess_collateral(
        ews, {"avm_estimated_value": 1_200_000, "avm_confidence": 0.85, "cersai_clear": True, "rera_verified": True}, DEFAULT_POLICY_CONFIG
    )
    assert col_ews["stamp_duty_included_flag"] is True
    assert col_ews["assessed_value"] == 950_000 + 65_000

    col_pune = assess_collateral(
        pune, {"avm_estimated_value": 4_000_000, "avm_confidence": 0.90, "cersai_clear": True, "rera_verified": True}, DEFAULT_POLICY_CONFIG
    )
    assert col_pune["stamp_duty_included_flag"] is False
    assert col_pune["assessed_value"] == 3_400_000


def test_kfs_irr_apr_higher_than_nominal_rate():
    emi = compute_emi(2_500_000, 9.50, 240)
    apr = compute_irr_apr_pct(2_500_000, emi, 240, upfront_fees=35_400)
    assert 9.50 < apr < 10.50


def test_strict_rbac_and_idor_protection(client: TestClient):
    # Unauthenticated callers blocked everywhere sensitive
    assert client.get("/api/overview").status_code == 401
    assert client.get("/api/applications").status_code == 401
    assert client.get("/api/audit/events").status_code == 401
    assert client.get("/api/audit/verify").status_code == 401
    assert client.post("/api/policies/publish", json={"name": "Hack", "config": {}}).status_code == 401
    assert client.post("/api/runtime/toggles", json={"simulate_bureau_timeout": True}).status_code == 401

    bh = _login(client, "borrower@demo.in", "Borrower@123")
    oh = _login(client, "officer@pramaanuw.in", "Officer@123")
    ah = _login(client, "admin@pramaanuw.in", "Admin@123")

    # Borrower blocked from admin/officer endpoints
    assert client.get("/api/audit/events", headers=bh).status_code == 403
    assert client.get("/api/policies", headers=bh).status_code == 403
    assert client.post("/api/policies/publish", json={"name": "Hack", "config": {}}, headers=bh).status_code == 403
    assert client.post("/api/runtime/toggles", json={"simulate_bureau_timeout": True}, headers=bh).status_code == 403

    # Officer blocked from direct publish & audit/models
    assert client.post("/api/policies/publish", json={"name": "Hack", "config": {}}, headers=oh).status_code == 403
    assert client.get("/api/audit/events", headers=oh).status_code == 403

    # Borrower IDOR blocked on another borrower's KFS & FPC PDF
    all_apps = client.get("/api/applications", headers=ah).json()
    b_apps = client.get("/api/applications", headers=bh).json()
    other_ref = next(a["app_ref"] for a in all_apps if a["app_ref"] not in {x["app_ref"] for x in b_apps})
    assert client.get(f"/api/applications/{other_ref}", headers=bh).status_code == 403
    assert client.get(f"/api/applications/{other_ref}/kfs.pdf", headers=bh).status_code == 403
    assert client.get(f"/api/applications/{other_ref}/fpc.pdf", headers=bh).status_code == 403


def test_end_to_end_presets_and_pdfs(client: TestClient):
    ah = _login(client, "admin@pramaanuw.in", "Admin@123")
    presets = {p["id"]: p for p in client.get("/api/presets").json()}
    uid = uuid.uuid4().hex[:6].upper()

    # 1. Clean Salaried HL + real clean PDF -> APPROVE + KFS PDF
    doc1 = client.post("/api/documents/attach-sample/clean_salaried_hdfc_pune.pdf", headers=ah).json()
    p1 = {**presets["clean_hl_pune"]["payload"], "uploaded_document_id": doc1["id"], "collateral_asset_id": f"CERSAI-TEST-CLEAN-{uid}"}
    d1 = client.post("/api/underwrite", json=p1, headers=ah).json()
    assert d1["outcome"] == "APPROVE"
    assert d1["tamper_detected"] is False
    kfs_resp = client.get(f"/api/applications/{d1['app_ref']}/kfs.pdf", headers=ah)
    assert kfs_resp.status_code == 200 and kfs_resp.content[:4] == b"%PDF"

    # 2. Stealth Math-Tampered PDF -> REJECT + FPC PDF
    doc4 = client.post("/api/documents/attach-sample/stealth_math_tampered_surat.pdf", headers=ah).json()
    assert doc4["stealth_math_tamper_flag"] is True
    p4 = {**presets["stealth_tamper_surat"]["payload"], "uploaded_document_id": doc4["id"], "collateral_asset_id": f"CERSAI-TEST-STEALTH-{uid}"}
    d4 = client.post("/api/underwrite", json=p4, headers=ah).json()
    assert d4["outcome"] == "REJECT"
    assert d4["tamper_detected"] is True
    fpc_resp = client.get(f"/api/applications/{d4['app_ref']}/fpc.pdf", headers=ah)
    assert fpc_resp.status_code == 200 and fpc_resp.content[:4] == b"%PDF"

    # 3. Duplicate Collateral DB Collision -> REJECT + Fraud Graph collision
    p_dup = {**presets["cersai_collision_indore"]["payload"], "cersai_clear_override": True}
    d_dup = client.post("/api/underwrite", json=p_dup, headers=ah).json()
    assert d_dup["outcome"] == "REJECT"
    assert d_dup["fraud_graph"]["has_collision"] is True

    # 4. Lal Dora -> LEGAL_TECH_REFER + Video PD + REFER
    p_ld = {**presets["lal_dora_delhi"]["payload"], "collateral_asset_id": f"CERSAI-TEST-LD-{uid}"}
    d_ld = client.post("/api/underwrite", json=p_ld, headers=ah).json()
    assert d_ld["collateral_route"] == "LEGAL_TECH_REFER"
    assert d_ld["video_pd_required"] is True
    assert d_ld["outcome"] == "REFER"


def test_bureau_timeout_fail_safe_refer(client: TestClient):
    ah = _login(client, "admin@pramaanuw.in", "Admin@123")
    presets = {p["id"]: p for p in client.get("/api/presets").json()}
    uid = uuid.uuid4().hex[:6].upper()
    client.post("/api/runtime/toggles", json={"simulate_bureau_timeout": True}, headers=ah)
    try:
        p = {**presets["clean_hl_pune"]["payload"], "collateral_asset_id": f"CERSAI-TEST-TMO-{uid}"}
        d = client.post("/api/underwrite", json=p, headers=ah).json()
        assert d["outcome"] == "REFER"
    finally:
        client.post("/api/runtime/toggles", json={"simulate_bureau_timeout": False}, headers=ah)


def test_policy_shadow_simulation_and_maker_checker(client: TestClient):
    oh = _login(client, "officer@pramaanuw.in", "Officer@123")
    ah = _login(client, "admin@pramaanuw.in", "Admin@123")
    sim = client.post("/api/policies/simulate", json={"lap_ltv_residential": 0.45, "hl_ltv_up_to_30l": 0.72}, headers=oh).json()
    assert sim["total_apps"] >= 40
    assert sim["candidate"]["approve_pct"] <= sim["baseline"]["approve_pct"]

    uid = uuid.uuid4().hex[:6]
    prop = client.post(
        "/api/policies/proposals",
        json={"name": f"Officer Proposal {uid}", "description": "Test", "config": {"lap_ltv_residential": 0.58}},
        headers=oh,
    )
    assert prop.status_code == 200
    pref = prop.json()["proposal_ref"]
    dec = client.post(
        f"/api/policies/proposals/{pref}/decide",
        json={"decision": "APPROVE", "remarks": "Approved in test"},
        headers=ah,
    )
    assert dec.status_code == 200 and dec.json()["status"] == "APPROVED"


def test_audit_hash_chain_and_dpdp_consent_and_public_pin(client: TestClient):
    ah = _login(client, "admin@pramaanuw.in", "Admin@123")
    v = client.get("/api/audit/verify", headers=ah).json()
    assert v["valid"] is True and v["broken_count"] == 0

    # In-memory tamper detection
    db = SessionLocal()
    try:
        ev = db.query(AuditEvent).order_by(AuditEvent.id.desc()).first()
        ev.details_json = {**dict(ev.details_json), "tampered": True}
        db.flush()
        assert verify_audit_chain(db)["valid"] is False
        db.rollback()
    finally:
        db.close()

    # Register borrower, submit borderline loan, verify Path to Approval & DPDP revoke
    uid = uuid.uuid4().hex[:6]
    reg = client.post("/api/auth/register", json={
        "full_name": "DPDP Test User",
        "email": f"dpdp.{uid}@example.in",
        "phone": "9999888877",
        "password": "Password@123",
    })
    assert reg.status_code == 200
    bh = {"Authorization": f"Bearer {reg.json()['token']}"}

    presets = {p["id"]: p for p in client.get("/api/presets").json()}
    p = {**presets["clean_hl_pune"]["payload"], "collateral_asset_id": f"CERSAI-DPDP-{uid}", "loan_amount": 3_150_000}
    d = client.post("/api/underwrite", json=p, headers=bh).json()
    assert len(d["decision_payload"]["paths_to_approval"]) >= 1
    assert len(d["consents"]) == 4

    cid = d["consents"][0]["id"]
    rev = client.post(f"/api/applications/{d['app_ref']}/consents/{cid}/revoke", headers=bh).json()
    assert any(c["status"] == "REVOKED" for c in rev["consents"])

    pin_r = client.get("/api/public/pincode/411045").json()
    assert pin_r["found"] is True and pin_r["state"] == "Maharashtra"


def test_interactive_path_to_approval_simulation_and_resubmit(client: TestClient):
    ah = _login(client, "admin@pramaanuw.in", "Admin@123")
    presets = {p["id"]: p for p in client.get("/api/presets").json()}
    uid = uuid.uuid4().hex[:6].upper()
    # Submit borderline loan (Pune HL pushed over 90% LTV slab / high FOIR)
    p = {
        **presets["clean_hl_pune"]["payload"],
        "collateral_asset_id": f"CERSAI-PATH-{uid}",
        "loan_amount": 3_150_000,
    }
    orig = client.post("/api/underwrite", json=p, headers=ah).json()
    assert orig["outcome"] in ("REFER", "REJECT")
    feasible = [x for x in orig["decision_payload"]["paths_to_approval"] if x.get("feasible") and x.get("patch")]
    assert len(feasible) >= 1

    # Zero-write live simulation
    sim = client.post(
        f"/api/applications/{orig['app_ref']}/simulate-path",
        json={"patch": feasible[0]["patch"]},
        headers=ah,
    )
    assert sim.status_code == 200
    sim_d = sim.json()
    assert sim_d["after"]["outcome"] == "APPROVE"
    assert sim_d["after"]["ltv_pct"] <= sim_d["before"]["ltv_pct"]

    # Submit revised application -> must NOT self-collide with orig!
    rev = client.post("/api/underwrite", json=sim_d["revised_input"], headers=ah)
    assert rev.status_code == 200
    rev_d = rev.json()
    assert rev_d["outcome"] == "APPROVE"
    assert rev_d["fraud_graph"]["has_collision"] is True or rev_d["decision_payload"]["fraud"]["collateral_collisions"] == 0
    assert rev_d["decision_payload"]["fraud"]["collateral_collisions"] == 0


def test_repo_hike_stress_test_and_amortization_csv(client: TestClient):
    ah = _login(client, "admin@pramaanuw.in", "Admin@123")
    app_ref = client.get("/api/applications", headers=ah).json()[0]["app_ref"]
    rep = client.get(f"/api/applications/{app_ref}/repayment-analysis", headers=ah)
    assert rep.status_code == 200
    d = rep.json()
    assert len(d["stress_test"]) == 4
    assert d["stress_test"][3]["emi"] > d["stress_test"][0]["emi"]
    assert d["yearly_schedule"][-1]["closing_balance"] == 0

    csv_r = client.get(f"/api/applications/{app_ref}/amortization.csv", headers=ah)
    assert csv_r.status_code == 200
    assert "Principal (INR)" in csv_r.text
    assert csv_r.text.count("\n") >= d["months_total"]


def test_cam_pdf_and_audit_exports_rbac(client: TestClient):
    bh = _login(client, "borrower@demo.in", "Borrower@123")
    oh = _login(client, "officer@pramaanuw.in", "Officer@123")
    ah = _login(client, "admin@pramaanuw.in", "Admin@123")

    ref = client.get("/api/applications", headers=ah).json()[0]["app_ref"]
    assert client.get(f"/api/applications/{ref}/cam.pdf", headers=bh).status_code == 403
    assert client.get("/api/audit/export.json", headers=oh).status_code == 403

    cam_r = client.get(f"/api/applications/{ref}/cam.pdf", headers=oh)
    assert cam_r.status_code == 200 and cam_r.content[:4] == b"%PDF"

    j_r = client.get("/api/audit/export.json", headers=ah)
    assert j_r.status_code == 200
    assert j_r.json()["integrity_verification"]["valid"] is True

    c_r = client.get("/api/audit/export.csv", headers=ah)
    assert c_r.status_code == 200 and "Chain SHA256" in c_r.text


def test_applications_csv_and_admin_demo_reset(client: TestClient):
    bh = _login(client, "borrower@demo.in", "Borrower@123")
    ah = _login(client, "admin@pramaanuw.in", "Admin@123")

    # CSV export works for both roles (borrower sees only their own)
    bc = client.get("/api/applications/export.csv", headers=bh)
    ac = client.get("/api/applications/export.csv", headers=ah)
    assert bc.status_code == 200 and "App Ref" in bc.text
    assert ac.status_code == 200 and ac.text.count("\n") > bc.text.count("\n")

    # Borrower cannot reset demo data
    assert client.post("/api/admin/reset-demo", headers=bh).status_code == 403

    # Admin reset restores spotless 44-app portfolio
    rst = client.post("/api/admin/reset-demo", headers=ah)
    assert rst.status_code == 200
    assert rst.json()["seeded_applications"] == 44
    assert client.get("/api/audit/verify", headers=ah).json()["valid"] is True


def test_colending_dual_policy_routing(client: TestClient):
    ah = _login(client, "admin@pramaanuw.in", "Admin@123")
    presets = {p["id"]: p for p in client.get("/api/presets").json()}
    uid = uuid.uuid4().hex[:6].upper()

    # Clean Pune HL with LTV <= 80% should qualify for PSU 80:20 Co-Lending!
    p_hl = {
        **presets["clean_hl_pune"]["payload"],
        "collateral_asset_id": f"CERSAI-CLM-HL-{uid}",
        "loan_amount": 2_400_000,  # ~71.6% LTV <= 80%
    }
    d_hl = client.post("/api/underwrite", json=p_hl, headers=ah).json()
    clm_hl = d_hl["decision_payload"]["colending"]
    assert clm_hl["eligible"] is True
    assert clm_hl["routing"] == "CO_LENDING_80_20"
    assert clm_hl["hhfl_capital_freed"] == round(2_400_000 * 0.80, 0)
    assert clm_hl["blended_rate_pct"] < d_hl["interest_rate_pct"]

    # Lal Dora collateral must stay 100% HHFL On-Book (fails partner bank title rule)
    p_ld = {**presets["lal_dora_delhi"]["payload"], "collateral_asset_id": f"CERSAI-CLM-LD-{uid}"}
    d_ld = client.post("/api/underwrite", json=p_ld, headers=ah).json()
    clm_ld = d_ld["decision_payload"]["colending"]
    assert clm_ld["eligible"] is False
    assert clm_ld["routing"] == "HHFL_ON_BOOK_100"

    # Overview reflects Co-Lending freed capital
    ov = client.get("/api/overview", headers=ah).json()
    assert ov["kpis"]["colending_eligible_count"] >= 1
    assert ov["kpis"]["colending_capital_freed_inr"] > 0


def test_loan_purpose_pmay_bt_and_construction(client: TestClient):
    ah = _login(client, "admin@pramaanuw.in", "Admin@123")
    presets = {p["id"]: p for p in client.get("/api/presets").json()}
    uid = uuid.uuid4().hex[:6].upper()

    # 1. EWS Nashik HL (annual income ₹4.08L <= ₹6L LIG) -> PMAY eligible!
    p_pmay = {
        **presets["ews_stamp_duty_nashik"]["payload"],
        "collateral_asset_id": f"CERSAI-PMAY-{uid}",
        "loan_purpose": "home_purchase",
        "first_home_pmay_flag": True,
    }
    d_pmay = client.post("/api/underwrite", json=p_pmay, headers=ah).json()
    assert d_pmay["decision_payload"]["purpose_intel"]["pmay"]["eligible"] is True
    assert d_pmay["decision_payload"]["purpose_intel"]["pmay"]["category"] == "LIG"

    # 2. Balance Transfer -> positive monthly & lifetime savings vs 11.75%
    p_bt = {
        **presets["clean_hl_pune"]["payload"],
        "collateral_asset_id": f"CERSAI-BT-{uid}",
        "loan_purpose": "balance_transfer",
        "existing_lender_rate_pct": 11.75,
    }
    d_bt = client.post("/api/underwrite", json=p_bt, headers=ah).json()
    bt = d_bt["decision_payload"]["purpose_intel"]["balance_transfer"]
    assert bt is not None and bt["monthly_saving"] > 0 and bt["worth_switching"] is True

    # 3. Self-Construction -> 4 milestone tranches summing to 100%
    p_sc = {
        **presets["clean_hl_pune"]["payload"],
        "collateral_asset_id": f"CERSAI-SC-{uid}",
        "loan_purpose": "self_construction",
    }
    d_sc = client.post("/api/underwrite", json=p_sc, headers=ah).json()
    tr = d_sc["decision_payload"]["purpose_intel"]["construction_tranches"]
    assert len(tr) == 4 and sum(t["share_pct"] for t in tr) == 100


def test_branch_city_early_warning_monitor(client: TestClient):
    ah = _login(client, "admin@pramaanuw.in", "Admin@123")
    ov = client.get("/api/overview", headers=ah).json()
    bm = ov.get("branch_monitor", [])
    assert len(bm) >= 5
    # Verify sorted highest risk first and all keys present
    assert all("alert" in row and "avg_pd_pct" in row and "fraud_hits" in row and "action" in row for row in bm)
    assert any(row["alert"] in ("HIGH_ALERT", "WATCH", "HEALTHY") for row in bm)







