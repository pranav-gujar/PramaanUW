<div align="center">
  <img src="frontend/public/pramaanuw-logo.png" alt="PramaanUW Logo" width="84" />
  <h1>PramaanUW</h1>
  <p><strong>Autonomous, Regulator-Compliant Mortgage Underwriting &amp; Governance Portal</strong></p>
  <p>Built for the <strong>Hero Housing Fintech Challenge — i-Hack, E-Summit '26 (IIT Bombay)</strong> · Problem Statement 2</p>
  <p><strong>Team:</strong> PGT Technologies &nbsp;|&nbsp; <strong>Developer:</strong> Pranav Gujar (Solo Developer)</p>
  <p><strong>Live Deployed Portal:</strong> <a href="https://pramaanuw.onrender.com/">https://pramaanuw.onrender.com/</a> &nbsp;|&nbsp; <strong>API Docs:</strong> <a href="https://pramaanuw.onrender.com/docs">/docs</a></p>
</div>

---

## Executive Summary

Hero Housing Finance Limited (HHFL) operates under its **"Human at Heart, Digital by Design"** philosophy (*Project Dhruv Tara*) and has already reduced loan turnaround time from ~10 days down to **48–72 hours** using point tools like **Perfios + Account Aggregator**, **Vaultedge OCR**, and **VideoCX.io Video PD**.

**PramaanUW** is the unifying **decision, forensics, compliance, and governance layer** engineered around HHFL's real FY26 portfolio (**₹7,415 Cr AUM**, **₹20.6L avg ticket**, **~61% self-employed**, **~34% LAP**, **96 branches across 12 states**, **GNPA 1.7% → 2.17%**). It turns disconnected checks into instant, auditable, GNPA-safe Straight-Through Processing (STP) — covering both **Home Loans** and **Loan Against Property**.

---

## Complete Coverage of Problem Statement 2 (All 8 Requirements)

| PS2 Requirement | Implementation in PramaanUW |
| :--- | :--- |
| **1. Integrate Data Sources** | Concurrent async orchestration for Account Aggregator/Perfios, CIBIL/CRIF, CKYC/PAN/GSTN/EPFO, CERSAI/RERA/AVM, Vaultedge OCR, and VideoCX triggers — plus **live India Post PIN Code & Razorpay IFSC lookups** and circuit-breaker timeout fallback |
| **2. Eligibility & Policy** | Real-time Home Loan vs LAP rules (90/80/75% HL & 65/55% LAP LTV slabs, **₹10L EWS/LIG stamp-duty exception**, FOIR, SENP Cash-Flow DSCR ≥ 1.25x, age/tenure, vintage) — editable live via **No-Code Policy Studio** |
| **3. Fraud Detection & KYC/AML** | Real `pdfplumber` + `PyMuPDF` parsing with metadata checks **plus stealth running-balance arithmetic verification** (catches edits even when PDF metadata is stripped!), income reconciliation, PMLA/PEP fuzzy screening, and a **live visual Fraud Network Graph** across SQLite records |
| **4. Risk Scoring** | Calibrated Logistic Credit Scorecard (`300–900`, `ROC-AUC 0.8682`, `KS 57.07%`, `Brier 0.1212`) with exact additive point attribution (zero black-box error) paired with a Monotonic `HistGradientBoostingClassifier` challenger guard |
| **5. Documents & Property** | Same-flow digital PDF ingestion + CERSAI/RERA checks + **HHFL non-standard collateral classes** (`RERA Flat`, `Freehold`, `Society Patta`, `Gram Panchayat`, `Lal Dora`) with dynamic routing (`DIGITAL_AVM` / `HYBRID_DESK` / `LEGAL_TECH_REFER`) |
| **6. Compliance Checks** | Consolidated RBI HFC Directions, **April 2024 KFS Circular** (Newton-Raphson IRR-computed Effective APR, cooling-off window, no hidden fees), **RBI Floating-Rate Repo-Hike Stress Test** (`+0/+100/+200/+250 bps`), Fair Practices Code EN/HI notices, **DPDP Act 2023 Consent Ledger** (with live revocation), and Fair Lending Audit (**DI = 0.962**) |
| **7. Instant Decisioning** | Real-time 3-way routing (`Approved` / `Under Review` / `Declined`), confidence-gated **VideoCX Video PD trigger**, **Interactive "Path to Approval" live flip simulator**, plus **Loan Purpose Intelligence** (PMAY-U 2.0 subsidy, Balance Transfer savings, Self-Construction milestone tranches) |
| **8. Explainability & Governance** | Additive feature attribution, rule-by-rule trace, **Co-Lending 80:20 Dual-Policy Router**, **Maker-Checker policy governance** (Credit Officer proposes → Risk Head approves), **1-click CAM PDF**, **SHA-256 hash-chained Audit History** with live integrity verifier & JSON/CSV regulatory exports |

