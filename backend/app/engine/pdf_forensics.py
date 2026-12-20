"""Real Bank Statement PDF Parser & Stealth Tamper Forensics Engine.

Uses BOTH:
1. `pdfplumber` for real row-by-row table extraction (Date | Description | Debit | Credit | Balance)
   and **running-balance arithmetic verification**: `expected = prev_bal - debit + credit`.
   This catches sophisticated fraudsters who edit credit numbers AND strip PDF metadata!
2. `PyMuPDF` (`fitz`) for binary metadata inspection (consumer editors like iLovePDF/Canva/Photoshop,
   post-creation ModDate shifts, anomalous font counts).
"""

import hashlib
import re
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pymupdf as fitz
import pdfplumber

SUSPICIOUS_PRODUCERS = [
    "ilovepdf",
    "canva",
    "photoshop",
    "pdf-xchange",
    "smallpdf",
    "sejda",
    "foxit phantom",
    "nitro pdf",
    "pdfescape",
    "gimp",
    "inkscape",
    "libreoffice",
]


def _parse_amount(val: Any) -> float:
    if val is None:
        return 0.0
    s = str(val).strip()
    if not s or s in ("-", "--", "N/A"):
        return 0.0
    s = s.replace(",", "").replace("₹", "").replace("INR", "").replace("Rs.", "").replace("Rs", "").strip()
    # Handle trailing Dr/Cr markers
    s = re.sub(r"\s*(CR|DR|Cr|Dr)$", "", s).strip()
    # Keep digits, dot, minus
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    return float(m.group(0)) if m else 0.0


def _classify_txn(desc: str, debit: float, credit: float) -> str:
    d = desc.upper()
    if any(k in d for k in ("BOUNCE", "CHQ RETURN", "ECS RETURN", "NACH RETURN", "INSUFFICIENT")):
        return "BOUNCE"
    if any(k in d for k in ("SALARY", "SAL CR", "PAYROLL")):
        return "SALARY"
    if "CASH DEPOSIT" in d or "CASH DEP" in d or "CDM " in d or "BY CASH" in d:
        return "CASH"
    if any(k in d for k in ("EMI", "AUTO-DEBIT", "NACH", "ECS", "LOAN")):
        return "EMI"
    if any(k in d for k in ("UPI", "BHARATPE", "PHONEPE", "PAYTM", "QR", "MERCHANT")):
        return "UPI"
    if any(k in d for k in ("NEFT", "RTGS", "IMPS", "SUPPLIER", "WHOLESALE", "INVENTORY")):
        return "BUSINESS"
    return "OTHER"


def _month_key(date_str: str) -> str:
    s = date_str.strip()
    m = re.search(r"([A-Za-z]{3})[-/\s]?(\d{2,4})", s)
    if m:
        return f"{m.group(1).title()}-{m.group(2)}"
    m2 = re.search(r"\d{1,2}[-/](\d{1,2})[-/](\d{2,4})", s)
    if m2:
        return f"{m2.group(1).zfill(2)}-{m2.group(2)}"
    return "UNK"


def _extract_metadata_forensics(pdf_path: Path) -> Dict[str, Any]:
    doc = fitz.open(str(pdf_path))
    meta = doc.metadata or {}
    producer = (meta.get("producer") or "").strip()
    creator = (meta.get("creator") or "").strip()
    creation = (meta.get("creationDate") or "").strip()
    mod = (meta.get("modDate") or "").strip()

    flags: List[str] = []
    combined = f"{producer} {creator}".lower()
    matched_tools = [t for t in SUSPICIOUS_PRODUCERS if t in combined]
    if matched_tools:
        flags.append(f"Suspicious consumer PDF editor detected: {', '.join(matched_tools)}")

    # Check ModDate vs CreationDate drift (more than same second/day edit)
    if creation and mod and creation[:14] != mod[:14]:
        # Ignore tiny 1-2 sec diffs if same date+hour+min
        if creation[:12] != mod[:12]:
            flags.append(f"Post-generation modification detected (CreationDate={creation[:16]} vs ModDate={mod[:16]})")

    fonts_seen = set()
    for page in doc:
        for f in page.get_fonts():
            if len(f) >= 4 and f[3]:
                fonts_seen.add(f[3])

    doc_pages = len(doc)
    doc.close()

    return {
        "producer": producer or "Unknown",
        "creator": creator or "Unknown",
        "creation_date": creation,
        "mod_date": mod,
        "page_count": doc_pages,
        "font_count": len(fonts_seen),
        "fonts_sample": sorted(list(fonts_seen))[:8],
        "matched_editors": matched_tools,
        "metadata_flags": flags,
        "metadata_tamper_flag": len(flags) > 0,
    }


