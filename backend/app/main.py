"""PramaanUW FastAPI Application — Mortgage Underwriting Portal for Hero Housing Finance."""

import shutil
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
import csv
import io
from sqlalchemy.orm import Session

from app.config import (
    BASE_DIR,
    HHFL_BENCHMARKS,
    RUNTIME_STATE,
    SAMPLE_DOCS_DIR,
    UPLOAD_DIR,
)
from app.connectors.public_india import lookup_ifsc, lookup_pincode
from app.db import Base, SessionLocal, engine, get_db
from app.engine.audit import append_audit_event, verify_audit_chain
from app.engine.auth import (
    _extract_token,
    create_session,
    get_optional_user,
    hash_password,
    require_roles,
    require_user,
    revoke_session,
    serialize_user,
    verify_password,
)
from app.engine.cam_pdf import generate_cam_pdf
from app.engine.colending import evaluate_colending
from app.engine.fraud_aml import run_fraud_aml_checks
from app.engine.fraud_graph import build_fraud_graph
from app.engine.kfs_pdf import build_kfs_data, generate_fpc_notice_pdf, generate_kfs_pdf
from app.engine.loan_purpose import evaluate_loan_purpose_intelligence
from app.engine.orchestrator import execute_underwriting
from app.engine.pdf_forensics import analyze_bank_statement_pdf
from app.engine.policy import assess_collateral, evaluate_policy_rules, evaluate_video_pd_gate
from app.engine.repayment import build_full_amortization, build_repo_stress_test
from app.engine.risk import load_model_metrics, score_application
from app.engine.simulator import run_shadow_simulation
from app.models import (
    Application,
    AuditEvent,
    BankTransaction,
    ConnectorLog,
    ConsentRecord,
    Document,
    PolicyProposal,
    PolicyVersion,
    ReviewAction,
    User,
)
from app.presets import get_demo_presets
from app.schemas import (
    ApplicationInput,
    LoginInput,
    PolicyUpdateInput,
    ProposalDecisionInput,
    RegisterInput,
    ReviewActionInput,
    RuntimeToggleInput,
)
from app.seed import seed_database_if_empty


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    load_model_metrics()
    db = SessionLocal()
    try:
        await seed_database_if_empty(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="PramaanUW — Mortgage Underwriting Portal",
    description="Automated Home Loan & LAP underwriting with RBAC, DPDP consent tracking, counterfactual approval paths, and audit governance.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _serialize_app_summary(a: Application) -> Dict[str, Any]:
    return {
        "id": a.id,
        "app_ref": a.app_ref,
        "owner_user_id": a.owner_user_id,
        "created_at": a.created_at.isoformat() if a.created_at else "",
        "outcome": a.outcome,
        "routing_mode": a.routing_mode,
        "is_seeded": a.is_seeded,
        "applicant_name": a.applicant_name,
        "city": a.city,
        "city_tier": a.city_tier,
        "segment": a.segment,
        "product_type": a.product_type,
        "loan_amount": a.loan_amount,
        "tenure_months": a.tenure_months,
        "collateral_type": a.collateral_type,
        "collateral_route": a.collateral_route,
        "scorecard_score": a.scorecard_score,
        "pd_scorecard": a.pd_scorecard,
        "risk_band": a.risk_band,
        "interest_rate_pct": a.interest_rate_pct,
        "apr_pct": a.apr_pct,
        "effective_ltv": a.effective_ltv,
        "effective_foir": a.effective_foir,
        "dscr": a.dscr,
        "video_pd_required": a.video_pd_required,
        "fraud_score": a.fraud_score,
        "tamper_detected": a.tamper_detected,
        "stamp_duty_included_flag": a.stamp_duty_included_flag,
        "total_latency_ms": a.total_latency_ms,
        "policy_version_tag": a.policy_version_tag,
    }


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "PramaanUW", "runtime_state": RUNTIME_STATE}


# ---------- Authentication & Registration (Real SQLite + PBKDF2) ----------
@app.post("/api/auth/register")
def register(body: RegisterInput, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="An account with this email already exists.")
    salt, pw_hash = hash_password(body.password)
    u = User(
        email=email,
        full_name=body.full_name.strip(),
        phone=body.phone.strip(),
        role="borrower",  # Self-registration always assigns borrower role
        password_salt=salt,
        password_hash=pw_hash,
    )
    db.add(u)
    db.flush()
    append_audit_event(
        db=db,
        event_type="USER_REGISTERED",
        actor=email,
        details={"full_name": u.full_name, "role": "borrower"},
    )
    db.commit()
    db.refresh(u)
    token = create_session(db, u)
    return {"token": token, "user": serialize_user(u)}