---

## Standout Innovations Beyond Standard Underwriting Engines

1. **Stealth PDF Tamper Forensics (Beyond Metadata):** Verifies `Previous Balance − Debit + Credit = Stated Balance` on every single extracted transaction row — catches forged statements even when an attacker strips `iLovePDF`/`Canva` metadata.
2. **Interactive Counterfactual "Path to Approval":** Instead of losing borderline customers to a flat decline, computes exact adjustments (down payment, tenure extension, co-applicant income, EMI pre-closure) and lets borrowers/officers **simulate the flip live (`Under Review → Approved`)** before submitting a revised application.
3. **RBI Co-Lending (80:20) Dual-Policy Router:** Evaluates every loan simultaneously against HHFL's internal policy *and* two Partner Bank CLM templates (PSU PSL Home Loan & Private Bank HL/LAP) — showing exact **80:20 funding split, capital freed, blended ROI, and borrower EMI savings**.
4. **HHFL Product Suite Intelligence:** Built-in **PMAY-U 2.0 Interest Subsidy estimator**, **Balance Transfer savings & break-even calculator**, and **Self-Construction 4-stage milestone tranche schedule** (25% / 25% / 30% / 20%).
5. **Branch & City Risk Early-Warning Monitor:** Live micro-market aggregation across cities highlighting exposure, average PD %, fraud/tamper hits, and automatic action alerts (`High Alert` / `Watch` / `Healthy`) to protect GNPA.
6. **Maker-Checker Policy Studio & Impact Preview:** Credit Officers propose policy changes and run live portfolio impact previews (*Approve %, STP %, Video Call %, Avg Approved PD delta, exact flipped applications*) before the Risk Head activates them.
7. **DPDP Act 2023 Consent Ledger + Strict RBAC:** Real `PBKDF2-SHA256` salted authentication, DB-backed sessions, borrower self-registration, ownership-enforced PDF downloads (zero IDOR), and live consent revocation.
8. **Official Branded PDF Suite:** One-click generation of **RBI Key Fact Statement (KFS) PDF**, **Bilingual EN/HI Fair Practices Code Decision Notice PDF**, **Internal Credit Appraisal Memo (CAM) PDF**, plus **Full Amortization CSV** and **Signed Audit Bundle JSON/CSV**.

---

## Honest Disclosure: What Runs `LIVE` vs `Simulated External API`

| Component | Status | Notes |
| :--- | :---: | :--- |
| Auth / RBAC / Registration (SQLite + PBKDF2) | **LIVE** | Real salted hashes, session tokens, `401`/`403` guards |
| Bank Statement PDF Parser & Balance-Math Forensics | **LIVE** | `pdfplumber` + `PyMuPDF` on any uploaded tabular PDF |
| Policy Engine, Shadow Simulator & Maker-Checker | **LIVE** | Persisted versioned rules in SQLite |
| ML Scorecard, Challenger & Fairness Audit | **LIVE** | `scikit-learn`; trained on calibrated synthetic HFC data |
| Fraud Network Graph & DB Collision Checks | **LIVE** | Real cross-application graph over SQLite |
| Co-Lending 80:20, PMAY, BT & Construction Tranches | **LIVE** | Deterministic policy & financial math |
| Repo-Hike Stress Test & Amortization CSV | **LIVE** | Full month-by-month & year-by-year math |
| CAM, KFS (IRR APR) & EN/HI FPC PDFs | **LIVE** | Generated via pure-Python `ReportLab` |
| SHA-256 Hash-Chained Audit Ledger & Exports | **LIVE** | Real cryptographic chain + live tamper check |
| India Post PIN Code & Razorpay IFSC Lookups | **LIVE** | Free keyless public Indian APIs with offline fallback |
| Account Aggregator, CIBIL/CRIF, CKYC/GSTN, CERSAI/RERA, Vaultedge, VideoCX | **SANDBOX ADAPTER** | Licensed external APIs require HFC/NBFC credentials; pluggable async contracts with timeout fallback |

> **Training Data Disclosure:** Proprietary loan-level HFC default data is legally confidential under RBI & DPDP norms. The scorecard is trained on **16,000 transparently calibrated synthetic Indian HFC profiles** reflecting HHFL's public FY26 portfolio ratios (61% SENP, 34% LAP, ₹20.6L avg ticket, non-standard collateral). Protected attributes (`gender`, `religion`, `caste`) are strictly excluded from training and inference.

---

## Tech Stack

