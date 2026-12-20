from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.db import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(120), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    phone = Column(String(20), default="")
    role = Column(String(20), nullable=False, default="borrower", index=True)  # borrower | officer | admin
    password_salt = Column(String(64), nullable=False)
    password_hash = Column(String(128), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class UserSession(Base):
    __tablename__ = "user_sessions"

    id = Column(Integer, primary_key=True, index=True)
    token = Column(String(128), unique=True, nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    expires_at = Column(DateTime(timezone=True), nullable=False)

    user = relationship("User")


class PolicyVersion(Base):
    __tablename__ = "policy_versions"

    id = Column(Integer, primary_key=True, index=True)
    version_tag = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(String(160), nullable=False)
    description = Column(Text, default="")
    config_json = Column(JSON, nullable=False)
    is_active = Column(Boolean, default=False, index=True)
    created_by = Column(String(80), default="Credit Policy Committee")
    approved_by = Column(String(80), default="Risk Head")
    created_at = Column(DateTime(timezone=True), default=utcnow)


class PolicyProposal(Base):
    """Maker-Checker governance queue: Credit Officer proposes, Risk Head approves/rejects."""
    __tablename__ = "policy_proposals"

    id = Column(Integer, primary_key=True, index=True)
    proposal_ref = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(String(160), nullable=False)
    description = Column(Text, default="")
    proposed_config_json = Column(JSON, nullable=False)
    simulation_summary_json = Column(JSON, default=dict)
    status = Column(String(20), default="PENDING", index=True)  # PENDING | APPROVED | REJECTED
    proposed_by = Column(String(80), nullable=False)
    proposed_by_email = Column(String(120), default="")
    reviewed_by = Column(String(80), default="")
    review_remarks = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)


class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, index=True)
    app_ref = Column(String(40), unique=True, nullable=False, index=True)
    owner_user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    # Status / Outcome
    outcome = Column(String(20), nullable=False, index=True)  # APPROVE | REFER | REJECT
    routing_mode = Column(String(30), default="STP")          # STP | SMART_REFER | MANUAL_OVERRIDE
    is_seeded = Column(Boolean, default=False, index=True)

    # Applicant & Loan core fields
    applicant_name = Column(String(120), nullable=False)
    pan = Column(String(16), nullable=False, index=True)
    phone = Column(String(20), nullable=False, index=True)
    email = Column(String(120), default="")
    age = Column(Integer, nullable=False)
    gender = Column(String(20), default="Undisclosed")
    pincode = Column(String(10), default="")
    state = Column(String(60), default="")
    bank_ifsc = Column(String(20), default="")
    bank_name = Column(String(120), default="")
    bank_branch = Column(String(120), default="")
    city = Column(String(60), nullable=False)
    city_tier = Column(String(16), nullable=False)      # tier1 | tier2 | tier3
    segment = Column(String(20), nullable=False)        # salaried | senp
    vintage_months = Column(Integer, nullable=False)
    employer_or_business = Column(String(120), default="")
    device_fingerprint = Column(String(64), default="", index=True)
    dsa_code = Column(String(32), default="DIRECT")

    # Loan parameters
    product_type = Column(String(10), nullable=False, index=True)  # HL | LAP
    loan_amount = Column(Float, nullable=False)
    tenure_months = Column(Integer, nullable=False)
    declared_monthly_income = Column(Float, nullable=False)
    existing_monthly_emi = Column(Float, default=0.0)
    declared_gst_monthly_turnover = Column(Float, default=0.0)

    # Collateral / Property parameters
    collateral_asset_id = Column(String(64), nullable=False, index=True)
    collateral_type = Column(String(30), nullable=False)
    property_use = Column(String(20), default="residential")
    property_agreement_value = Column(Float, nullable=False)
    stamp_duty_registration = Column(Float, default=0.0)
    property_city = Column(String(60), default="")

    # External / underwriting summary snapshots
    cibil_score = Column(Integer, nullable=True)
    dpd_12m = Column(Integer, default=0)
    enquiries_6m = Column(Integer, default=1)
    bureau_settled_flag = Column(Boolean, default=False)
    cersai_clear = Column(Boolean, default=True)
    rera_verified = Column(Boolean, default=True)
    aa_consent_granted = Column(Boolean, default=True)
    aa_verified_income = Column(Float, default=0.0)
    aa_abb = Column(Float, default=0.0)
    aa_bounces_12m = Column(Integer, default=0)
    aa_cash_deposit_pct = Column(Float, default=10.0)
    aa_upi_share_pct = Column(Float, default=55.0)
    aa_inflow_cv = Column(Float, default=0.18)

    # Computed decision metrics
    policy_version_id = Column(Integer, ForeignKey("policy_versions.id"), nullable=True)
    policy_version_tag = Column(String(40), default="")
    scorecard_score = Column(Integer, default=700)
    pd_scorecard = Column(Float, default=0.0)
    pd_challenger = Column(Float, default=0.0)
    risk_band = Column(String(4), default="B")
    interest_rate_pct = Column(Float, default=0.0)
    apr_pct = Column(Float, default=0.0)
    proposed_emi = Column(Float, default=0.0)
    recommended_max_loan = Column(Float, default=0.0)
    effective_ltv = Column(Float, default=0.0)
    ltv_cap = Column(Float, default=0.0)
    effective_foir = Column(Float, default=0.0)
    foir_cap = Column(Float, default=0.0)
    dscr = Column(Float, nullable=True)
    assessed_property_value = Column(Float, default=0.0)
    avm_value = Column(Float, default=0.0)
    collateral_route = Column(String(30), default="DIGITAL_AVM")
    video_pd_required = Column(Boolean, default=False)
    video_pd_reason = Column(String(200), default="")
    fraud_score = Column(Float, default=0.0)
    tamper_detected = Column(Boolean, default=False)
    total_latency_ms = Column(Float, default=0.0)
    stamp_duty_included_flag = Column(Boolean, default=False)

    # Rich structured outputs
    decision_payload = Column(JSON, default=dict)
    input_sha256 = Column(String(64), default="")
    kfs_pdf_path = Column(String(260), default="")
    fpc_pdf_path = Column(String(260), default="")

    # Relationships
    documents = relationship("Document", back_populates="application", cascade="all, delete-orphan")
    connector_logs = relationship("ConnectorLog", back_populates="application", cascade="all, delete-orphan")
    review_actions = relationship("ReviewAction", back_populates="application", cascade="all, delete-orphan")
    consents = relationship("ConsentRecord", back_populates="application", cascade="all, delete-orphan")


