"""Generate 4 realistic Indian bank statement PDFs for live judge testing.

All 4 PDFs use real tabular layouts (Date | Description | Debit | Credit | Balance)
that `pdfplumber` parses row-by-row into real BankTransaction records.
"""

from pathlib import Path
from typing import List, Tuple
import pymupdf as fitz
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

from app.config import SAMPLE_DOCS_DIR


def _build_statement_pdf(
    out_path: Path,
    bank_name: str,
    account_holder: str,
    account_no: str,
    branch: str,
    ifsc: str,
    period: str,
    opening_balance: float,
    rows: List[Tuple[str, str, float, float, float]],  # date, desc, debit, credit, stated_balance
    title_note: str = "",
):
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"{bank_name} E-Statement - {account_holder}",
        author=bank_name,
        subject="Account Statement",
        creator=f"{bank_name} Core Banking System v8.4",
    )
    styles = getSampleStyleSheet()
    hdr_style = ParagraphStyle(
        "BankHdr", parent=styles["Heading2"], fontSize=14, textColor=colors.HexColor("#0F172A"), spaceAfter=2
    )
    sub_style = ParagraphStyle(
        "BankSub", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#475569"), leading=12
    )
    elems = [
        Paragraph(f"<b>{bank_name}</b> — Electronic Account Statement", hdr_style),
        Paragraph(
            f"Account Holder: <b>{account_holder}</b> &nbsp;&nbsp;|&nbsp;&nbsp; A/C No: <b>{account_no}</b><br/>"
            f"Branch: {branch} &nbsp;&nbsp;|&nbsp;&nbsp; IFSC: {ifsc} &nbsp;&nbsp;|&nbsp;&nbsp; Period: {period}<br/>"
            f"Opening Balance: <b>INR {opening_balance:,.2f}</b>"
            + (f" &nbsp;&nbsp;|&nbsp;&nbsp; {title_note}" if title_note else ""),
            sub_style,
        ),
        Spacer(1, 6 * mm),
    ]

    data = [["Date", "Description", "Debit (INR)", "Credit (INR)", "Balance (INR)"]]
    data.append(["01-Jun-2026", "OPENING BALANCE B/F", "0.00", "0.00", f"{opening_balance:,.2f}"])
    for dt, desc, dr, cr, bal in rows:
        data.append([dt, desc, f"{dr:,.2f}", f"{cr:,.2f}", f"{bal:,.2f}"])

    table = Table(data, colWidths=[24 * mm, 76 * mm, 26 * mm, 26 * mm, 30 * mm], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8.2),
                ("FONTSIZE", (0, 1), (-1, -1), 7.6),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
                ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
                ("ALIGN", (0, 0), (1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elems.append(table)
    elems.append(Spacer(1, 5 * mm))
    elems.append(
        Paragraph(
            "<i>Note: System-generated statement sample for PramaanUW / Hero Housing Fintech Challenge demonstration (synthetic account data).</i>",
            ParagraphStyle("Foot", parent=styles["Normal"], fontSize=7, textColor=colors.HexColor("#64748B")),
        )
    )
    doc.build(elems)


def _compute_rows(opening: float, txns: List[Tuple[str, str, float, float]]):
    bal = round(opening, 2)
    out = []
    for dt, desc, dr, cr in txns:
        bal = round(bal - dr + cr, 2)
        out.append((dt, desc, dr, cr, bal))
    return out


def _apply_metadata_tamper(pdf_path: Path):
    """Simulate a consumer PDF editor modifying the file post-generation."""
    doc = fitz.open(str(pdf_path))
    meta = doc.metadata or {}
    meta["producer"] = "iLovePDF v4.2.1 (PDF Editor)"
    meta["creator"] = "Canva Desktop / PDF-XChange Editor"
    meta["creationDate"] = "D:20261102101500+05'30'"
    meta["modDate"] = "D:20261114224112+05'30'"
    doc.set_metadata(meta)
    tmp = pdf_path.with_suffix(".tmp.pdf")
    doc.save(str(tmp), garbage=1)
    doc.close()
    tmp.replace(pdf_path)


def _strip_metadata_clean(pdf_path: Path):
    """Simulate a sophisticated fraudster stripping all editor traces."""
    doc = fitz.open(str(pdf_path))
    doc.set_metadata(
        {
            "producer": "CoreBanking PDF Engine 8.4",
            "creator": "CoreBanking Statement Export",
            "author": "ICICI Bank",
            "title": "Electronic Account Statement",
            "creationDate": "D:20261130090000+05'30'",
            "modDate": "D:20261130090000+05'30'",
        }
    )
    tmp = pdf_path.with_suffix(".tmp.pdf")
    doc.save(str(tmp), garbage=4, deflate=True)
    doc.close()
    tmp.replace(pdf_path)


def generate_all_sample_pdfs() -> List[Path]:
    created: List[Path] = []

    # 1. Clean Salaried Statement (Pune HL) — accurate math & clean metadata
    salaried_txns = [
        ("02-Jun-2026", "NEFT SALARY CREDIT - TECHSPARK SYSTEMS PVT LTD", 0.0, 82000.0),
        ("05-Jun-2026", "ECS EMI AUTO-DEBIT - HDFC AUTO LOAN", 14500.0, 0.0),
        ("08-Jun-2026", "UPI/BIGBASKET/GROCERIES", 4200.0, 0.0),
        ("14-Jun-2026", "UPI/RENT/SHREE RAM APARTMENTS", 18000.0, 0.0),
        ("21-Jun-2026", "UPI/MSEDCL/ELECTRICITY BILL", 2850.0, 0.0),
        ("02-Jul-2026", "NEFT SALARY CREDIT - TECHSPARK SYSTEMS PVT LTD", 0.0, 82000.0),
        ("05-Jul-2026", "ECS EMI AUTO-DEBIT - HDFC AUTO LOAN", 14500.0, 0.0),
        ("12-Jul-2026", "UPI/RENT/SHREE RAM APARTMENTS", 18000.0, 0.0),
        ("19-Jul-2026", "IMPS/SIP MUTUAL FUND INVESTMENT", 10000.0, 0.0),
        ("02-Aug-2026", "NEFT SALARY CREDIT - TECHSPARK SYSTEMS PVT LTD", 0.0, 82000.0),
        ("05-Aug-2026", "ECS EMI AUTO-DEBIT - HDFC AUTO LOAN", 14500.0, 0.0),
        ("14-Aug-2026", "UPI/RENT/SHREE RAM APARTMENTS", 18000.0, 0.0),
        ("24-Aug-2026", "UPI/INSURANCE PREMIUM LIC", 6500.0, 0.0),
        ("02-Sep-2026", "NEFT SALARY CREDIT - TECHSPARK SYSTEMS PVT LTD", 0.0, 82000.0),
        ("05-Sep-2026", "ECS EMI AUTO-DEBIT - HDFC AUTO LOAN", 14500.0, 0.0),
        ("14-Sep-2026", "UPI/RENT/SHREE RAM APARTMENTS", 18000.0, 0.0),
        ("22-Sep-2026", "ATM CASH WITHDRAWAL PUNE BANER", 5000.0, 0.0),
        ("02-Oct-2026", "NEFT SALARY CREDIT - TECHSPARK SYSTEMS PVT LTD", 0.0, 82000.0),
        ("05-Oct-2026", "ECS EMI AUTO-DEBIT - HDFC AUTO LOAN", 14500.0, 0.0),
        ("14-Oct-2026", "UPI/RENT/SHREE RAM APARTMENTS", 18000.0, 0.0),
        ("02-Nov-2026", "NEFT SALARY CREDIT - TECHSPARK SYSTEMS PVT LTD", 0.0, 82000.0),
        ("05-Nov-2026", "ECS EMI AUTO-DEBIT - HDFC AUTO LOAN", 14500.0, 0.0),
        ("15-Nov-2026", "UPI/RENT/SHREE RAM APARTMENTS", 18000.0, 0.0),
    ]
    p1 = SAMPLE_DOCS_DIR / "clean_salaried_hdfc_pune.pdf"
    _build_statement_pdf(
        p1,
        "HDFC Bank",
        "Aarav Kulkarni",
        "50100489231044",
        "Baner, Pune",
        "HDFC0001248",
        "01-Jun-2026 to 30-Nov-2026",
        142500.0,
        _compute_rows(142500.0, salaried_txns),
        "Verified Salary A/C",
    )
    created.append(p1)

    # 2. Clean SENP Trader Statement (Jaipur LAP) — UPI/NEFT + modest cash
    senp_txns = [
        ("03-Jun-2026", "UPI/MERCHANT SETTLEMENT/BHARATPE QR", 0.0, 48500.0),
        ("06-Jun-2026", "CASH DEPOSIT BRANCH JAIPUR MALVIYA NAGAR", 0.0, 19000.0),
        ("09-Jun-2026", "NEFT/WHOLESALE STOCK PURCHASE/RAJPUTANA TRADERS", 36000.0, 0.0),
        ("15-Jun-2026", "UPI/MERCHANT SETTLEMENT/PHONEPE BUSINESS", 0.0, 56000.0),
        ("20-Jun-2026", "NACH EMI/BAJAJ EQUIPMENT FINANCE", 11000.0, 0.0),
        ("26-Jun-2026", "UPI/ELECTRICITY & SHOP UTILITIES", 6200.0, 0.0),
        ("04-Jul-2026", "UPI/MERCHANT SETTLEMENT/BHARATPE QR", 0.0, 52000.0),
        ("08-Jul-2026", "CASH DEPOSIT BRANCH JAIPUR", 0.0, 18000.0),
        ("12-Jul-2026", "NEFT/SUPPLIER PAYMENT/SHREE GANESH TEXTILES", 38500.0, 0.0),
        ("18-Jul-2026", "UPI/MERCHANT SETTLEMENT/PHONEPE BUSINESS", 0.0, 61000.0),
        ("20-Jul-2026", "NACH EMI/BAJAJ EQUIPMENT FINANCE", 11000.0, 0.0),
        ("03-Aug-2026", "UPI/MERCHANT SETTLEMENT/BHARATPE QR", 0.0, 49500.0),
        ("09-Aug-2026", "NEFT/SUPPLIER PAYMENT/MAHAVIR WHOLESALE", 34000.0, 0.0),
        ("17-Aug-2026", "UPI/MERCHANT SETTLEMENT/PHONEPE BUSINESS", 0.0, 58500.0),
        ("20-Aug-2026", "NACH EMI/BAJAJ EQUIPMENT FINANCE", 11000.0, 0.0),
        ("04-Sep-2026", "UPI/MERCHANT SETTLEMENT/BHARATPE QR", 0.0, 54000.0),
        ("09-Sep-2026", "CASH DEPOSIT BRANCH JAIPUR", 0.0, 21000.0),
        ("14-Sep-2026", "NEFT/SUPPLIER PAYMENT/SHREE GANESH TEXTILES", 39000.0, 0.0),
        ("20-Sep-2026", "NACH EMI/BAJAJ EQUIPMENT FINANCE", 11000.0, 0.0),
        ("25-Sep-2026", "UPI/MERCHANT SETTLEMENT/PHONEPE BUSINESS", 0.0, 52500.0),
        ("04-Oct-2026", "UPI/MERCHANT SETTLEMENT/BHARATPE QR", 0.0, 59000.0),
        ("11-Oct-2026", "NEFT/FESTIVE INVENTORY PURCHASE", 41000.0, 0.0),
        ("20-Oct-2026", "NACH EMI/BAJAJ EQUIPMENT FINANCE", 11000.0, 0.0),
        ("26-Oct-2026", "UPI/MERCHANT SETTLEMENT/PHONEPE BUSINESS", 0.0, 64500.0),
        ("04-Nov-2026", "UPI/MERCHANT SETTLEMENT/BHARATPE QR", 0.0, 55000.0),
        ("12-Nov-2026", "NEFT/SUPPLIER PAYMENT/MAHAVIR WHOLESALE", 36500.0, 0.0),
        ("20-Nov-2026", "NACH EMI/BAJAJ EQUIPMENT FINANCE", 11000.0, 0.0),
        ("25-Nov-2026", "UPI/MERCHANT SETTLEMENT/PHONEPE BUSINESS", 0.0, 57000.0),
    ]
    p2 = SAMPLE_DOCS_DIR / "clean_senp_sbi_jaipur.pdf"
    _build_statement_pdf(
        p2,
        "State Bank of India",
        "Rameshwar Saini (Saini Traders)",
        "39812044567102",
        "Malviya Nagar, Jaipur",
        "SBIN0004129",
        "01-Jun-2026 to 30-Nov-2026",
        185000.0,
        _compute_rows(185000.0, senp_txns),
        "SME Current A/C",
    )
    created.append(p2)

    # 3. Metadata-Tampered Statement (Indore) — edited in iLovePDF + altered balance
    tampered_meta_rows = _compute_rows(
        68000.0,
        [
            ("02-Jun-2026", "NEFT SALARY CREDIT - MALWA LOGISTICS", 0.0, 46000.0),
            ("06-Jun-2026", "NACH EMI BOUNCE - CHQ RETURN CHARGE", 1500.0, 0.0),
            ("14-Jun-2026", "CASH DEPOSIT INDORE VIJAY NAGAR", 0.0, 32000.0),
            ("20-Jun-2026", "UPI/RENT/VIJAY NAGAR", 14000.0, 0.0),
            ("02-Jul-2026", "NEFT SALARY CREDIT - MALWA LOGISTICS", 0.0, 46000.0),
            ("10-Jul-2026", "UPI/SHOPPING & CARDS", 22500.0, 0.0),
            ("02-Aug-2026", "NEFT SALARY CREDIT - MALWA LOGISTICS", 0.0, 46000.0),
            ("15-Aug-2026", "UPI/RENT/VIJAY NAGAR", 14000.0, 0.0),
            ("02-Sep-2026", "NEFT SALARY CREDIT - MALWA LOGISTICS", 0.0, 46000.0),
            ("19-Sep-2026", "UPI/RENT/VIJAY NAGAR", 14000.0, 0.0),
            ("02-Oct-2026", "NEFT SALARY CREDIT - MALWA LOGISTICS", 0.0, 46000.0),
            ("02-Nov-2026", "NEFT SALARY CREDIT - MALWA LOGISTICS", 0.0, 46000.0),
        ],
    )
    p3 = SAMPLE_DOCS_DIR / "tampered_metadata_indore.pdf"
    _build_statement_pdf(
        p3,
        "Axis Bank",
        "Nikhil Verma",
        "922010034892117",
        "Vijay Nagar, Indore",
        "UTIB0000312",
        "01-Jun-2026 to 30-Nov-2026",
        68000.0,
        tampered_meta_rows,
        "Savings A/C",
    )
    _apply_metadata_tamper(p3)
    created.append(p3)

    # 4. STEALTH Math-Tampered PDF (clean/stripped metadata — ONLY caught by running-balance math!)
    stealth_base = _compute_rows(
        95000.0,
        [
            ("02-Jun-2026", "NEFT SALARY CREDIT - SHINE EXPORTS PVT LTD", 0.0, 52000.0),
            ("06-Jun-2026", "ECS EMI AUTO-DEBIT - KOTAK PERSONAL LOAN", 16500.0, 0.0),
            ("15-Jun-2026", "UPI/RENT/VESU RESIDENCY", 15000.0, 0.0),
            ("02-Jul-2026", "NEFT SALARY CREDIT - SHINE EXPORTS PVT LTD", 0.0, 52000.0),
            ("06-Jul-2026", "ECS EMI AUTO-DEBIT - KOTAK PERSONAL LOAN", 16500.0, 0.0),
            ("15-Jul-2026", "UPI/RENT/VESU RESIDENCY", 15000.0, 0.0),
            ("02-Aug-2026", "NEFT SALARY CREDIT - SHINE EXPORTS PVT LTD", 0.0, 52000.0),
            ("06-Aug-2026", "ECS EMI AUTO-DEBIT - KOTAK PERSONAL LOAN", 16500.0, 0.0),
            ("02-Sep-2026", "NEFT SALARY CREDIT - SHINE EXPORTS PVT LTD", 0.0, 52000.0),
            ("06-Sep-2026", "ECS EMI AUTO-DEBIT - KOTAK PERSONAL LOAN", 16500.0, 0.0),
            ("02-Oct-2026", "NEFT SALARY CREDIT - SHINE EXPORTS PVT LTD", 0.0, 52000.0),
            ("02-Nov-2026", "NEFT SALARY CREDIT - SHINE EXPORTS PVT LTD", 0.0, 52000.0),
        ],
    )
    # Fraudster manually alters salary credit text on 2 rows (Aug & Oct) from 52,000 -> 118,000
    # without recalculating running balances — then strips PDF metadata completely!
    stealth_tampered = []
    for idx, (dt, desc, dr, cr, bal) in enumerate(stealth_base):
        if idx in (6, 10):
            stealth_tampered.append((dt, desc, dr, 118000.0, bal))  # Balance still reflects 52,000!
        else:
            stealth_tampered.append((dt, desc, dr, cr, bal))

    p4 = SAMPLE_DOCS_DIR / "stealth_math_tampered_surat.pdf"
    _build_statement_pdf(
        p4,
        "ICICI Bank",
        "Karan Malhotra",
        "006401552319",
        "Vesu, Surat",
        "ICIC0000064",
        "01-Jun-2026 to 30-Nov-2026",
        95000.0,
        stealth_tampered,
        "Salary A/C",
    )
    _strip_metadata_clean(p4)
    created.append(p4)

    return created


if __name__ == "__main__":
    paths = generate_all_sample_pdfs()
    for p in paths:
        print(f"Generated: {p.name} ({p.stat().st_size:,} bytes)")
