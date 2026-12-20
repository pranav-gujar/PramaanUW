from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # d:\Pranav\I Hack\pramaanuw
BACKEND_DIR = BASE_DIR / "backend"
DATA_DIR = BACKEND_DIR / "runtime_data"
UPLOAD_DIR = DATA_DIR / "uploads"
GENERATED_PDF_DIR = DATA_DIR / "generated_pdfs"
SAMPLE_DOCS_DIR = BASE_DIR / "sample_docs"
ARTIFACTS_DIR = BACKEND_DIR / "app" / "ml" / "artifacts"
DB_PATH = DATA_DIR / "pramaanuw_app.db"

for d in (DATA_DIR, UPLOAD_DIR, GENERATED_PDF_DIR, SAMPLE_DOCS_DIR, ARTIFACTS_DIR):
    d.mkdir(parents=True, exist_ok=True)

DATABASE_URL = f"sqlite:///{DB_PATH.as_posix()}"

# Real Hero Housing Finance (HHFL) FY26 public portfolio & product benchmarks
HHFL_BENCHMARKS = {
    "aum_crore": 7415,
    "disbursements_crore": 2181,
    "avg_ticket_lakh": 20.6,
    "branches": 96,
    "states": 12,
    "customers": 51289,
    "senp_share_pct": 61.0,
    "salaried_share_pct": 39.0,
    "hl_share_pct": 66.0,
    "lap_share_pct": 34.0,
    "gnpa_fy26_pct": 2.17,
    "gnpa_fy25_pct": 1.70,
    "credit_rating": "CRISIL/ICRA AA+ (Stable)",
    "existing_tat_hours": "48–72 hrs",
    "legacy_tat_days": "10 days",
    "existing_stack": ["Perfios + AA", "Vaultedge OCR", "VideoCX Video PD", "Hero Saarthi / Humrahi"],
    "hl_rate_range_pct": [9.25, 16.75],
    "lap_rate_range_pct": [11.00, 24.00],
    "fee_pct_salaried": 1.0,
    "fee_pct_other": 3.0,
    "login_fee_inr": 5000,
    "gst_pct": 18.0,
}

# Default HHFL Master Credit Policy (persisted into PolicyVersion table on startup)
DEFAULT_POLICY_CONFIG = {
    "policy_name": "HHFL Master Credit Policy — FY26 Baseline",
    "hl_ltv_up_to_30l": 0.90,
    "hl_ltv_30l_to_75l": 0.80,
    "hl_ltv_above_75l": 0.75,
    "stamp_duty_exception_limit_inr": 1_000_000,  # RBI HFC Directions EWS/LIG <= Rs 10L
    "lap_ltv_residential": 0.65,
    "lap_ltv_commercial": 0.55,
    "foir_cap_low_income": 0.50,      # <= Rs 50k/mo
    "foir_cap_mid_income": 0.55,      # Rs 50k - 1L/mo
    "foir_cap_high_income": 0.60,     # > Rs 1L/mo
    "lap_foir_cap": 0.55,
    "senp_dscr_target": 1.25,
    "senp_dscr_hard_floor": 1.05,
    "min_cibil_auto_approve": 680,
    "min_cibil_hard_reject": 600,
    "max_dpd_12m_auto_approve": 29,
    "max_dpd_12m_hard_reject": 89,
    "min_vintage_salaried_months": 12,
    "min_vintage_senp_months": 24,
    "max_tenure_hl_salaried_months": 360,
    "max_tenure_hl_senp_months": 300,
    "max_tenure_lap_months": 180,
    "max_age_maturity_salaried": 60,
    "max_age_maturity_senp": 65,
    "income_mismatch_refer_pct": 15.0,
    "income_mismatch_reject_pct": 25.0,
    "cash_deposit_edd_pct": 45.0,
    "pd_approve_cutoff": 0.055,       # Band A/B auto-approve ceiling
    "pd_refer_cutoff": 0.16,          # Band C/D smart-refer ceiling; above = Band E reject
    "challenger_divergence_refer": 0.08,
    "video_pd_score_threshold": 755,  # Trigger VideoCX-style PD for SENP below this scorecard score
    "collateral_haircuts": {
        "rera_flat": 0.00,
        "freehold": 0.03,
        "society_patta": 0.08,
        "gram_panchayat": 0.12,
        "lal_dora": 0.15,
    },
    "tier_haircuts": {
        "tier1": 0.00,
        "tier2": 0.02,
        "tier3": 0.05,
    },
    "commercial_extra_haircut": 0.05,
    "ltv_edge_tolerance": 0.05,       # Up to +5% LTV breach -> Smart Refer w/ reduced loan recommendation
    "foir_edge_tolerance": 0.06,      # Up to +6% FOIR breach -> Smart Refer
    "hl_base_rate_pct": 9.25,
    "lap_base_rate_pct": 11.25,
    "pricing_spreads_bps": {
        "A": 0,
        "B": 85,
        "C": 195,
        "D": 325,
        "E": 450,
    },
    "cooling_off_days": 3,
}

# Watchlist for PMLA / PEP / Sanctions fuzzy screening (sandbox list for demo)
SANCTIONS_PEP_WATCHLIST = [
    {"name": "Vikramaditya Mehta", "category": "PEP_DOMESTIC", "list": "FIU-IND PEP Registry (Sandbox)"},
    {"name": "Rajeshwar Singhania", "category": "UN_SANCTIONS", "list": "UNSC Consolidated (Sandbox)"},
    {"name": "Harishchandra Choksi", "category": "PMLA_WATCH", "list": "ED / PMLA Lookout (Sandbox)"},
    {"name": "Farooq Mansoori", "category": "PEP_ASSOCIATE", "list": "Domestic PEP Associate (Sandbox)"},
    {"name": "Surekha Deshpande", "category": "PEP_DOMESTIC", "list": "State Exposed Person (Sandbox)"},
]

# Runtime feature toggles (e.g. live bureau outage simulation for demo)
RUNTIME_STATE = {
    "simulate_bureau_timeout": False,
    "simulate_cersai_delay": False,
    "simulate_aa_fallback_pdf": False,
}