def _extract_rows_pdfplumber(pdf_path: Path) -> List[Tuple[str, str, float, float, float]]:
    rows: List[Tuple[str, str, float, float, float]] = []
    with pdfplumber.open(str(pdf_path)) as pdf:
        for page in pdf.pages:
            tables = page.extract_tables() or []
            for table in tables:
                for raw_row in table:
                    if not raw_row or len(raw_row) < 5:
                        continue
                    c0 = (raw_row[0] or "").strip()
                    c1 = (raw_row[1] or "").replace("\n", " ").strip()
                    # Skip header row
                    if "DATE" in c0.upper() or ("DESCRIPTION" in c1.upper() and "BALANCE" in str(raw_row[-1]).upper()):
                        continue
                    if not c0 and not c1:
                        continue
                    debit = _parse_amount(raw_row[2])
                    credit = _parse_amount(raw_row[3])
                    balance = _parse_amount(raw_row[4])
                    rows.append((c0, c1, round(debit, 2), round(credit, 2), round(balance, 2)))
    return rows


def _extract_rows_text_fallback(pdf_path: Path) -> List[Tuple[str, str, float, float, float]]:
    """Best-effort regex line parser for non-bordered bank statement PDFs."""
    rows: List[Tuple[str, str, float, float, float]] = []
    pat = re.compile(
        r"^(\d{1,2}[-/\s](?:[A-Za-z]{3}|\d{1,2})[-/\s]\d{2,4})\s+(.+?)\s+([\d,]+\.\d{2})\s+([\d,]+\.\d{2})\s+([\d,]+\.\d{2})$"
    )
    doc = fitz.open(str(pdf_path))
    for page in doc:
        for line in page.get_text("text").splitlines():
            m = pat.match(line.strip())
            if m:
                rows.append((
                    m.group(1),
                    m.group(2).strip(),
                    _parse_amount(m.group(3)),
                    _parse_amount(m.group(4)),
                    _parse_amount(m.group(5)),
                ))
    doc.close()
    return rows


