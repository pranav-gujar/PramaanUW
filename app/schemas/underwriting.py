from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


LoanProduct = Literal["HOME_LOAN", "LAP"]
EmploymentType = Literal["SALARIED", "SELF_EMPLOYED_SENP"]
PropertyType = Literal["RESIDENTIAL_FLAT", "INDEPENDENT_HOUSE", "COMMERCIAL_SHOP", "MIXED_USE"]
CityTier = Literal["TIER_1", "TIER_2", "TIER_3"]
DecisionOutcome = Literal["APPROVE", "REFER", "REJECT"]


class LoanApplicationRequest(BaseModel):
    application_id: str = Field(default="HHFL-2026-0001")
    applicant_name: str = Field(..., min_length=2)
    age: int = Field(..., ge=18, le=80)
    gender_for_offline_audit_only: Optional[str] = Field(
        default=None,
        description="Never passed to risk model or policy rules; stored only for aggregate fairness audits."
    )
    pan_number: str = Field(..., pattern=r"^[A-Z]{5}[0-9]{4}[A-Z]{1}$")
    aadhaar_last4: str = Field(..., pattern=r"^[0-9]{4}$")
    phone: str = Field(..., pattern=r"^[0-9]{10}$")
    city: str
    city_tier: CityTier = "TIER_2"
    pincode: str = Field(..., pattern=r"^[0-9]{6}$")

    loan_product: LoanProduct = "HOME_LOAN"
    employment_type: EmploymentType = "SALARIED"
    requested_loan_amount: float = Field(..., gt=100000, description="INR")
    requested_tenure_months: int = Field(..., ge=12, le=360)
    declared_monthly_income: float = Field(..., gt=5000, description="Net monthly income / business surplus INR")
    existing_monthly_emis: float = Field(default=0.0, ge=0.0)
    employment_vintage_months: int = Field(..., ge=0)

    property_type: PropertyType = "RESIDENTIAL_FLAT"
    declared_property_value: float = Field(..., gt=200000)
    stamp_duty_and_registration: float = Field(default=0.0, ge=0.0)
    property_id_cersai_ref: str = Field(default="CERSAI-MH-882190")
    rera_id: Optional[str] = Field(default="P52100045123")
    property_age_years: int = Field(default=3, ge=0, le=80)

    # Connector / Simulation overrides for demo & testing
    scenario_key: Optional[str] = None
    cibil_score_override: Optional[int] = Field(default=None, ge=300, le=900)
    aa_monthly_credit_override: Optional[float] = Field(default=None, ge=0.0)
    aa_emi_bounces_override: Optional[int] = Field(default=None, ge=0)
    aa_cash_deposit_ratio_override: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    avm_value_override: Optional[float] = Field(default=None, gt=0.0)
    cersai_prior_lien_override: Optional[bool] = None
    duplicate_device_flag_override: Optional[bool] = None
    sample_pdf_mode: Literal["CLEAN", "TAMPERED", "NONE"] = "NONE"


class ConnectorTelemetry(BaseModel):
    source_name: str
    standard: str
    status: Literal["VERIFIED", "WARNING", "FAILED"]
    latency_ms: float
    payload_hash: str
    summary: str


class AACashflowMetrics(BaseModel):
    avg_monthly_inflow: float
    avg_monthly_outflow: float
    avg_monthly_surplus: float
    average_bank_balance: float
    upi_gst_digital_share: float
    cash_deposit_ratio: float
    emi_bounce_count_12m: int
    income_volatility_cv: float
    reconciled_monthly_income: float
    income_gap_pct: float


class PolicyRuleResult(BaseModel):
    rule_id: str
    category: Literal["NHB_RBI_REGULATORY", "INTERNAL_CREDIT_POLICY", "COLLATERAL_CAP"]
    description: str
    measured_value: str
    threshold: str
    status: Literal["PASS", "WARN", "FAIL"]


class PolicyEvaluation(BaseModel):
    eligible: bool
    hard_fail_reasons: List[str]
    refer_triggers: List[str]
    applicable_ltv_cap: float
    computed_ltv: float
    max_loan_by_ltv: float
    applicable_foir_cap: float
    computed_foir: float
    dscr: Optional[float] = None
    max_loan_by_income: float
    recommended_max_loan: float
    estimated_emi_at_base_rate: float
    age_at_maturity: int
    rules: List[PolicyRuleResult]