- **Backend:** Python 3.12 · FastAPI · Pydantic v2 · SQLAlchemy 2.0 (SQLite WAL mode, Postgres-ready) · `httpx`
- **Document & PDF Engine:** `pdfplumber` · `PyMuPDF` (`pymupdf`) · `ReportLab`
- **ML & Financial Math:** `scikit-learn` (Logistic Scorecard + Monotonic `HistGradientBoostingClassifier`) · `numpy` · `scipy`
- **Frontend:** React 18 · TypeScript · Vite · Tailwind CSS · Recharts · Lucide Icons (compiled to `frontend/dist` and served directly by FastAPI for single-process reliability)
- **Verification:** `pytest` (15 automated tests covering engines, RBAC/IDOR, PDFs, Co-Lending, PMAY/BT, Branch Monitor, audit integrity)

---

## Role-Based Demo Accounts

New borrowers can register directly via **Borrower Registration**. Three pre-seeded role accounts are also ready for quick exploration:

| Role | Email | Password | Access |
| :--- | :--- | :--- | :--- |
| **Borrower** | `borrower@demo.in` | `Borrower@123` | Apply, live PIN/IFSC, view *own* loans, KFS PDF, Path to Approval, DPDP revoke |
| **Credit Officer** | `officer@pramaanuw.in` | `Officer@123` | Dashboard, All Applications, Review Queue, Co-Lending, CAM PDF, *propose* policy changes |
| **Risk Head (Admin)** | `admin@pramaanuw.in` | `Admin@123` | Full governance incl. Maker-Checker approval, Audit History exports, Risk Model & Demo Reset |

---

## Quickstart (Run Locally)

### Option 1 — One Click (Windows)
Double-click [`start.bat`](start.bat) — starts the unified server at **http://127.0.0.1:8000** (API docs at **http://127.0.0.1:8000/docs**).

### Option 2 — Manual Command
```powershell
pip install -r backend/requirements.txt
cd backend
$env:PYTHONPATH = "."
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Run Automated Test Suite (15 / 15 Passing)
```powershell
$env:PYTHONPATH = "backend"
python -m pytest backend/tests/test_pramaanuw.py -v
```

### Rebuild Frontend (Optional — `frontend/dist` is pre-built)
```powershell
cd frontend
npm install
npm run build
```

---

## Deploy Free Live URL (Render — 1-Click Blueprint)

Because FastAPI serves the pre-built `frontend/dist`, deployment runs as a **single Python web service**:
1. Push this repository to GitHub.
2. On [render.com](https://render.com), choose **New → Blueprint** (reads [`render.yaml`](render.yaml)) or **New → Web Service**:
   - **Build Command:** `pip install -r backend/requirements.txt`
   - **Start Command:** `sh -c "cd backend && PYTHONPATH=. python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"`
   - **Health Check Path:** `/api/health`
3. SQLite automatically initializes & seeds **3 demo accounts, 44 realistic sample loans, 4 sample bank statement PDFs, and 1 pending Maker-Checker proposal** on first boot.

---

## Sample Test PDFs (`sample_docs/`)

1. `clean_salaried_hdfc_pune.pdf` — Clean metadata & accurate running balances (24 rows).
2. `clean_senp_sbi_jaipur.pdf` — Self-employed UPI/NEFT trader statement (29 rows).
3. `tampered_metadata_indore.pdf` — Consumer editor (`iLovePDF`) + shifted `ModDate`.
4. `stealth_math_tampered_surat.pdf` — **Clean/stripped metadata** — caught by running-balance math on 2 altered salary rows.

---

## Regulatory & Research Sources Cited

- **Hero Housing Finance Ltd.** FY26 Annual Report, website product specifications, Co-Lending Policy, and CRISIL / ICRA AA+ (Stable) rating disclosures.
- **Reserve Bank of India:** Consolidated *Housing Finance Companies (Reserve Bank) Directions* (graded 90/80/75% HL LTV slabs & ₹10L EWS/LIG stamp-duty exception).
- **RBI KFS Circular (Apr 15, 2024):** Standardized Key Fact Statement, Effective APR, cooling-off window, no hidden fees.
- **RBI Floating-Rate Reset Circular (Aug 2023):** Benchmark rate-hike EMI/tenure impact transparency.
- **RBI Co-Lending Model (CLM) Guidelines:** 80:20 bank–HFC co-lending framework.
- **PMLA 2002 / RBI KYC Master Direction & DPDP Act 2023:** Identity screening, 5-year audit retention, purpose-limited revocable consent.
- **PMAY-U 2.0 ISS Framework:** Indicative EWS/LIG/MIG interest subsidy reference thresholds.

---

<div align="center">
  <p>Built by <strong>Pranav Gujar</strong> · <strong>PGT Technologies</strong></p>
</div>
