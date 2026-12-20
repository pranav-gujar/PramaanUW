"""Seed initial Master Policy, sample PDFs, and 44 realistic historical HHFL HL/LAP applications.

Having 44 real persisted applications in SQLite makes:
- Overview KPIs & Portfolio Mix charts live & grounded
- Policy Studio Shadow Impact Simulation immediately impressive (real cases flip!)
- Smart Refer Queue populated with realistic exception packets
- Live DB Collision Graph trigger genuinely against an existing record (`CERSAI-SEED-DUP-001`)
"""

import random
from sqlalchemy.orm import Session

from app.config import DEFAULT_POLICY_CONFIG, SAMPLE_DOCS_DIR
from app.engine.audit import append_audit_event
from app.engine.auth import hash_password
from app.engine.orchestrator import execute_underwriting
from app.models import Application, PolicyProposal, PolicyVersion, User
from app.sample_generator import generate_all_sample_pdfs
from app.schemas import ApplicationInput

INDIAN_NAMES = [
    ("Priya Sharma", "Female"), ("Rajesh Patel", "Male"), ("Ananya Deshmukh", "Female"),
    ("Vikram Nair", "Male"), ("Kavita Joshi", "Female"), ("Suresh Reddy", "Male"),
    ("Neha Gupta", "Female"), ("Amit Tiwari", "Male"), ("Pooja Iyer", "Female"),
    ("Deepak Verma", "Male"), ("Meera Krishnan", "Female"), ("Arjun Malhotra", "Male"),
    ("Swati Kulkarni", "Female"), ("Manish Agarwal", "Male"), ("Divya Menon", "Female"),
    ("Sanjay Chaudhary", "Male"), ("Ritu Kapoor", "Female"), ("Prakash Jain", "Male"),
    ("Bhavna Chauhan", "Female"), ("Nitin Bansal", "Male"), ("Shalini Rao", "Female"),
    ("Harshvardhan Joshi", "Male"), ("Rekha Pawar", "Female"), ("Gaurav Mehta", "Male"),
    ("Komal Singh", "Female"), ("Vivek Dubey", "Male"), ("Sneha Bhosale", "Female"),
    ("Rohan Bhatia", "Male"), ("Nandini Pillai", "Female"), ("Kishore Thakur", "Male"),
    ("Aarti Saxena", "Female"), ("Dinesh Saini", "Male"), ("Tanvi Gokhale", "Female"),
    ("Mahesh Yadav", "Male"), ("Shruti Patwardhan", "Female"), ("Alok Mishra", "Male"),
    ("Pallavi Kamath", "Female"), ("Tarun Arora", "Male"), ("Jyoti Tiwari", "Female"),
    ("Naveen Kumar", "Male"), ("Rashmi Hegde", "Female"), ("Omkar Shinde", "Male"),
    ("Seema Bhandari", "Female"), ("Ashish Goyal", "Male"),
]

CITIES = [
    ("Pune", "tier2"), ("Jaipur", "tier2"), ("Indore", "tier2"), ("Lucknow", "tier2"),
    ("Surat", "tier2"), ("Nashik", "tier3"), ("Nagpur", "tier2"), ("Bhopal", "tier2"),
    ("Delhi", "tier1"), ("Mumbai", "tier1"), ("Bengaluru", "tier1"), ("Ahmedabad", "tier1"),
    ("Udaipur", "tier3"), ("Kota", "tier3"), ("Gwalior", "tier3"), ("Jodhpur", "tier3"),
]