@app.post("/api/auth/login")
def login(body: LoginInput, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    u = db.query(User).filter(User.email == email).first()
    if not u or not verify_password(body.password, u.password_salt, u.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_session(db, u)
    return {"token": token, "user": serialize_user(u)}


@app.get("/api/auth/me")
def me(user: User = Depends(require_user)):
    return {"user": serialize_user(user)}


@app.post("/api/auth/logout")
def logout(authorization: Optional[str] = Header(None), db: Session = Depends(get_db)):
    tok = _extract_token(authorization)
    if tok:
        revoke_session(db, tok)
    return {"status": "signed_out"}


# ---------- Live Free Public Indian APIs (PIN Code & IFSC) ----------
@app.get("/api/public/pincode/{pincode}")
async def api_lookup_pincode(pincode: str):
    return await lookup_pincode(pincode)


@app.get("/api/public/ifsc/{ifsc}")
async def api_lookup_ifsc(ifsc: str):
    return await lookup_ifsc(ifsc)


# ---------- Overview / Dashboard ----------
@app.get("/api/overview")
def get_overview(user: User = Depends(require_user), db: Session = Depends(get_db)):
    q = db.query(Application)
    if user.role == "borrower":
        q = q.filter(Application.owner_user_id == user.id)
    apps: List[Application] = q.order_by(Application.id.desc()).all()
    n = len(apps)
    cnt_a = sum(1 for a in apps if a.outcome == "APPROVE")
    cnt_r = sum(1 for a in apps if a.outcome == "REFER")
    cnt_x = sum(1 for a in apps if a.outcome == "REJECT")
    cnt_vpd_skip = sum(1 for a in apps if not a.video_pd_required)
    cnt_tamper = sum(1 for a in apps if a.tamper_detected)
    avg_lat = round(sum(a.total_latency_ms for a in apps) / n, 1) if n else 0.0
    avg_ticket = round(sum(a.loan_amount for a in apps) / n, 0) if n else 0.0
    senp_pct = round(sum(1 for a in apps if a.segment == "senp") / n * 100, 1) if n else 0.0
    lap_pct = round(sum(1 for a in apps if a.product_type == "LAP") / n * 100, 1) if n else 0.0
    app_pds = [a.pd_scorecard for a in apps if a.outcome == "APPROVE"]
    avg_approved_pd = round(sum(app_pds) / len(app_pds) * 100, 2) if app_pds else 0.0

    col_counts: Dict[str, int] = {}
    for a in apps:
        col_counts[a.collateral_type] = col_counts.get(a.collateral_type, 0) + 1

    band_counts = {b: 0 for b in ("A", "B", "C", "D", "E")}
    clm_count = 0
    clm_capital_freed = 0.0
    city_map: Dict[str, Dict[str, Any]] = {}
    for a in apps:
        if a.risk_band in band_counts:
            band_counts[a.risk_band] += 1
        cl = (a.decision_payload or {}).get("colending") or evaluate_colending(
            a.product_type, a.property_use or "residential", a.loan_amount, a.tenure_months,
            a.effective_ltv, a.effective_foir, a.cibil_score, a.dpd_12m, a.pd_scorecard,
            a.collateral_type, a.cersai_clear, a.tamper_detected, a.interest_rate_pct, a.outcome,
        )
        if cl.get("eligible"):
            clm_count += 1
            clm_capital_freed += float(cl.get("hhfl_capital_freed", 0.0))

        cm = city_map.setdefault(a.city, {
            "city": a.city,
            "city_tier": a.city_tier,
            "count": 0,
            "approved": 0,
            "referred": 0,
            "rejected": 0,
            "exposure_inr": 0.0,
            "pd_sum": 0.0,
            "fraud_hits": 0,
        })
        cm["count"] += 1
        if a.outcome == "APPROVE":
            cm["approved"] += 1
        elif a.outcome == "REFER":
            cm["referred"] += 1
        else:
            cm["rejected"] += 1
        cm["exposure_inr"] += a.loan_amount
        cm["pd_sum"] += a.pd_scorecard
        if a.tamper_detected or (not a.cersai_clear) or a.fraud_score >= 30:
            cm["fraud_hits"] += 1

    branch_monitor = []
    for cm in city_map.values():
        cnt = max(1, cm["count"])
        avg_pd = round((cm["pd_sum"] / cnt) * 100.0, 2)
        app_rate = round((cm["approved"] / cnt) * 100.0, 1)
        ref_rate = round((cm["referred"] / cnt) * 100.0, 1)
        if cm["fraud_hits"] > 0 or avg_pd >= 8.0:
            alert = "HIGH_ALERT"
            action = "Enforce mandatory Video PD & direct AA fetch"
        elif avg_pd >= 4.0 or ref_rate >= 55.0:
            alert = "WATCH"
            action = "Monitor micro-market DPD & tighten LTV review"
        else:
            alert = "HEALTHY"
            action = "Maintain fast-track automated STP"
        branch_monitor.append({
            "city": cm["city"],
            "city_tier": cm["city_tier"],
            "count": cm["count"],
            "exposure_inr": round(cm["exposure_inr"], 0),
            "approve_pct": app_rate,
            "refer_pct": ref_rate,
            "avg_pd_pct": avg_pd,
            "fraud_hits": cm["fraud_hits"],
            "alert": alert,
            "action": action,
        })
    rank = {"HIGH_ALERT": 0, "WATCH": 1, "HEALTHY": 2}
    branch_monitor.sort(key=lambda x: (rank[x["alert"]], -x["fraud_hits"], -x["avg_pd_pct"]))

    active_pol = db.query(PolicyVersion).filter(PolicyVersion.is_active == True).order_by(PolicyVersion.id.desc()).first()
    pending_proposals = db.query(PolicyProposal).filter(PolicyProposal.status == "PENDING").count()
    chain = verify_audit_chain(db)
    metrics = load_model_metrics()

    return {
        "hhfl_benchmarks": HHFL_BENCHMARKS,
        "runtime_state": RUNTIME_STATE,
        "active_policy_version": active_pol.name if active_pol else "Master Credit Policy",
        "pending_proposals_count": pending_proposals,
        "kpis": {
            "total_applications": n,
            "approve_count": cnt_a,
            "refer_count": cnt_r,
            "reject_count": cnt_x,
            "approve_pct": round(cnt_a / n * 100, 1) if n else 0.0,
            "refer_pct": round(cnt_r / n * 100, 1) if n else 0.0,
            "reject_pct": round(cnt_x / n * 100, 1) if n else 0.0,
            "stp_pct": round((cnt_a + cnt_x) / n * 100, 1) if n else 0.0,
            "video_pd_saved_pct": round(cnt_vpd_skip / n * 100, 1) if n else 0.0,
            "avg_latency_ms": avg_lat,
            "avg_ticket_inr": avg_ticket,
            "senp_share_pct": senp_pct,
            "lap_share_pct": lap_pct,
            "avg_approved_pd_pct": avg_approved_pd,
            "tamper_blocked_count": cnt_tamper,
            "colending_eligible_count": clm_count,
            "colending_capital_freed_inr": round(clm_capital_freed, 0),
        },
        "collateral_mix": [{"type": k, "count": v} for k, v in col_counts.items()],
        "risk_band_mix": [{"band": k, "count": v} for k, v in band_counts.items()],
        "branch_monitor": branch_monitor[:10],
        "audit_integrity": {"valid": chain["valid"], "total_events": chain["total_events"]},
        "model_headline": {
            "roc_auc": metrics["models"][0]["roc_auc"],
            "ks_pct": metrics["models"][0]["ks_pct"],
            "disparate_impact": metrics["fairness_audit"]["disparate_impact_ratio"],
        },
        "recent_applications": [_serialize_app_summary(a) for a in apps[:8]],
    }


@app.get("/api/presets")
def list_presets():
    return [p.model_dump() for p in get_demo_presets()]


@app.get("/api/sample-docs")
def list_sample_docs():
    docs = []
    descriptions = {
        "clean_salaried_hdfc_pune.pdf": ("Clean Salaried Statement", "Accurate running balance & clean metadata (HDFC Pune)"),
        "clean_senp_sbi_jaipur.pdf": ("Clean SENP Trader Statement", "UPI/NEFT inflows, modest cash, accurate math (SBI Jaipur)"),
        "tampered_metadata_indore.pdf": ("Metadata-Tampered Statement", "Edited in iLovePDF with altered modification date (Axis Indore)"),
        "stealth_math_tampered_surat.pdf": ("Balance-Tampered Statement", "Clean metadata — caught by running-balance math check (ICICI Surat)"),
    }
    for p in sorted(SAMPLE_DOCS_DIR.glob("*.pdf")):
        title, desc = descriptions.get(p.name, (p.name, "Sample bank statement PDF"))
        docs.append({"filename": p.name, "title": title, "description": desc, "size_bytes": p.stat().st_size})
    return docs


@app.get("/api/sample-docs/{filename}/download")
def download_sample_doc(filename: str):
    path = (SAMPLE_DOCS_DIR / filename).resolve()
    if path.parent != SAMPLE_DOCS_DIR.resolve() or not path.exists():
        raise HTTPException(status_code=404, detail="Sample document not found")
    return FileResponse(path, media_type="application/pdf", filename=filename)


def _persist_parsed_document(db: Session, filename: str, stored_path: Path) -> Document:
    parsed = analyze_bank_statement_pdf(stored_path)
    doc_row = Document(
        doc_type="bank_statement",
        filename=filename,
        stored_path=str(stored_path),
        file_size_bytes=parsed["file_size_bytes"],
        file_sha256=parsed["file_sha256"],
        parse_status=parsed["parse_status"],
        txn_count=parsed["summary"]["txn_count"],
        balance_mismatch_count=parsed["summary"]["balance_mismatch_count"],
        metadata_tamper_flag=parsed["summary"]["metadata_tamper_flag"],
        stealth_math_tamper_flag=parsed["summary"]["stealth_math_tamper_flag"],
        overall_tamper_flag=parsed["summary"]["overall_tamper_flag"],
        pdf_producer=parsed["forensics"]["producer"],
        pdf_creator=parsed["forensics"]["creator"],
        creation_date=parsed["forensics"]["creation_date"],
        mod_date=parsed["forensics"]["mod_date"],
        forensics_json=parsed["forensics"],
        extracted_summary_json=parsed["summary"],
    )
    db.add(doc_row)
    db.flush()
    for t in parsed["transactions"]:
        db.add(BankTransaction(document_id=doc_row.id, **t))
    db.commit()
    db.refresh(doc_row)
    return doc_row


def _serialize_document(doc: Document) -> Dict[str, Any]:
    return {
        "id": doc.id,
        "filename": doc.filename,
        "file_size_bytes": doc.file_size_bytes,
        "file_sha256": doc.file_sha256,
        "parse_status": doc.parse_status,
        "txn_count": doc.txn_count,
        "balance_mismatch_count": doc.balance_mismatch_count,
        "metadata_tamper_flag": doc.metadata_tamper_flag,
        "stealth_math_tamper_flag": doc.stealth_math_tamper_flag,
        "overall_tamper_flag": doc.overall_tamper_flag,
        "forensics": doc.forensics_json,
        "summary": doc.extracted_summary_json,
        "transactions": [
            {
                "row_index": t.row_index,
                "txn_date": t.txn_date,
                "description": t.description,
                "debit": t.debit,
                "credit": t.credit,
                "stated_balance": t.stated_balance,
                "expected_balance": t.expected_balance,
                "balance_delta": t.balance_delta,
                "is_math_mismatch": t.is_math_mismatch,
                "category": t.category,
            }
            for t in doc.transactions
        ],
    }


@app.post("/api/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    _user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF bank statements are supported.")
    safe_name = f"{uuid.uuid4().hex[:8]}_{Path(file.filename).name}"
    dest = UPLOAD_DIR / safe_name
    with open(dest, "wb") as out:
        shutil.copyfileobj(file.file, out)
    doc = _persist_parsed_document(db, file.filename, dest)
    return _serialize_document(doc)


@app.post("/api/documents/attach-sample/{filename}")
def attach_sample_document(
    filename: str,
    _user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    src = (SAMPLE_DOCS_DIR / filename).resolve()
    if src.parent != SAMPLE_DOCS_DIR.resolve() or not src.exists():
        raise HTTPException(status_code=404, detail="Sample document not found")
    dest = UPLOAD_DIR / f"{uuid.uuid4().hex[:8]}_{filename}"
    shutil.copy2(src, dest)
    doc = _persist_parsed_document(db, filename, dest)
    return _serialize_document(doc)


@app.post("/api/underwrite")
async def submit_application(
    inp: ApplicationInput,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    app_row = await execute_underwriting(
        db,
        inp,
        is_seeded=False,
        generate_pdfs=True,
        owner_user_id=user.id,
    )
    return _build_app_detail(app_row, db)


@app.get("/api/applications")
def list_applications(
    outcome: Optional[str] = Query(None),
    product_type: Optional[str] = Query(None),
    segment: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    q = db.query(Application)
    if user.role == "borrower":
        q = q.filter(Application.owner_user_id == user.id)
    if outcome and outcome != "ALL":
        q = q.filter(Application.outcome == outcome.upper())
    if product_type and product_type != "ALL":
        q = q.filter(Application.product_type == product_type.upper())
    if segment and segment != "ALL":
        q = q.filter(Application.segment == segment.lower())
    if search:
        s = f"%{search.strip()}%"
        q = q.filter(
            (Application.applicant_name.ilike(s))
            | (Application.app_ref.ilike(s))
            | (Application.city.ilike(s))
            | (Application.collateral_asset_id.ilike(s))
        )
    rows = q.order_by(Application.id.desc()).all()
    return [_serialize_app_summary(a) for a in rows]


def _build_app_detail(a: Application, db: Session) -> Dict[str, Any]:
    docs = db.query(Document).filter(Document.application_id == a.id).all()
    clogs = db.query(ConnectorLog).filter(ConnectorLog.application_id == a.id).all()
    reviews = db.query(ReviewAction).filter(ReviewAction.application_id == a.id).order_by(ReviewAction.id.desc()).all()
    consents = db.query(ConsentRecord).filter(ConsentRecord.application_id == a.id).order_by(ConsentRecord.id.asc()).all()
    fraud_graph = build_fraud_graph(db, a)
    dp = dict(a.decision_payload or {})
    if "colending" not in dp:
        dp["colending"] = evaluate_colending(
            a.product_type, a.property_use or "residential", a.loan_amount, a.tenure_months,
            a.effective_ltv, a.effective_foir, a.cibil_score, a.dpd_12m, a.pd_scorecard,
            a.collateral_type, a.cersai_clear, a.tamper_detected, a.interest_rate_pct, a.outcome,
        )
    if "purpose_intel" not in dp:
        kfs_fees = float((dp.get("kfs") or {}).get("total_upfront_charges", 0.0))
        dp["purpose_intel"] = evaluate_loan_purpose_intelligence(
            product_type=a.product_type,
            loan_purpose=("lap" if a.product_type == "LAP" else "home_purchase"),
            declared_monthly_income=a.declared_monthly_income,
            loan_amount=a.loan_amount,
            tenure_months=a.tenure_months,
            hhfl_rate_pct=a.interest_rate_pct,
            upfront_fees=kfs_fees,
            first_home_pmay_flag=True,
        )

    return {
        **_serialize_app_summary(a),
        "pan": a.pan,
        "phone": a.phone,
        "email": a.email,
        "age": a.age,
        "gender": a.gender,
        "pincode": a.pincode,
        "state": a.state,
        "bank_ifsc": a.bank_ifsc,
        "bank_name": a.bank_name,
        "bank_branch": a.bank_branch,
        "vintage_months": a.vintage_months,
        "employer_or_business": a.employer_or_business,
        "existing_monthly_emi": a.existing_monthly_emi,
        "declared_monthly_income": a.declared_monthly_income,
        "declared_gst_monthly_turnover": a.declared_gst_monthly_turnover,
        "aa_verified_income": a.aa_verified_income,
        "aa_abb": a.aa_abb,
        "aa_bounces_12m": a.aa_bounces_12m,
        "aa_cash_deposit_pct": a.aa_cash_deposit_pct,
        "aa_upi_share_pct": a.aa_upi_share_pct,
        "collateral_asset_id": a.collateral_asset_id,
        "property_use": a.property_use,
        "property_agreement_value": a.property_agreement_value,
        "stamp_duty_registration": a.stamp_duty_registration,
        "assessed_property_value": a.assessed_property_value,
        "avm_value": a.avm_value,
        "cersai_clear": a.cersai_clear,
        "rera_verified": a.rera_verified,
        "cibil_score": a.cibil_score,
        "dpd_12m": a.dpd_12m,
        "ltv_cap": a.ltv_cap,
        "foir_cap": a.foir_cap,
        "proposed_emi": a.proposed_emi,
        "recommended_max_loan": a.recommended_max_loan,
        "video_pd_reason": a.video_pd_reason,
        "input_sha256": a.input_sha256,
        "pd_challenger": a.pd_challenger,
        "decision_payload": dp,
        "fraud_graph": fraud_graph,
        "has_kfs_pdf": True,
        "has_fpc_pdf": a.outcome in ("REFER", "REJECT"),
        "documents": [_serialize_document(d) for d in docs],
        "connector_logs": [
            {
                "connector_name": c.connector_name,
                "mode": c.mode,
                "status": c.status,
                "latency_ms": c.latency_ms,
                "payload_sha256": c.payload_sha256,
                "summary": c.summary,
                "response_json": c.response_json,
            }
            for c in clogs
        ],
        "review_actions": [
            {
                "id": r.id,
                "reviewer_name": r.reviewer_name,
                "previous_outcome": r.previous_outcome,
                "new_outcome": r.new_outcome,
                "notes": r.notes,
                "video_pd_completed": r.video_pd_completed,
                "created_at": r.created_at.isoformat() if r.created_at else "",
            }
            for r in reviews
        ],
        "consents": [
            {
                "id": cn.id,
                "data_source": cn.data_source,
                "purpose": cn.purpose,
                "retention_days": cn.retention_days,
                "status": cn.status,
                "granted_at": cn.granted_at.isoformat() if cn.granted_at else "",
                "revoked_at": cn.revoked_at.isoformat() if cn.revoked_at else "",
            }
            for cn in consents
        ],
    }


@app.get("/api/applications/export.csv")
def export_applications_csv(
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    q = db.query(Application)
    if user.role == "borrower":
        q = q.filter(Application.owner_user_id == user.id)
    rows = q.order_by(Application.id.desc()).all()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["App Ref", "Applicant", "City", "Product", "Segment", "Loan Amount", "Collateral", "Score", "Grade", "PD %", "LTV %", "FOIR %", "APR %", "Video PD", "Decision"])
    for a in rows:
        w.writerow([
            a.app_ref,
            a.applicant_name,
            a.city,
            a.product_type,
            a.segment,
            round(a.loan_amount, 0),
            a.collateral_type,
            a.scorecard_score,
            a.risk_band,
            round(a.pd_scorecard * 100, 2),
            round(a.effective_ltv * 100, 1),
            round(a.effective_foir * 100, 1),
            a.apr_pct,
            "YES" if a.video_pd_required else "NO",
            a.outcome,
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="PramaanUW_Applications.csv"'},
    )


@app.get("/api/applications/{app_ref}")
def get_application_detail(
    app_ref: str,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    a = db.query(Application).filter(Application.app_ref == app_ref).first()
    if not a:
        raise HTTPException(status_code=404, detail="Application not found")
    if user.role == "borrower" and a.owner_user_id != user.id:
        raise HTTPException(status_code=403, detail="Borrowers may only view their own applications.")
    return _build_app_detail(a, db)


@app.post("/api/applications/{app_ref}/review")
def review_application(
    app_ref: str,
    body: ReviewActionInput,
    user: User = Depends(require_roles("officer", "admin")),
    db: Session = Depends(get_db),
):
    a = db.query(Application).filter(Application.app_ref == app_ref).first()
    if not a:
        raise HTTPException(status_code=404, detail="Application not found")
    prev = a.outcome
    actor_name = user.full_name
    ra = ReviewAction(
        application_id=a.id,
        reviewer_name=actor_name,
        previous_outcome=prev,
        new_outcome=body.new_outcome,
        notes=body.notes,
        video_pd_completed=body.video_pd_completed,
    )
    a.outcome = body.new_outcome
    a.routing_mode = "MANUAL_OVERRIDE"
    db.add(ra)
    append_audit_event(
        db=db,
        event_type="CREDIT_MANAGER_REVIEW",
        app_ref=a.app_ref,
        policy_version_tag=a.policy_version_tag,
        actor=actor_name,
        details={
            "previous_outcome": prev,
            "new_outcome": body.new_outcome,
            "notes": body.notes,
            "video_pd_completed": body.video_pd_completed,
        },
    )
    db.commit()
    return _build_app_detail(a, db)


@app.post("/api/applications/{app_ref}/simulate-path")
def simulate_approval_path(
    app_ref: str,
    body: Dict[str, Any],
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    """Run a zero-write live counterfactual simulation to show exact Before -> After decision flip."""
    a = db.query(Application).filter(Application.app_ref == app_ref).first()
    if not a:
        raise HTTPException(status_code=404, detail="Application not found")
    if user.role == "borrower" and a.owner_user_id != user.id:
        raise HTTPException(status_code=403, detail="Borrowers may only simulate their own applications.")

    policy_ver = db.query(PolicyVersion).filter(PolicyVersion.is_active == True).order_by(PolicyVersion.id.desc()).first()
    policy = policy_ver.config_json
    patch = body.get("patch") or {}

    allowed_patch_keys = {"loan_amount", "tenure_months", "declared_monthly_income", "existing_monthly_emi"}
    safe_patch = {k: float(v) if k != "tenure_months" else int(v) for k, v in patch.items() if k in allowed_patch_keys}

    # Scale AA verified income proportionally if co-applicant income is added
    inc_ratio = (safe_patch["declared_monthly_income"] / max(1.0, a.declared_monthly_income)) if "declared_monthly_income" in safe_patch else 1.0
    sim_verified_income = round((a.aa_verified_income or a.declared_monthly_income) * inc_ratio, 0)

    revised_dict = {
        "applicant_name": a.applicant_name,
        "pan": a.pan,
        "phone": a.phone,
        "email": a.email or "",
        "age": a.age,
        "gender": a.gender if a.gender in ("Male", "Female", "Other", "Undisclosed") else "Undisclosed",
        "pincode": a.pincode or "",
        "state": a.state or "",
        "bank_ifsc": a.bank_ifsc or "",
        "bank_name": a.bank_name or "",
        "bank_branch": a.bank_branch or "",
        "city": a.city,
        "city_tier": a.city_tier,
        "segment": a.segment,
        "vintage_months": a.vintage_months,
        "employer_or_business": a.employer_or_business or "",
        "device_fingerprint": a.device_fingerprint or "",
        "dsa_code": a.dsa_code or "DIRECT",
        "product_type": a.product_type,
        "loan_amount": safe_patch.get("loan_amount", a.loan_amount),
        "tenure_months": safe_patch.get("tenure_months", a.tenure_months),
        "declared_monthly_income": safe_patch.get("declared_monthly_income", a.declared_monthly_income),
        "existing_monthly_emi": safe_patch.get("existing_monthly_emi", a.existing_monthly_emi),
        "declared_gst_monthly_turnover": a.declared_gst_monthly_turnover,
        "collateral_asset_id": a.collateral_asset_id,
        "collateral_type": a.collateral_type,
        "property_use": a.property_use or "residential",
        "property_agreement_value": a.property_agreement_value,
        "stamp_duty_registration": a.stamp_duty_registration,
        "property_city": a.property_city or a.city,
        "aa_consent_granted": a.aa_consent_granted,
        "dpdp_consent_accepted": True,
        "cibil_score_override": a.cibil_score,
        "dpd_12m_override": a.dpd_12m,
        "enquiries_6m_override": a.enquiries_6m,
        "bureau_settled_override": a.bureau_settled_flag,
        "cersai_clear_override": a.cersai_clear,
        "rera_verified_override": a.rera_verified,
        "avm_value_override": a.avm_value or a.property_agreement_value,
        "aa_verified_income_override": sim_verified_income,
        "aa_abb_override": a.aa_abb,
        "aa_bounces_override": a.aa_bounces_12m,
        "aa_cash_deposit_pct_override": a.aa_cash_deposit_pct,
        "supersedes_app_ref": a.app_ref,
    }
    inp = ApplicationInput(**revised_dict)

    prop_data = {
        "avm_estimated_value": a.avm_value or a.property_agreement_value,
        "avm_confidence": 0.91 if a.collateral_type == "rera_flat" else (0.62 if a.collateral_type in ("lal_dora", "gram_panchayat") else 0.82),
        "cersai_clear": a.cersai_clear,
        "rera_verified": a.rera_verified,
    }
    aa_data = {
        "verified_monthly_income": sim_verified_income,
        "abb": a.aa_abb,
        "bounces_12m": a.aa_bounces_12m,
        "cash_deposit_pct": a.aa_cash_deposit_pct,
        "inflow_cv": a.aa_inflow_cv,
    }
    bureau_data = {
        "bureau_score": a.cibil_score,
        "dpd_12m": a.dpd_12m,
        "enquiries_6m": a.enquiries_6m,
        "settled_flag": a.bureau_settled_flag,
    }
    kyc_data = {"pan_valid": len(a.pan.strip()) == 10}
    doc_row = db.query(Document).filter(Document.application_id == a.id).first()
    doc_forensics = doc_row.forensics_json if doc_row else None

    col = assess_collateral(inp, prop_data, policy)
    fraud = run_fraud_aml_checks(db, inp, aa_data, kyc_data, prop_data, doc_forensics, policy, exclude_app_ref=a.app_ref)
    base_rate = float(policy["hl_base_rate_pct"] if inp.product_type == "HL" else policy["lap_base_rate_pct"])
    prelim = evaluate_policy_rules(inp, aa_data, bureau_data, "SUCCESS" if a.cibil_score is not None else "TIMEOUT", col, policy, base_rate)
    risk = score_application(inp, bureau_data, aa_data, col, prelim["effective_foir"], prelim["effective_ltv"], prelim["proposed_emi"], policy)
    final_pol = evaluate_policy_rules(inp, aa_data, bureau_data, "SUCCESS" if a.cibil_score is not None else "TIMEOUT", col, policy, risk["interest_rate_pct"])
    vpd = evaluate_video_pd_gate(inp, risk["scorecard_score"], col, policy, final_pol)
    kfs = build_kfs_data(a.app_ref, inp.applicant_name, inp.product_type, inp.segment, inp.loan_amount, inp.tenure_months, risk["interest_rate_pct"], final_pol["proposed_emi"], policy)

    if fraud["hard_reject"] or final_pol["has_fail"] or risk["pd_scorecard"] > float(policy.get("pd_refer_cutoff", 0.16)):
        new_outcome = "REJECT"
    elif (
        final_pol["has_warn"]
        or fraud["refer_required"]
        or risk["challenger_status"] != "CONVERGED"
        or risk["pd_scorecard"] > float(policy.get("pd_approve_cutoff", 0.055))
        or (vpd["video_pd_required"] and inp.collateral_type in ("lal_dora", "gram_panchayat"))
    ):
        new_outcome = "REFER"
    else:
        new_outcome = "APPROVE"

    return {
        "applied_patch": safe_patch,
        "before": {
            "outcome": a.outcome,
            "loan_amount": a.loan_amount,
            "tenure_months": a.tenure_months,
            "declared_monthly_income": a.declared_monthly_income,
            "existing_monthly_emi": a.existing_monthly_emi,
            "emi": a.proposed_emi,
            "ltv_pct": round(a.effective_ltv * 100, 1),
            "foir_pct": round(a.effective_foir * 100, 1),
            "scorecard_score": a.scorecard_score,
            "pd_pct": round(a.pd_scorecard * 100, 2),
            "interest_rate_pct": a.interest_rate_pct,
            "apr_pct": a.apr_pct,
            "video_pd_required": a.video_pd_required,
        },
        "after": {
            "outcome": new_outcome,
            "loan_amount": inp.loan_amount,
            "tenure_months": inp.tenure_months,
            "declared_monthly_income": inp.declared_monthly_income,
            "existing_monthly_emi": inp.existing_monthly_emi,
            "emi": final_pol["proposed_emi"],
            "ltv_pct": round(final_pol["effective_ltv"] * 100, 1),
            "foir_pct": round(final_pol["effective_foir"] * 100, 1),
            "scorecard_score": risk["scorecard_score"],
            "pd_pct": round(risk["pd_scorecard"] * 100, 2),
            "interest_rate_pct": risk["interest_rate_pct"],
            "apr_pct": kfs["effective_apr_pct"],
            "video_pd_required": vpd["video_pd_required"],
        },
        "revised_input": revised_dict,
    }


@app.post("/api/applications/{app_ref}/consents/{consent_id}/revoke")
def revoke_consent(
    app_ref: str,
    consent_id: int,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    a = db.query(Application).filter(Application.app_ref == app_ref).first()
    if not a:
        raise HTTPException(status_code=404, detail="Application not found")
    if user.role == "borrower" and a.owner_user_id != user.id:
        raise HTTPException(status_code=403, detail="Access denied.")
    cn = db.query(ConsentRecord).filter(ConsentRecord.id == consent_id, ConsentRecord.application_id == a.id).first()
    if not cn:
        raise HTTPException(status_code=404, detail="Consent record not found")
    cn.status = "REVOKED"
    cn.revoked_at = datetime.now(timezone.utc)
    append_audit_event(
        db=db,
        event_type="DPDP_CONSENT_REVOKED",
        app_ref=a.app_ref,
        actor=(user.email if user else a.applicant_name),
        details={"data_source": cn.data_source, "consent_id": cn.id},
    )
    db.commit()
    return _build_app_detail(a, db)


@app.get("/api/applications/{app_ref}/repayment-analysis")
def get_repayment_analysis(
    app_ref: str,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    a = db.query(Application).filter(Application.app_ref == app_ref).first()
    if not a:
        raise HTTPException(status_code=404, detail="Application not found")
    if user.role == "borrower" and a.owner_user_id != user.id:
        raise HTTPException(status_code=403, detail="Access denied.")
    dp = a.decision_payload or {}
    eff_inc = float(dp.get("policy", {}).get("effective_income") or a.aa_verified_income or a.declared_monthly_income)
    amort = build_full_amortization(a.loan_amount, a.interest_rate_pct, a.tenure_months)
    stress = build_repo_stress_test(
        loan_amount=a.loan_amount,
        base_rate_pct=a.interest_rate_pct,
        tenure_months=a.tenure_months,
        effective_income=eff_inc,
        existing_monthly_emi=a.existing_monthly_emi,
        foir_cap=a.foir_cap or 0.55,
    )
    return {"yearly_schedule": amort["yearly"], "stress_test": stress, "months_total": a.tenure_months}


@app.get("/api/applications/{app_ref}/amortization.csv")
def download_amortization_csv(
    app_ref: str,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    a = db.query(Application).filter(Application.app_ref == app_ref).first()
    if not a:
        raise HTTPException(status_code=404, detail="Application not found")
    if user.role == "borrower" and a.owner_user_id != user.id:
        raise HTTPException(status_code=403, detail="Access denied.")
    amort = build_full_amortization(a.loan_amount, a.interest_rate_pct, a.tenure_months)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Month", "EMI (INR)", "Principal (INR)", "Interest (INR)", "Closing Balance (INR)"])
    for r in amort["monthly"]:
        w.writerow([r["month"], f"{r['emi']:.2f}", f"{r['principal']:.2f}", f"{r['interest']:.2f}", f"{r['closing_balance']:.2f}"])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{app_ref}_Amortization.csv"'},
    )


@app.get("/api/applications/{app_ref}/cam.pdf")
def download_cam_pdf(
    app_ref: str,
    _user: User = Depends(require_roles("officer", "admin")),
    db: Session = Depends(get_db),
):
    """Download official internal Credit Appraisal Memo (CAM) PDF (staff-only)."""
    a = db.query(Application).filter(Application.app_ref == app_ref).first()
    if not a:
        raise HTTPException(status_code=404, detail="Application not found")
    detail = _build_app_detail(a, db)
    path = generate_cam_pdf(detail)
    return FileResponse(path, media_type="application/pdf", filename=f"{app_ref}_CAM.pdf")


@app.get("/api/applications/{app_ref}/kfs.pdf")
def download_kfs_pdf(app_ref: str, user: User = Depends(require_user), db: Session = Depends(get_db)):
    a = db.query(Application).filter(Application.app_ref == app_ref).first()
    if not a:
        raise HTTPException(status_code=404, detail="Application not found")
    if user.role == "borrower" and a.owner_user_id != user.id:
        raise HTTPException(status_code=403, detail="Borrowers may only download their own documents.")
    path = Path(a.kfs_pdf_path) if a.kfs_pdf_path else Path("")
    if not path.exists():
        kfs = (a.decision_payload or {}).get("kfs")
        if not kfs:
            raise HTTPException(status_code=404, detail="KFS payload missing")
        path = generate_kfs_pdf(kfs)
        a.kfs_pdf_path = str(path)
        db.commit()
    return FileResponse(path, media_type="application/pdf", filename=f"{app_ref}_KFS.pdf")


@app.get("/api/applications/{app_ref}/fpc.pdf")
def download_fpc_pdf(app_ref: str, user: User = Depends(require_user), db: Session = Depends(get_db)):
    a = db.query(Application).filter(Application.app_ref == app_ref).first()
    if not a:
        raise HTTPException(status_code=404, detail="Application not found")
    if user.role == "borrower" and a.owner_user_id != user.id:
        raise HTTPException(status_code=403, detail="Borrowers may only download their own documents.")
    path = Path(a.fpc_pdf_path) if a.fpc_pdf_path else Path("")
    if not path.exists():
        dp = a.decision_payload or {}
        path = generate_fpc_notice_pdf(
            app_ref=a.app_ref,
            applicant_name=a.applicant_name,
            outcome=a.outcome,
            reasons_en=dp.get("reasons", ["See credit decision notice."]),
            reasons_hi_roman=dp.get("reasons_hi_roman", ["Kripya decision notice dekhein."]),
            recommended_max_loan=a.recommended_max_loan,
            policy_version_tag=a.policy_version_tag,
        )
        a.fpc_pdf_path = str(path)
        db.commit()
    return FileResponse(path, media_type="application/pdf", filename=f"{app_ref}_FPC_Notice.pdf")


# ---------- Credit Policy, Shadow Simulator & Maker-Checker Governance ----------
@app.get("/api/policies")
def list_policies(_user: User = Depends(require_roles("officer", "admin")), db: Session = Depends(get_db)):
    rows = db.query(PolicyVersion).order_by(PolicyVersion.id.desc()).all()
    return [
        {
            "id": p.id,
            "version_tag": p.version_tag,
            "name": p.name,
            "description": p.description,
            "is_active": p.is_active,
            "created_by": p.created_by,
            "approved_by": p.approved_by,
            "created_at": p.created_at.isoformat() if p.created_at else "",
            "config": p.config_json,
        }
        for p in rows
    ]


@app.post("/api/policies/simulate")
def simulate_policy(
    candidate_config: Dict[str, Any],
    _user: User = Depends(require_roles("officer", "admin")),
    db: Session = Depends(get_db),
):
    active = db.query(PolicyVersion).filter(PolicyVersion.is_active == True).order_by(PolicyVersion.id.desc()).first()
    if not active:
        raise HTTPException(status_code=404, detail="No active policy found")
    merged_candidate = {**active.config_json, **candidate_config}
    return run_shadow_simulation(db, active.config_json, merged_candidate)


@app.post("/api/policies/publish")
def publish_policy(
    body: PolicyUpdateInput,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    existing = db.query(PolicyVersion).order_by(PolicyVersion.id.desc()).all()
    next_num = len(existing) + 1
    active = next((p for p in existing if p.is_active), None)
    merged_config = {**(active.config_json if active else {}), **body.config}

    for p in existing:
        p.is_active = False

    approver = user.full_name
    new_pol = PolicyVersion(
        version_tag=f"HHFL-REV-{next_num}",
        name=body.name,
        description=body.description,
        config_json=merged_config,
        is_active=True,
        created_by=body.created_by,
        approved_by=approver,
    )
    db.add(new_pol)
    db.flush()
    append_audit_event(
        db=db,
        event_type="POLICY_PUBLISHED",
        policy_version_tag=new_pol.version_tag,
        actor=approver,
        details={"name": body.name, "description": body.description},
    )
    db.commit()
    db.refresh(new_pol)
    return {"version_tag": new_pol.version_tag, "id": new_pol.id, "config": new_pol.config_json}


@app.get("/api/policies/proposals")
def list_proposals(_user: User = Depends(require_roles("officer", "admin")), db: Session = Depends(get_db)):
    rows = db.query(PolicyProposal).order_by(PolicyProposal.id.desc()).all()
    return [
        {
            "id": pr.id,
            "proposal_ref": pr.proposal_ref,
            "name": pr.name,
            "description": pr.description,
            "proposed_config": pr.proposed_config_json,
            "simulation_summary": pr.simulation_summary_json,
            "status": pr.status,
            "proposed_by": pr.proposed_by,
            "reviewed_by": pr.reviewed_by,
            "review_remarks": pr.review_remarks,
            "created_at": pr.created_at.isoformat() if pr.created_at else "",
            "reviewed_at": pr.reviewed_at.isoformat() if pr.reviewed_at else "",
        }
        for pr in rows
    ]


@app.post("/api/policies/proposals")
def create_proposal(
    body: PolicyUpdateInput,
    user: User = Depends(require_roles("officer", "admin")),
    db: Session = Depends(get_db),
):
    active = db.query(PolicyVersion).filter(PolicyVersion.is_active == True).order_by(PolicyVersion.id.desc()).first()
    merged = {**(active.config_json if active else {}), **body.config}
    sim = run_shadow_simulation(db, active.config_json if active else merged, merged)
    ref = f"PROP-HHFL-{uuid.uuid4().hex[:4].upper()}"
    pr = PolicyProposal(
        proposal_ref=ref,
        name=body.name,
        description=body.description,
        proposed_config_json=merged,
        simulation_summary_json={
            "delta": sim.get("delta", {}),
            "flipped_count": sim.get("flipped_count", 0),
        },
        status="PENDING",
        proposed_by=user.full_name,
        proposed_by_email=user.email,
    )
    db.add(pr)
    db.flush()
    append_audit_event(
        db=db,
        event_type="POLICY_PROPOSED",
        actor=user.full_name,
        details={"proposal_ref": ref, "name": body.name, "flipped_count": sim.get("flipped_count", 0)},
    )
    db.commit()
    return {"proposal_ref": ref, "status": "PENDING"}


@app.post("/api/policies/proposals/{proposal_ref}/decide")
def decide_proposal(
    proposal_ref: str,
    body: ProposalDecisionInput,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    pr = db.query(PolicyProposal).filter(PolicyProposal.proposal_ref == proposal_ref).first()
    if not pr:
        raise HTTPException(status_code=404, detail="Proposal not found")
    if pr.status != "PENDING":
        raise HTTPException(status_code=400, detail="Proposal already decided.")
    pr.status = "APPROVED" if body.decision == "APPROVE" else "REJECTED"
    pr.reviewed_by = user.full_name
    pr.review_remarks = body.remarks
    pr.reviewed_at = datetime.now(timezone.utc)

    if body.decision == "APPROVE":
        existing = db.query(PolicyVersion).order_by(PolicyVersion.id.desc()).all()
        for p in existing:
            p.is_active = False
        new_pol = PolicyVersion(
            version_tag=f"HHFL-REV-{len(existing) + 1}",
            name=pr.name,
            description=f"Approved via Maker-Checker (proposed by {pr.proposed_by}). {pr.description}",
            config_json=pr.proposed_config_json,
            is_active=True,
            created_by=pr.proposed_by,
            approved_by=user.full_name,
        )
        db.add(new_pol)
        db.flush()
        append_audit_event(
            db=db,
            event_type="POLICY_PUBLISHED",
            policy_version_tag=new_pol.version_tag,
            actor=user.full_name,
            details={"proposal_ref": proposal_ref, "proposed_by": pr.proposed_by, "decision": "APPROVED"},
        )
    else:
        append_audit_event(
            db=db,
            event_type="POLICY_PROPOSAL_REJECTED",
            actor=user.full_name,
            details={"proposal_ref": proposal_ref, "remarks": body.remarks},
        )
    db.commit()
    return {"proposal_ref": proposal_ref, "status": pr.status}


# ---------- Audit Ledger ----------
@app.get("/api/audit/events")
def list_audit_events(
    limit: int = Query(100, ge=1, le=500),
    _user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rows = db.query(AuditEvent).order_by(AuditEvent.id.desc()).limit(limit).all()
    return [
        {
            "id": e.id,
            "event_id": e.event_id,
            "app_ref": e.app_ref,
            "event_type": e.event_type,
            "policy_version_tag": e.policy_version_tag,
            "model_version": e.model_version,
            "actor": e.actor,
            "payload_sha256": e.payload_sha256,
            "prev_chain_hash": e.prev_chain_hash,
            "chain_hash": e.chain_hash,
            "details": e.details_json,
            "created_at": e.created_at.isoformat() if e.created_at else "",
        }
        for e in rows
    ]


@app.get("/api/audit/verify")
def verify_audit(_user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    return verify_audit_chain(db)


@app.get("/api/audit/export.json")
def export_audit_json(_user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    import json
    rows = db.query(AuditEvent).order_by(AuditEvent.id.asc()).all()
    bundle = {
        "exported_at_utc": datetime.now(timezone.utc).isoformat(),
        "integrity_verification": verify_audit_chain(db),
        "events": [
            {
                "event_id": e.event_id,
                "created_at": e.created_at.isoformat() if e.created_at else "",
                "event_type": e.event_type,
                "app_ref": e.app_ref,
                "actor": e.actor,
                "policy_version_tag": e.policy_version_tag,
                "payload_sha256": e.payload_sha256,
                "prev_chain_hash": e.prev_chain_hash,
                "chain_hash": e.chain_hash,
                "details": e.details_json,
            }
            for e in rows
        ],
    }
    payload = json.dumps(bundle, indent=2)
    return StreamingResponse(
        iter([payload]),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="PramaanUW_Audit_Bundle.json"'},
    )


@app.get("/api/audit/export.csv")
def export_audit_csv(_user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    rows = db.query(AuditEvent).order_by(AuditEvent.id.asc()).all()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Event ID", "Timestamp (UTC)", "Activity", "App Ref", "Actor", "Policy", "Payload SHA256", "Chain SHA256"])
    for e in rows:
        w.writerow([
            e.event_id,
            e.created_at.isoformat() if e.created_at else "",
            e.event_type,
            e.app_ref or "",
            e.actor,
            e.policy_version_tag,
            e.payload_sha256,
            e.chain_hash,
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="PramaanUW_Audit_Log.csv"'},
    )


# ---------- Risk Model, Compliance & Resilience ----------
@app.get("/api/models/metrics")
def get_model_metrics(_user: User = Depends(require_roles("admin"))):
    return load_model_metrics()


@app.get("/api/runtime/toggles")
def get_runtime_toggles(_user: User = Depends(require_roles("admin"))):
    return RUNTIME_STATE


@app.post("/api/runtime/toggles")
def update_runtime_toggles(body: RuntimeToggleInput, _user: User = Depends(require_roles("admin"))):
    for k, v in body.model_dump(exclude_none=True).items():
        if k in RUNTIME_STATE:
            RUNTIME_STATE[k] = v
    return RUNTIME_STATE


@app.post("/api/admin/reset-demo")
async def reset_demo_data(_user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    """Reset portfolio, proposals, reviews, and audit chain back to a clean demo state (preserves users/sessions)."""
    db.query(ReviewAction).delete()
    db.query(ConsentRecord).delete()
    db.query(ConnectorLog).delete()
    db.query(BankTransaction).delete()
    db.query(Document).delete()
    db.query(Application).delete()
    db.query(PolicyProposal).delete()
    db.query(PolicyVersion).delete()
    db.query(AuditEvent).delete()
    db.commit()
    RUNTIME_STATE["simulate_bureau_timeout"] = False
    RUNTIME_STATE["simulate_cersai_delay"] = False
    RUNTIME_STATE["simulate_aa_fallback_pdf"] = False
    await seed_database_if_empty(db)
    count = db.query(Application).count()
    return {"status": "reset_complete", "seeded_applications": count}


# Serve compiled React SPA bundle
_FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
if _FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=str(_FRONTEND_DIST / "assets")), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path in ("docs", "redoc", "openapi.json"):
            raise HTTPException(status_code=404, detail="Not found")
        target = (_FRONTEND_DIST / full_path).resolve()
        if full_path and target.is_file() and str(target).startswith(str(_FRONTEND_DIST.resolve())):
            return FileResponse(target)
        return FileResponse(_FRONTEND_DIST / "index.html")
