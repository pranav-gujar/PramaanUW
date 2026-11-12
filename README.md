# PramaanUW — Autonomous NHB-Compliant Mortgage Underwriting Engine

> **Hero Housing Fintech Challenge | i-Hack, E-Summit '26 (IIT Bombay)**  
> **Problem Statement 2:** *Digitally Automated ("Humanless") Mortgage Underwriting Engine for Home Loans & LAP*  
> **Repository:** https://github.com/pranav-gujar/PramaanUW | **Solution Deck:** [`docs/PramaanUW_Solution_Deck.pdf`](docs/PramaanUW_Solution_Deck.pdf)

**PramaanUW** (*"Pramaan" = Proof / Evidence*) is an end-to-end, regulator-compliant, explainable automated underwriting platform engineered specifically for Indian Housing Finance Companies (HFCs) operating across **Home Loans (HL)** and **Loans Against Property (LAP)** for both **Salaried** and **Self-Employed (SENP)** borrowers in Tier-1, Tier-2, and Tier-3 India.

---

## Key Capabilities Mapped to Problem Statement 2

| Requirement | Implementation in PramaanUW | Module |
| :--- | :--- | :--- |
| **1. Integrate Data Sources** | Concurrent async ingestion via ReBIT Account Aggregator (AA v1.1.2), Credit Bureau (CIBIL/CRIF), CKYC/PAN/UIDAI, GSTN/ITR, and CERSAI/RERA/AVM with SHA-256 payload hashing | [`app/connectors/india_stack.py`](app/connectors/india_stack.py) |
| **2. Eligibility & Policy** | Real-time deterministic NHB/RBI rules distinguishing **Home Loans vs. LAP** and **Salaried vs. SENP** (RBI LTV slabs 90%/80%/75% HL; 65%/55% LAP; FOIR, SENP Cash-Flow DSCR, Age@Maturity, Vintage) | [`app/engine/policy_engine.py`](app/engine/policy_engine.py) |
| **3. Fraud & KYC/AML** | CKYC/PAN-Aadhaar check, **PyMuPDF binary PDF metadata & tamper forensics**, Payslip/ITR vs AA bank-inflow cross-reconciliation, PMLA/PEP fuzzy matching, Fraud-ring CERSAI/device collision | [`app/engine/fraud_aml.py`](app/engine/fraud_aml.py) |
| **4. Risk Scoring** | Regulated Logistic Credit Scorecard (`300–900`, `Base=740`, `PDO=30` at `50:1` odds) paired with a Monotonic `HistGradientBoostingClassifier` challenger (`ROC-AUC: 0.9472`, `KS: 77.79%`) | [`app/engine/risk_model.py`](app/engine/risk_model.py) |
| **5. Documents & Property** | Same-flow digital doc check + CERSAI encumbrance + RERA status + conservative collateral valuation (`min(Declared, AVM × (1 - Haircut))`, excluding stamp duty per RBI norms) | [`app/engine/document_property.py`](app/engine/document_property.py) |
| **6. Compliance Checks** | Hard-coded RBI/NHB HFC Master Direction gates, Fair Practices Code bilingual notices (English & Hindi), **IRR-computed Key Fact Statement (KFS)** with Effective APR & 3-day cooling-off, Fairness audit (`DI = 0.9579`) | [`app/engine/compliance.py`](app/engine/compliance.py) |
| **7. Instant Decisioning** | Real-time 3-way routing (**APPROVE** / **REFER** with Exception Packet / **REJECT**) executed in <250 ms | [`app/engine/decisioning.py`](app/engine/decisioning.py) |
| **8. Explainability & Governance** | Exact additive feature point attribution (zero black-box approximation error), rule-level trace, challenger divergence guard, and **immutable SHA-256 hash-chained audit trail** | [`app/engine/audit.py`](app/engine/audit.py) |

---

## Model Validation & Fairness Summary (Held-out Test Set, `n = 3,750`)

- **Production Scorecard (Standardized Logistic):** ROC-AUC `0.9472` | PR-AUC `0.7621` | KS `77.79%` | Gini `0.8945` | Brier `0.0428`
- **Challenger (Monotonic HistGBM):** ROC-AUC `0.9444` | KS `76.43%` | Gini `0.8888`
- **Baseline (Random Forest):** ROC-AUC `0.9427` | KS `75.36%` | Gini `0.8854`
- **Fair Lending Audit:** Protected attributes strictly excluded from training & inference; Disparate Impact Ratio = **`0.9579`** (Female approval `80.41%` vs Male `77.03%`, passing `>= 0.80` rule).
- **Simulated STP Routing:** `72.3%` Auto-Approve + `17.0%` Auto-Reject = **`89.3%` Humanless STP**, with `10.7%` Smart Refer exceptions.

---

## Quickstart (Run Locally in 60 Seconds)

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. (Optional) Re-train risk scorecard & regenerate validation charts
python -m app.ml.train_risk_model

# 3. Generate sample clean & tampered bank statement PDFs
python -m data.generate_sample_pdfs

# 4. Run automated verification test suite (7 tests)
python -m pytest -v

# 5. Launch FastAPI Underwriting Command Center
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open **http://127.0.0.1:8000** in your browser to interact with the 5 realistic Indian borrower personas, inspect the 8-stage DAG, upload sample clean vs. tampered PDFs, inspect the RBI KFS, and download SHA-256 audit JSON bundles.

---

## Data Sources, Standards & Regulatory Citations

1. **Reserve Bank of India (RBI):** *Master Direction – Non-Banking Financial Company – Housing Finance Company (Reserve Bank) Directions, 2021* (LTV slabs: `90%` up to ₹30L, `80%` ₹30–75L, `75%` > ₹75L; stamp duty exclusion; valuation norms; Fair Practices Code).
2. **RBI Key Fact Statement Circular (April 15, 2024):** Standardized KFS mandate for Retail & MSME loans including IRR-based Effective APR, upfront fee disclosures, penal charges, and cooling-off period.
3. **PMLA 2002 & RBI Master Direction – Know Your Customer (KYC):** CKYC, PAN-Aadhaar linkage, AML risk categorization, PEP/sanctions screening, and 5-year audit retention.
4. **ReBIT / Sahamati Account Aggregator (AA) API Specification v1.1.2:** Financial Information (`FI`) deposit schema simulated in `app/connectors/india_stack.py`.
5. **CERSAI & RERA Frameworks:** Property encumbrance & project registration verification contracts.
6. **Public HFC Portfolio Benchmarks:** Hero Housing Finance public disclosures / CARE & ICRA credit rating reports (~₹20.6L avg ticket size, ~55% HL / ~35% LAP mix, ~60–63% self-employed Tier-2/3 borrower focus) used solely to calibrate synthetic simulation distributions (`app/ml/train_risk_model.py`).
7. **Note on Sandbox Integrations:** External India Stack connectors and credit/property payloads operate in a schema-faithful local sandbox mode; no live customer PII or proprietary lender data is used.

