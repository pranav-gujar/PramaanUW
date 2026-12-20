from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class RegisterInput(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=120)
    phone: str = Field("", max_length=20)
    password: str = Field(..., min_length=6, max_length=100)


class LoginInput(BaseModel):
    email: str = Field(..., min_length=4, max_length=120)
    password: str = Field(..., min_length=4, max_length=100)


class ApplicationInput(BaseModel):
    applicant_name: str = Field(..., min_length=2, max_length=120)
    pan: str = Field(..., min_length=5, max_length=16)
    phone: str = Field(..., min_length=8, max_length=20)
    email: str = ""
    age: int = Field(..., ge=18, le=75)
    gender: Literal["Male", "Female", "Other", "Undisclosed"] = "Undisclosed"
    pincode: str = ""
    state: str = ""
    bank_ifsc: str = ""
    bank_name: str = ""
    bank_branch: str = ""
    city: str = Field(..., min_length=2, max_length=60)
    city_tier: Literal["tier1", "tier2", "tier3"] = "tier2"
    segment: Literal["salaried", "senp"] = "salaried"
    vintage_months: int = Field(..., ge=0, le=600)
    employer_or_business: str = ""
    device_fingerprint: str = ""
    dsa_code: str = "DIRECT"

    product_type: Literal["HL", "LAP"] = "HL"
    loan_purpose: Literal[
        "home_purchase", "self_construction", "balance_transfer", "home_extension", "lap"
    ] = "home_purchase"
    first_home_pmay_flag: bool = True
    existing_lender_rate_pct: Optional[float] = Field(None, ge=5.0, le=28.0)
    loan_amount: float = Field(..., gt=50_000, le=50_000_000)
    tenure_months: int = Field(..., ge=12, le=360)
    declared_monthly_income: float = Field(..., gt=5_000)
    existing_monthly_emi: float = Field(0.0, ge=0.0)
    declared_gst_monthly_turnover: float = Field(0.0, ge=0.0)

    collateral_asset_id: str = Field(..., min_length=3, max_length=64)
    collateral_type: Literal[
        "rera_flat", "freehold", "society_patta", "gram_panchayat", "lal_dora"
    ] = "freehold"
    property_use: Literal["residential", "commercial"] = "residential"
    property_agreement_value: float = Field(..., gt=100_000)
    stamp_duty_registration: float = Field(0.0, ge=0.0)
    property_city: str = ""

    aa_consent_granted: bool = True
    dpdp_consent_accepted: bool = True
    uploaded_document_id: Optional[int] = None
    cibil_score_override: Optional[int] = Field(None, ge=300, le=900)
    dpd_12m_override: Optional[int] = Field(None, ge=0, le=360)
    enquiries_6m_override: Optional[int] = Field(None, ge=0, le=30)
    bureau_settled_override: Optional[bool] = None
    cersai_clear_override: Optional[bool] = None
    rera_verified_override: Optional[bool] = None
    avm_value_override: Optional[float] = None
    aa_verified_income_override: Optional[float] = None
    aa_abb_override: Optional[float] = None
    aa_bounces_override: Optional[int] = None
    aa_cash_deposit_pct_override: Optional[float] = None
    supersedes_app_ref: Optional[str] = None


class ReviewActionInput(BaseModel):
    reviewer_name: str = Field("Credit Officer", min_length=2, max_length=80)
    new_outcome: Literal["APPROVE", "REJECT", "REFER"]
    notes: str = Field(..., min_length=5, max_length=1500)
    video_pd_completed: bool = False


class PolicyUpdateInput(BaseModel):
    name: str = Field(..., min_length=3, max_length=160)
    description: str = ""
    created_by: str = "Credit Policy Committee"
    config: Dict[str, Any]


class ProposalDecisionInput(BaseModel):
    decision: Literal["APPROVE", "REJECT"]
    remarks: str = Field("", max_length=500)


class RuntimeToggleInput(BaseModel):
    simulate_bureau_timeout: Optional[bool] = None
    simulate_cersai_delay: Optional[bool] = None
    simulate_aa_fallback_pdf: Optional[bool] = None


class DemoPreset(BaseModel):
    id: str
    title: str
    badge: str
    badge_tone: str
    subtitle: str
    sample_doc_filename: Optional[str] = None
    payload: ApplicationInput
