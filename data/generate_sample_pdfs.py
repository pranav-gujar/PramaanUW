"""
Generates two real test PDFs in data/samples/ so judges can test PyMuPDF PDF Tamper Forensics live:
  1. clean_bank_statement.pdf -> Official Core Banking Generator metadata (matching timestamps)
  2. tampered_bank_statement.pdf -> Simulated iLovePDF/Photoshop edited statement with altered ModDate
"""
from __future__ import annotations

from pathlib import Path
import pymupdf

SAMPLES_DIR = Path(__file__).resolve().parent / "samples"


def create_sample_pdfs() -> None:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Clean Bank Statement PDF
    clean_doc = pymupdf.open()
    page = clean_doc.new_page()
    lines = [
        "STATE BANK OF INDIA - CORE BANKING STATEMENT (SIMULATED DEMO)",
        "Account Holder: Aarav Kulkarni | A/C: XXXXXXXX7821",
        "Period: 01-May-2026 to 31-Oct-2026",
        "---------------------------------------------------------------",
        "01-Oct-2026 | NEFT SALARY CREDIT - TECHCORP IND | +INR 80,500.00",
        "05-Oct-2026 | NACH AUTO-DEBIT AUTO LOAN         | -INR  8,500.00",
        "12-Oct-2026 | UPI MERCHANT SETTLEMENTS          | -INR 18,400.00",
        "Average Monthly Balance (6M): INR 1,44,900.00 | Bounces: 0",
    ]
    y = 60
    for line in lines:
        page.insert_text((50, y), line, fontsize=11)
        y += 22
    clean_doc.set_metadata({
        "title": "Official e-Statement",
        "producer": "Oracle BI Publisher 12.2.1 (CoreBanking-CBS)",
        "creator": "Finacle Statement Engine",
        "creationDate": "D:20261101101500+05'30'",
        "modDate": "D:20261101101500+05'30'",
    })
    clean_doc.save(SAMPLES_DIR / "clean_bank_statement.pdf")
    clean_doc.close()

    # 2. Tampered Bank Statement PDF
    tampered_doc = pymupdf.open()
    tpage = tampered_doc.new_page()
    tlines = [
        "HDFC BANK - ACCOUNT STATEMENT (SIMULATED FORGED TEST ARTIFACT)",
        "Account Holder: Rohan Verma | A/C: XXXXXXXX9102",
        "Period: 01-May-2026 to 31-Oct-2026",
        "---------------------------------------------------------------",
        "01-Oct-2026 | NEFT SALARY CREDIT [EDITED_SALARY] | +INR 1,15,000.00",
        "05-Oct-2026 | NACH RETURN CHARGE - BOUNCE        | -INR      590.00",
        "Actual Verified AA Inflow: INR 48,000.00/mo (Mismatch Detected!)",
    ]
    y = 60
    for line in tlines:
        tpage.insert_text((50, y), line, fontsize=11)
        y += 22
    tampered_doc.set_metadata({
        "title": "Salary Statement Edited",
        "producer": "iLovePDF Online Editor v4.2",
        "creator": "Adobe Photoshop CC / PDF-XChange",
        "creationDate": "D:20261001090000+05'30'",
        "modDate": "D:20261110224511+05'30'",
    })
    tampered_doc.save(SAMPLES_DIR / "tampered_bank_statement.pdf")
    tampered_doc.close()


if __name__ == "__main__":
    create_sample_pdfs()
    print(f"Sample PDFs created in {SAMPLES_DIR}")