async def seed_database_if_empty(db: Session):
    # Ensure sample PDFs exist on disk
    if not (SAMPLE_DOCS_DIR / "stealth_math_tampered_surat.pdf").exists():
        generate_all_sample_pdfs()

    # Seed 3 RBAC demo accounts (real salted PBKDF2 hashes in SQLite)
    demo_users = [
        ("borrower@demo.in", "Aarav Kulkarni", "9822014567", "borrower", "Borrower@123"),
        ("officer@pramaanuw.in", "Meera Deshmukh", "9820011223", "officer", "Officer@123"),
        ("admin@pramaanuw.in", "Vikram Joshi", "9820099887", "admin", "Admin@123"),
    ]
    borrower_user = None
    for email, full_name, phone, role, raw_pw in demo_users:
        u = db.query(User).filter(User.email == email).first()
        if not u:
            salt, h = hash_password(raw_pw)
            u = User(email=email, full_name=full_name, phone=phone, role=role, password_salt=salt, password_hash=h)
            db.add(u)
            db.commit()
            db.refresh(u)
        if role == "borrower":
            borrower_user = u

    # Ensure active Policy baseline exists
    pol = db.query(PolicyVersion).filter(PolicyVersion.version_tag == "HHFL-FY26").first()
    if not pol:
        pol = PolicyVersion(
            version_tag="HHFL-FY26",
            name="Hero Housing Finance Master Credit Policy",
            description="Baseline credit policy calibrated to HHFL disclosures & RBI HFC Directions (incl. ₹10L stamp-duty exception).",
            config_json=DEFAULT_POLICY_CONFIG,
            is_active=True,
            created_by="Credit Policy Committee",
            approved_by="Risk Head",
        )
        db.add(pol)
        db.flush()
        append_audit_event(
            db=db,
            event_type="POLICY_PUBLISHED",
            policy_version_tag=pol.version_tag,
            actor="CREDIT_COMMITTEE",
            details={"name": pol.name, "baseline": True},
        )
        db.commit()

    # Seed 1 pending Maker-Checker policy proposal for governance demo
    if db.query(PolicyProposal).count() == 0:
        db.add(
            PolicyProposal(
                proposal_ref="PROP-HHFL-001",
                name="Conservative LAP LTV Cap (Tier-3 Protection)",
                description="Reduce residential LAP LTV from 65% to 60% and raise min auto-approve CIBIL from 680 to 700 to guard GNPA.",
                proposed_config_json={**DEFAULT_POLICY_CONFIG, "lap_ltv_residential": 0.60, "min_cibil_auto_approve": 700},
                simulation_summary_json={"lap_ltv_residential": 0.60, "min_cibil_auto_approve": 700},
                status="PENDING",
                proposed_by="Meera Deshmukh",
                proposed_by_email="officer@pramaanuw.in",
            )
        )
        db.commit()

    # Seed realistic portfolio once
    existing_count = db.query(Application).count()
    if existing_count > 0:
        return

    rng = random.Random(2026)
    for idx, (name, gender) in enumerate(INDIAN_NAMES):
        city, tier = rng.choice(CITIES)
        segment = "senp" if rng.random() < 0.61 else "salaried"
        product = "LAP" if rng.random() < 0.34 else "HL"
        col_type = rng.choices(
            ["rera_flat", "freehold", "society_patta", "gram_panchayat", "lal_dora"],
            weights=[30, 34, 16, 12, 8],
        )[0]
        if product == "LAP" and col_type == "rera_flat":
            col_type = "freehold"

        prop_val = rng.choice([950_000, 1_850_000, 2_400_000, 3_100_000, 3_800_000, 4_600_000, 6_200_000])
        hc_approx = {"rera_flat": 0.0, "freehold": 0.03, "society_patta": 0.08, "gram_panchayat": 0.12, "lal_dora": 0.15}[col_type]
        if product == "HL":
            slab_max = 0.85 if prop_val <= 3_300_000 else 0.75
            safe_ltv = max(0.45, slab_max * (1.0 - hc_approx) - 0.08)
            ltv_target = rng.uniform(0.45, safe_ltv) if idx % 7 != 0 else rng.uniform(safe_ltv + 0.06, safe_ltv + 0.18)
        else:
            safe_ltv = max(0.35, 0.60 * (1.0 - hc_approx) - 0.06)
            ltv_target = rng.uniform(0.35, safe_ltv) if idx % 7 != 0 else rng.uniform(safe_ltv + 0.06, safe_ltv + 0.16)
        loan_amt = round(prop_val * ltv_target, -4)
        income = round(max(42_000, (loan_amt / (28 if product == "HL" else 20)) * rng.uniform(1.10, 1.60)), -3)
        existing_emi = round(income * rng.uniform(0.0, 0.14), -2)
        cibil = rng.choices(
            [rng.randint(755, 840), rng.randint(695, 754), rng.randint(645, 694), rng.randint(560, 620)],
            weights=[58, 25, 11, 6],
        )[0]
        dpd = 0 if cibil >= 705 else rng.choices([0, 15, 30, 60, 90], weights=[68, 14, 10, 5, 3])[0]
        bounces = 0 if cibil >= 700 else rng.choices([0, 1, 2], weights=[78, 16, 6])[0]
        cash_pct = rng.uniform(4, 12) if segment == "salaried" else rng.uniform(8, 34)
        avm_val = round(prop_val * rng.uniform(1.02, 1.14), -3)
        age = rng.randint(26, 40)
        tenure = rng.choice([180, 216, 240]) if product == "HL" else rng.choice([96, 120, 144])
        # Guarantee one known collateral asset ID for live collision-fraud demo!
        col_id = "CERSAI-SEED-DUP-001" if idx == 0 else f"CERSAI-SEED-{idx+1:03d}"
        cersai_clear = True if idx != 38 else False
        ver_inc = round(income * rng.uniform(0.92, 1.08), -2)
        if idx == 41:
            ver_inc = round(income * 0.68, -2)  # realistic income inflation reject

        inp = ApplicationInput(
            applicant_name=name,
            pan=f"{chr(65 + idx % 26)}BCPK{1000 + idx}{chr(65 + (idx * 3) % 26)}",
            phone=f"98{idx+10:02d}{rng.randint(100000, 999999)}",
            email=f"{name.lower().replace(' ', '.')}@example.in",
            age=age,
            gender=gender,
            city=city,
            city_tier=tier,
            segment=segment,
            vintage_months=rng.randint(18, 120) if segment == "salaried" else rng.randint(24, 150),
            employer_or_business="Regional Enterprise" if segment == "senp" else "Private Ltd Corp",
            device_fingerprint=f"DEV-SEED-{idx+1:03d}",
            product_type=product,
            loan_amount=loan_amt,
            tenure_months=tenure,
            declared_monthly_income=income,
            existing_monthly_emi=existing_emi,
            declared_gst_monthly_turnover=round(income * rng.uniform(4.5, 7.5), -3) if segment == "senp" else 0.0,
            collateral_asset_id=col_id,
            collateral_type=col_type,
            property_use="commercial" if (product == "LAP" and idx % 5 == 0) else "residential",
            property_agreement_value=prop_val,
            stamp_duty_registration=round(prop_val * 0.065, -2),
            property_city=city,
            aa_consent_granted=True,
            cibil_score_override=cibil,
            dpd_12m_override=dpd,
            enquiries_6m_override=rng.randint(0, 5),
            cersai_clear_override=cersai_clear,
            avm_value_override=avm_val,
            aa_verified_income_override=ver_inc,
            aa_abb_override=round(income * rng.uniform(1.3, 3.1), -2),
            aa_bounces_override=bounces,
            aa_cash_deposit_pct_override=round(cash_pct, 1),
        )
        # Generate PDFs only for first 8 seeded rows to keep initial startup snappy;
        # all API downloads lazily regenerate PDFs if missing!
        await execute_underwriting(
            db,
            inp,
            is_seeded=True,
            generate_pdfs=(idx < 6),
            owner_user_id=(borrower_user.id if (borrower_user and idx in (0, 2)) else None),
        )