def analyze_bank_statement_pdf(pdf_path: Path) -> Dict[str, Any]:
    """Full real parsing + binary metadata forensics + running-balance arithmetic verification."""
    raw_bytes = pdf_path.read_bytes()
    file_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    file_size = len(raw_bytes)

    meta = _extract_metadata_forensics(pdf_path)
    raw_rows = _extract_rows_pdfplumber(pdf_path)
    parser_used = "pdfplumber_table"
    if not raw_rows:
        raw_rows = _extract_rows_text_fallback(pdf_path)
        parser_used = "pymupdf_text_fallback"

    transactions: List[Dict[str, Any]] = []
    prev_bal: Optional[float] = None
    mismatch_count = 0
    mismatch_details: List[Dict[str, Any]] = []

    monthly_credits: Dict[str, float] = defaultdict(float)
    monthly_debits: Dict[str, float] = defaultdict(float)
    monthly_salary: Dict[str, float] = defaultdict(float)
    cash_credits = 0.0
    upi_credits = 0.0
    total_credits = 0.0
    total_debits = 0.0
    bounce_count = 0
    balances: List[float] = []

    for idx, (dt, desc, dr, cr, stated_bal) in enumerate(raw_rows):
        cat = _classify_txn(desc, dr, cr)
        is_opening = "OPENING BALANCE" in desc.upper()
        expected_bal: Optional[float] = None
        delta = 0.0
        is_mismatch = False

        if not is_opening and prev_bal is not None:
            expected_bal = round(prev_bal - dr + cr, 2)
            delta = round(stated_bal - expected_bal, 2)
            if abs(delta) > 1.0:
                is_mismatch = True
                mismatch_count += 1
                mismatch_details.append(
                    {
                        "row_index": idx,
                        "date": dt,
                        "description": desc,
                        "debit": dr,
                        "credit": cr,
                        "stated_balance": stated_bal,
                        "expected_balance": expected_bal,
                        "discrepancy_inr": delta,
                    }
                )
        # Keep advancing from stated_bal so subsequent unmodified rows don't cascade false positives
        prev_bal = stated_bal
        balances.append(stated_bal)

        if not is_opening:
            mk = _month_key(dt)
            monthly_credits[mk] += cr
            monthly_debits[mk] += dr
            total_credits += cr
            total_debits += dr
            if cat == "SALARY":
                monthly_salary[mk] += cr
            if cat == "CASH" and cr > 0:
                cash_credits += cr
            if cat == "UPI" and cr > 0:
                upi_credits += cr
            if cat == "BOUNCE":
                bounce_count += 1

        transactions.append(
            {
                "row_index": idx,
                "txn_date": dt,
                "description": desc[:240],
                "debit": dr,
                "credit": cr,
                "stated_balance": stated_bal,
                "expected_balance": expected_bal,
                "balance_delta": delta,
                "is_math_mismatch": is_mismatch,
                "category": cat,
            }
        )

    months = sorted([m for m in monthly_credits.keys() if m != "UNK"])
    num_months = max(1, len(months))
    monthly_credit_vals = [monthly_credits[m] for m in months] if months else [total_credits]
    avg_monthly_credit = round(sum(monthly_credit_vals) / num_months, 2)
    avg_monthly_debit = round(total_debits / num_months, 2)

    if monthly_salary:
        est_income = round(sum(monthly_salary.values()) / max(1, len(monthly_salary)), 2)
        income_method = "Recurring Salary Credits"
    else:
        # For self-employed statements, conservative 45% of avg monthly business credits as net proxy
        est_income = round(avg_monthly_credit * 0.45, 2)
        income_method = "Business Inflow Proxy (45% Margin)"

    abb = round(statistics.mean(balances), 2) if balances else 0.0
    if len(monthly_credit_vals) >= 2 and avg_monthly_credit > 0:
        inflow_cv = round(statistics.pstdev(monthly_credit_vals) / avg_monthly_credit, 3)
    else:
        inflow_cv = 0.20

    cash_pct = round((cash_credits / total_credits * 100.0), 1) if total_credits > 0 else 0.0
    upi_pct = round((upi_credits / total_credits * 100.0), 1) if total_credits > 0 else 0.0

    stealth_math_flag = mismatch_count > 0 and not meta["metadata_tamper_flag"]
    overall_tamper = meta["metadata_tamper_flag"] or mismatch_count > 0

    tamper_reasons = list(meta["metadata_flags"])
    if mismatch_count > 0:
        if stealth_math_flag:
            tamper_reasons.append(
                f"STEALTH TAMPER: PDF metadata looks clean, but {mismatch_count} row(s) fail running-balance arithmetic!"
            )
        else:
            tamper_reasons.append(
                f"Running-balance arithmetic check failed on {mismatch_count} transaction row(s)."
            )

    parse_status = "PARSED" if len(transactions) > 0 else "UNREADABLE"
    return {
        "file_sha256": file_sha256,
        "file_size_bytes": file_size,
        "parser_used": parser_used,
        "parse_status": parse_status,
        "transactions": transactions,
        "forensics": {
            **meta,
            "balance_mismatch_count": mismatch_count,
            "balance_mismatches": mismatch_details,
            "stealth_math_tamper_flag": stealth_math_flag,
            "overall_tamper_flag": overall_tamper,
            "tamper_reasons": tamper_reasons,
        },
        "summary": {
            "txn_count": len(transactions),
            "months_covered": num_months,
            "total_credits": round(total_credits, 2),
            "total_debits": round(total_debits, 2),
            "avg_monthly_credit": avg_monthly_credit,
            "avg_monthly_debit": avg_monthly_debit,
            "estimated_monthly_income": est_income,
            "income_method": income_method,
            "abb": abb,
            "bounce_count": bounce_count,
            "cash_deposit_pct": cash_pct,
            "upi_share_pct": upi_pct,
            "inflow_cv": inflow_cv,
            "balance_mismatch_count": mismatch_count,
            "stealth_math_tamper_flag": stealth_math_flag,
            "metadata_tamper_flag": meta["metadata_tamper_flag"],
            "overall_tamper_flag": overall_tamper,
        },
    }
