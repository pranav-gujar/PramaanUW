"""Exact IRR-computed RBI Key Fact Statement (KFS) & Fair Practices Code PDF Generator.

Uses pure-Python ReportLab (100% deterministic on Windows with zero GTK/Cairo dependencies).
Computes true monthly IRR (Annual Percentage Rate / APR) incorporating upfront processing fee,
GST, and non-refundable login fee per RBI's April 2024 KFS Mandate.
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.config import BASE_DIR, GENERATED_PDF_DIR, HHFL_BENCHMARKS

LOGO_PATH = BASE_DIR / "frontend" / "public" / "pramaanuw-logo.png"


def _build_pdf_header(title_text: str, subtitle_text: str, styles) -> Any:
    navy = colors.HexColor("#0F172A")
    slate = colors.HexColor("#475569")
    text_block = [
        Paragraph(
            f"<font color='#B91C1C'><b>PRAMAAN UW</b></font> &nbsp;|&nbsp; <b>{title_text}</b>",
            ParagraphStyle("Hdr", parent=styles["Heading2"], fontSize=12.2, textColor=navy, spaceAfter=2, leading=15),
        ),
        Paragraph(
            subtitle_text,
            ParagraphStyle("Sub", parent=styles["Normal"], fontSize=8, textColor=slate, leading=11),
        ),
    ]
    if LOGO_PATH.exists():
        img = Image(str(LOGO_PATH), width=14 * mm, height=14 * mm)
        tbl = Table([[img, text_block]], colWidths=[17 * mm, 165 * mm])
        tbl.setStyle(
            TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LINEBELOW", (0, 0), (-1, 0), 0.75, colors.HexColor("#E2E8F0")),
            ])
        )
        return tbl
    return Paragraph(title_text, styles["Heading2"])


def compute_irr_apr_pct(loan_amount: float, emi: float, tenure_months: int, upfront_fees: float) -> float:
    """Solve for monthly rate r where Net Disbursed = sum(EMI / (1+r)^t) via Newton-Raphson."""
    net_disbursed = max(1.0, loan_amount - upfront_fees)
    if emi <= 0 or tenure_months <= 0:
        return 0.0

    # Initial guess ~10% p.a.
    r = 0.0085
    for _ in range(80):
        one_p_r = 1.0 + r
        pow_n = one_p_r ** (-tenure_months)
        pv = emi * (1.0 - pow_n) / r
        f = pv - net_disbursed
        if abs(f) < 1e-4:
            break
        # Derivative d(pv)/dr
        dpv = emi * (
            (tenure_months * (one_p_r ** (-tenure_months - 1)) * r - (1.0 - pow_n)) / (r * r)
        )
        if abs(dpv) < 1e-12:
            break
        r_new = r - f / dpv
        r = max(1e-5, min(0.08, r_new))
    return round(r * 12.0 * 100.0, 2)


def build_kfs_data(
    app_ref: str,
    applicant_name: str,
    product_type: str,
    segment: str,
    loan_amount: float,
    tenure_months: int,
    interest_rate_pct: float,
    emi: float,
    policy: Dict[str, Any],
) -> Dict[str, Any]:
    fee_pct = HHFL_BENCHMARKS["fee_pct_salaried"] if segment == "salaried" else HHFL_BENCHMARKS["fee_pct_other"]
    # Conservative 1% salaried / 1.5% SENP effective fee (capped inside HHFL's published 1%/3% ceiling)
    applied_fee_pct = 1.0 if segment == "salaried" else 1.5
    base_proc_fee = round(loan_amount * (applied_fee_pct / 100.0), 0)
    legal_tech_fee = 5000.0 if product_type == "HL" else 7500.0
    gst_amount = round((base_proc_fee + legal_tech_fee) * (HHFL_BENCHMARKS["gst_pct"] / 100.0), 0)
    total_upfront = base_proc_fee + legal_tech_fee + gst_amount
    net_disbursed = round(loan_amount - total_upfront, 0)
    total_repayable = round(emi * tenure_months, 0)
    total_interest = round(max(0.0, total_repayable - loan_amount), 0)
    apr_pct = compute_irr_apr_pct(loan_amount, emi, tenure_months, total_upfront)

    # First 6 months + final summary amortization snapshot
    bal = loan_amount
    r_m = (interest_rate_pct / 100.0) / 12.0
    schedule = []
    for m in range(1, min(7, tenure_months + 1)):
        interest_part = round(bal * r_m, 2)
        principal_part = round(min(bal, emi - interest_part), 2)
        bal = round(max(0.0, bal - principal_part), 2)
        schedule.append({
            "month": m,
            "emi": round(emi, 2),
            "principal": principal_part,
            "interest": interest_part,
            "closing_balance": bal,
        })

    return {
        "app_ref": app_ref,
        "applicant_name": applicant_name,
        "lender": "Hero Housing Finance Limited (Simulated KFS Draft)",
        "product": "Home Loan (HL)" if product_type == "HL" else "Loan Against Property (LAP)",
        "segment": segment.upper(),
        "sanctioned_amount": loan_amount,
        "tenure_months": tenure_months,
        "interest_rate_pct": interest_rate_pct,
        "rate_type": "Floating (External Benchmark Linked)",
        "emi": emi,
        "applied_fee_pct": applied_fee_pct,
        "max_published_fee_pct": fee_pct,
        "processing_fee": base_proc_fee,
        "legal_tech_fee": legal_tech_fee,
        "gst_18pct": gst_amount,
        "total_upfront_charges": total_upfront,
        "net_disbursed_amount": net_disbursed,
        "total_interest": total_interest,
        "total_amount_repayable": total_repayable,
        "effective_apr_pct": apr_pct,
        "cooling_off_days": int(policy.get("cooling_off_days", 3)),
        "penal_charge_note": "No compounding of penal charges; charged solely as penal charge per RBI circular.",
        "grievance_officer": "Principal Nodal Officer, Hero Housing Finance Ltd. (grievance@herohousingfinance.com)",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "amortization_preview": schedule,
    }


def generate_kfs_pdf(kfs: Dict[str, Any]) -> Path:
    out_path = GENERATED_PDF_DIR / f"{kfs['app_ref']}_KFS.pdf"
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"Key Fact Statement - {kfs['app_ref']}",
    )
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0F172A")
    red = colors.HexColor("#DC2626")
    slate = colors.HexColor("#475569")

    elems = [
        _build_pdf_header(
            "RBI KEY FACT STATEMENT (KFS) &amp; SANCTION SUMMARY",
            f"Prepared per RBI KFS Circular (Apr 15, 2024) &amp; Consolidated HFC Directions &nbsp;|&nbsp; "
            f"Ref: <b>{kfs['app_ref']}</b> &nbsp;|&nbsp; Date: {kfs['generated_at_utc'][:10]}",
            styles,
        ),
        Spacer(1, 5 * mm),
    ]

    summary_rows = [
        ["Parameter", "Disclosed Terms"],
        ["Applicant Name", kfs["applicant_name"]],
        ["Regulated Entity (Demo Template)", kfs["lender"]],
        ["Loan Product / Segment", f"{kfs['product']} — {kfs['segment']}"],
        ["Sanctioned Loan Amount", f"INR {kfs['sanctioned_amount']:,.0f}"],
        ["Tenure", f"{kfs['tenure_months']} months ({kfs['tenure_months']/12:.1f} years)"],
        ["Nominal Rate of Interest", f"{kfs['interest_rate_pct']:.2f}% p.a. ({kfs['rate_type']})"],
        ["Monthly Instalment (EMI)", f"INR {kfs['emi']:,.2f}"],
        ["Processing Fee ({:.1f}% / max {:.1f}%)".format(kfs["applied_fee_pct"], kfs["max_published_fee_pct"]), f"INR {kfs['processing_fee']:,.0f}"],
        ["Legal & Technical Assessment Fee", f"INR {kfs['legal_tech_fee']:,.0f}"],
        ["GST @ 18% on Fees", f"INR {kfs['gst_18pct']:,.0f}"],
        ["Total Upfront Charges", f"INR {kfs['total_upfront_charges']:,.0f}"],
        ["Net Disbursed Amount (to Borrower Bank)", f"INR {kfs['net_disbursed_amount']:,.0f}"],
        ["Total Interest Over Tenure", f"INR {kfs['total_interest']:,.0f}"],
        ["Total Amount Payable", f"INR {kfs['total_amount_repayable']:,.0f}"],
        ["EFFECTIVE APR (Newton-Raphson IRR)", f"{kfs['effective_apr_pct']:.2f}% p.a."],
        ["Cooling-Off / Look-Up Period", f"{kfs['cooling_off_days']} days penalty-free exit (principal + proportionate APR)"],
    ]
    t = Table(summary_rows, colWidths=[82 * mm, 100 * mm])
    t.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), navy),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.2),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("BACKGROUND", (0, 15), (-1, 15), colors.HexColor("#ECFDF5")),
            ("TEXTCOLOR", (1, 15), (1, 15), colors.HexColor("#047857")),
            ("FONTNAME", (0, 15), (-1, 15), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
            ("TOPPADDING", (0, 0), (-1, -1), 4.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ])
    )
    elems.append(t)
    elems.append(Spacer(1, 7 * mm))

    elems.append(Paragraph("<b>Indicative Repayment Schedule (First 6 Months)</b>", ParagraphStyle("Sec", parent=styles["Heading3"], fontSize=10, textColor=navy)))
    sched_rows = [["Month", "EMI (INR)", "Principal (INR)", "Interest (INR)", "Closing Balance (INR)"]]
    for row in kfs["amortization_preview"]:
        sched_rows.append([
            str(row["month"]),
            f"{row['emi']:,.2f}",
            f"{row['principal']:,.2f}",
            f"{row['interest']:,.2f}",
            f"{row['closing_balance']:,.2f}",
        ])
    ts = Table(sched_rows, colWidths=[22 * mm, 38 * mm, 40 * mm, 40 * mm, 42 * mm])
    ts.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#334155")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
            ("ALIGN", (0, 0), (0, -1), "CENTER"),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ])
    )
    elems.append(ts)
    elems.append(Spacer(1, 6 * mm))

    elems.append(Paragraph(
        f"<b>Fair Lending & Digital Lending Compliance Notes:</b><br/>"
        f"• Direct Disbursal: Funds transfer directly to borrower/seller account with zero LSP pooled pass-through.<br/>"
        f"• No Hidden Fees: No charge beyond those enumerated above may be levied without revised KFS disclosure.<br/>"
        f"• Penal Charge Norm: {kfs['penal_charge_note']}<br/>"
        f"• Grievance Redressal: {kfs['grievance_officer']}",
        ParagraphStyle("Note", parent=styles["Normal"], fontSize=7.6, textColor=slate, leading=11),
    ))
    elems.append(Spacer(1, 4 * mm))
    elems.append(Paragraph(
        "<i>Hackathon prototype disclaimer: Generated by PramaanUW for Hero Housing Fintech Challenge (i-Hack, IIT Bombay). Not a legally binding loan sanction.</i>",
        ParagraphStyle("Disc", parent=styles["Normal"], fontSize=6.8, textColor=red),
    ))
    doc.build(elems)
    return out_path


def generate_fpc_notice_pdf(
    app_ref: str,
    applicant_name: str,
    outcome: str,
    reasons_en: List[str],
    reasons_hi_roman: List[str],
    recommended_max_loan: float,
    policy_version_tag: str,
) -> Path:
    """Generate a Fair Practices Code written notice (English + Hindi) for REJECT / REFER outcomes."""
    out_path = GENERATED_PDF_DIR / f"{app_ref}_FPC_Notice.pdf"
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"Fair Practices Code Notice - {app_ref}",
    )
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0F172A")
    accent = colors.HexColor("#B45309") if outcome == "REFER" else colors.HexColor("#B91C1C")

    elems = [
        _build_pdf_header(
            "FAIR PRACTICES CODE — WRITTEN DECISION NOTICE",
            f"Ref: <b>{app_ref}</b> &nbsp;|&nbsp; Policy: {policy_version_tag} &nbsp;|&nbsp; "
            f"Date: {datetime.now(timezone.utc).strftime('%Y-%m-%d')} &nbsp;|&nbsp; Outcome: <b>{outcome}</b>",
            styles,
        ),
        Spacer(1, 5 * mm),
    ]

    status_box = Table(
        [[
            Paragraph(
                f"Dear <b>{applicant_name}</b>,<br/><br/>"
                f"Your mortgage application <b>{app_ref}</b> has been evaluated by PramaanUW's autonomous "
                f"NHB/RBI-compliant underwriting engine and placed under status: "
                f"<font color='{accent.hexval()}'><b>{outcome}</b></font>.",
                ParagraphStyle("Body", parent=styles["Normal"], fontSize=9, leading=13, textColor=navy),
            )
        ]],
        colWidths=[182 * mm],
    )
    status_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FEF2F2") if outcome == "REJECT" else colors.HexColor("#FFFBEB")),
        ("BOX", (0, 0), (-1, -1), 0.7, accent),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    elems.append(status_box)
    elems.append(Spacer(1, 6 * mm))

    elems.append(Paragraph("<b>Specific Decision Reasons (English — RBI Fair Practices Code)</b>", ParagraphStyle("S1", parent=styles["Heading3"], fontSize=10, textColor=navy)))
    for i, r in enumerate(reasons_en, 1):
        elems.append(Paragraph(f"{i}. {r}", ParagraphStyle("R1", parent=styles["Normal"], fontSize=8.6, leading=12.5, spaceAfter=3)))

    elems.append(Spacer(1, 4 * mm))
    elems.append(Paragraph("<b>Aavedak ke liye Spasht Kaaran (Hindi — Bilingual Accessibility)</b>", ParagraphStyle("S2", parent=styles["Heading3"], fontSize=10, textColor=navy)))
    for i, r in enumerate(reasons_hi_roman, 1):
        elems.append(Paragraph(f"{i}. {r}", ParagraphStyle("R2", parent=styles["Normal"], fontSize=8.6, leading=12.5, spaceAfter=3)))

    if recommended_max_loan > 0 and outcome == "REFER":
        elems.append(Spacer(1, 5 * mm))
        elems.append(Paragraph(
            f"<b>Alternative Eligible Offer Hint:</b> Based on current policy caps, your estimated eligible loan ceiling is "
            f"<b>INR {recommended_max_loan:,.0f}</b> (subject to credit exception / Video PD review within 24 hours).",
            ParagraphStyle("Alt", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#0F766E"), leading=12),
        ))

    elems.append(Spacer(1, 7 * mm))
    elems.append(Paragraph(
        "<b>Right to Appeal & Grievance Redressal / Shikayat Nivaran:</b><br/>"
        "• You may request a human re-review or submit updated income/title proof quoting reference <b>" + app_ref + "</b>.<br/>"
        "• Nodal Officer: <b>Principal Nodal Officer, Hero Housing Finance Ltd.</b> (grievance@herohousingfinance.com).<br/>"
        "• If unresolved within 30 days, you may escalate to the RBI Integrated Ombudsman Scheme (cms.rbi.org.in).<br/>"
        "• Protected attributes (gender, religion, caste) are strictly excluded from all scoring and policy decisions.",
        ParagraphStyle("G", parent=styles["Normal"], fontSize=7.8, textColor=colors.HexColor("#475569"), leading=11.5),
    ))
    elems.append(Spacer(1, 4 * mm))
    elems.append(Paragraph(
        "<i>Hackathon prototype disclaimer: Generated by PramaanUW for Hero Housing Fintech Challenge (i-Hack, IIT Bombay).</i>",
        ParagraphStyle("D", parent=styles["Normal"], fontSize=6.8, textColor=colors.HexColor("#DC2626")),
    ))
    doc.build(elems)
    return out_path