class ConsentRecord(Base):
    """DPDP Act 2023 purpose-limited data consent ledger."""
    __tablename__ = "consent_records"

    id = Column(Integer, primary_key=True, index=True)
    application_id = Column(Integer, ForeignKey("applications.id"), nullable=False, index=True)
    app_ref = Column(String(40), nullable=False, index=True)
    data_source = Column(String(60), nullable=False)     # Account Aggregator | Credit Bureau | CKYC/PAN/GSTN | CERSAI/RERA
    purpose = Column(String(220), nullable=False)
    retention_days = Column(Integer, default=1825)        # 5-year RBI PMLA retention
    status = Column(String(20), default="GRANTED")        # GRANTED | REVOKED
    granted_at = Column(DateTime(timezone=True), default=utcnow)
    revoked_at = Column(DateTime(timezone=True), nullable=True)

    application = relationship("Application", back_populates="consents")


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    application_id = Column(Integer, ForeignKey("applications.id"), nullable=True, index=True)
    doc_type = Column(String(40), default="bank_statement")
    filename = Column(String(200), nullable=False)
    stored_path = Column(String(300), nullable=False)
    file_size_bytes = Column(Integer, default=0)
    file_sha256 = Column(String(64), nullable=False, index=True)
    uploaded_at = Column(DateTime(timezone=True), default=utcnow)

    parse_status = Column(String(30), default="PENDING")
    txn_count = Column(Integer, default=0)
    balance_mismatch_count = Column(Integer, default=0)
    metadata_tamper_flag = Column(Boolean, default=False)
    stealth_math_tamper_flag = Column(Boolean, default=False)
    overall_tamper_flag = Column(Boolean, default=False)
    pdf_producer = Column(String(200), default="")
    pdf_creator = Column(String(200), default="")
    creation_date = Column(String(80), default="")
    mod_date = Column(String(80), default="")
    forensics_json = Column(JSON, default=dict)
    extracted_summary_json = Column(JSON, default=dict)

    application = relationship("Application", back_populates="documents")
    transactions = relationship("BankTransaction", back_populates="document", cascade="all, delete-orphan")


class BankTransaction(Base):
    __tablename__ = "bank_transactions"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False, index=True)
    row_index = Column(Integer, nullable=False)
    txn_date = Column(String(30), default="")
    description = Column(String(240), default="")
    debit = Column(Float, default=0.0)
    credit = Column(Float, default=0.0)
    stated_balance = Column(Float, default=0.0)
    expected_balance = Column(Float, nullable=True)
    balance_delta = Column(Float, default=0.0)
    is_math_mismatch = Column(Boolean, default=False)
    category = Column(String(30), default="OTHER")

    document = relationship("Document", back_populates="transactions")


class ConnectorLog(Base):
    __tablename__ = "connector_logs"

    id = Column(Integer, primary_key=True, index=True)
    application_id = Column(Integer, ForeignKey("applications.id"), nullable=False, index=True)
    connector_name = Column(String(50), nullable=False)
    mode = Column(String(20), default="SANDBOX_ADAPTER")
    status = Column(String(20), default="SUCCESS")
    latency_ms = Column(Float, default=0.0)
    payload_sha256 = Column(String(64), default="")
    summary = Column(String(260), default="")
    response_json = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    application = relationship("Application", back_populates="connector_logs")


class ReviewAction(Base):
    __tablename__ = "review_actions"

    id = Column(Integer, primary_key=True, index=True)
    application_id = Column(Integer, ForeignKey("applications.id"), nullable=False, index=True)
    reviewer_name = Column(String(80), nullable=False)
    previous_outcome = Column(String(20), nullable=False)
    new_outcome = Column(String(20), nullable=False)
    notes = Column(Text, nullable=False)
    video_pd_completed = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    application = relationship("Application", back_populates="review_actions")


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(String(50), unique=True, nullable=False, index=True)
    app_ref = Column(String(40), nullable=True, index=True)
    event_type = Column(String(50), nullable=False, index=True)
    policy_version_tag = Column(String(40), default="")
    model_version = Column(String(40), default="pramaan-scorecard")
    actor = Column(String(80), default="SYSTEM_DAG")
    payload_sha256 = Column(String(64), nullable=False)
    prev_chain_hash = Column(String(64), nullable=False)
    chain_hash = Column(String(64), nullable=False, index=True)
    details_json = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True)