class FraudSignal(BaseModel):
    check_id: str
    check_name: str
    severity: Literal["CLEAR", "LOW", "MEDIUM", "CRITICAL"]
    detail: str


class FraudAMLResult(BaseModel):
    kyc_verified: bool
    aml_sanctions_status: Literal["CLEAR", "REVIEW", "HIT"]
    aml_risk_category: Literal["LOW", "MEDIUM", "HIGH"]
    document_tamper_detected: bool
    pdf_metadata_findings: Dict[str, Any]
    income_tamper_flag: bool
    collusion_graph_flag: bool
    fraud_risk_score: float = Field(..., ge=0.0, le=100.0)
    signals: List[FraudSignal]


class PropertyAssessment(BaseModel):
    declared_property_value: float
    avm_estimated_value: float
    avm_confidence: float
    conservative_assessed_value: float
    avm_deviation_pct: float
    cersai_encumbrance_clear: bool
    rera_verified: bool
    legal_title_status: Literal["CLEAR", "ENCUMBERED", "MANUAL_LEGAL_REVIEW"]
    collateral_haircut_pct: float
    valuation_method: str


class FeatureContribution(BaseModel):
    feature: str
    label: str
    raw_value: str
    points_impact: float
    log_odds_impact: float
    direction: Literal["FAVORABLE", "ADVERSE", "NEUTRAL"]


class RiskScoreResult(BaseModel):
    model_version: str
    score: int = Field(..., ge=300, le=900)
    probability_of_default: float
    risk_band: Literal["A", "B", "C", "D", "E"]
    recommended_interest_rate_pct: float
    feature_contributions: List[FeatureContribution]
    top_positive_drivers: List[str]
    top_adverse_drivers: List[str]
    challenger_pd: float
    challenger_agreement: bool


class KeyFactStatement(BaseModel):
    kfs_reference_id: str
    lender_name: str = "Hero Housing Finance Ltd. (Simulated Engine)"
    loan_product: str
    sanctioned_amount_inr: float
    tenure_months: int
    interest_rate_pa_pct: float
    interest_type: str = "Floating (Repo-Linked Benchmark + Spread)"
    processing_fee_inr: float
    legal_technical_fee_inr: float
    total_upfront_charges_inr: float
    net_disbursed_amount_inr: float
    monthly_emi_inr: float
    total_interest_payable_inr: float
    total_amount_payable_inr: float
    effective_apr_pct: float
    cooling_off_period_days: int = 3
    penal_charges_disclosure: str
    grievance_officer_contact: str


class ComplianceResult(BaseModel):
    nhb_rbi_compliant: bool
    fair_practices_compliant: bool
    kyc_aml_compliant: bool
    protected_attributes_excluded: bool = True
    checks: List[str]
    kfs: Optional[KeyFactStatement] = None
    borrower_decision_notice: str
    borrower_decision_notice_hi: str


class StageTiming(BaseModel):
    stage_number: int
    stage_name: str
    status: Literal["COMPLETED", "FLAGGED", "BLOCKED"]
    latency_ms: float
    summary: str


class AuditRecord(BaseModel):
    audit_id: str
    timestamp_utc: str
    engine_version: str
    policy_version: str
    model_version: str
    input_payload_sha256: str
    external_sources_hashes: Dict[str, str]
    decision_sha256: str
    chain_hash_sha256: str
    stp_automated: bool
    decision_outcome: DecisionOutcome
    reason_codes: List[str]


class UnderwritingDecisionResponse(BaseModel):
    application_id: str
    decision: DecisionOutcome
    stp_mode: Literal["HUMANLESS_STP", "EXCEPTION_REFER"]
    total_latency_ms: float
    sanctioned_loan_amount: float
    recommended_tenure_months: int
    recommended_roi_pct: float
    estimated_emi: float
    primary_reasons: List[str]
    refer_exception_packet: Optional[List[str]] = None

    stage_timings: List[StageTiming]
    connectors: List[ConnectorTelemetry]
    aa_cashflow: AACashflowMetrics
    policy: PolicyEvaluation
    fraud_aml: FraudAMLResult
    property_assessment: PropertyAssessment
    risk_score: RiskScoreResult
    compliance: ComplianceResult
    audit_record: AuditRecord

