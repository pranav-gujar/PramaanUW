"""Official Credit Appraisal Memo (CAM) PDF Generator for Credit Officers & Committees.

Compiles a complete, logo-branded underwriting CAM in pure Python (ReportLab):
Borrower profile, Collateral & ₹10L stamp-duty note, NHB/RBI Policy rules, Scorecard point drivers,
Fraud/Forensics check, Video PD note, Officer remarks, and SHA-256 audit seal.
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.config import GENERATED_PDF_DIR
from app.engine.kfs_pdf import _build_pdf_header


def generate_cam_pdf(detail: Dict[str, Any]) -> Path:
    app_ref = detail["app_ref"]
    out_path = GENERATED_PDF_DIR / f"{app_ref}_CAM.pdf"
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=13 * mm,
        rightMargin=13 * mm,
        topMargin=13 * mm,
        bottomMargin=13 * mm,
        title=f"Credit Appraisal Memo - {app_ref}",
    )
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0F172A")
    slate = colors.HexColor("#475569")
    border = colors.HexColor("#CBD5E1")
    bg_alt = colors.HexColor("#F8FAFC")
    sec_style = ParagraphStyle("Sec", parent=styles["Heading3"], fontSize=9.2, textColor=navy, spaceBefore=6, spaceAfter=3)
    body_style = ParagraphStyle("Body", parent=styles["Normal"], fontSize=7.6, textColor=navy, leading=10.5)

    dp = detail.get("decision_payload") or {}
    col = dp.get("collateral") or {}
    pol = dp.get("policy") or {}
    risk = dp.get("risk") or {}
    fraud = dp.get("fraud") or {}
    vpd = dp.get("video_pd") or {}
    clm = dp.get("colending") or {}

    outcome_text = {
        "APPROVE": "APPROVED (STP)",
        "REFER": "UNDER REVIEW (SMART REFER)",
        "REJECT": "DECLINED",
    }.get(detail["outcome"], detail["outcome"])

    elems = [
        _build_pdf_header(
            "INTERNAL CREDIT APPRAISAL MEMO (CAM)",
            f"Ref: <b>{app_ref}</b> &nbsp;|&nbsp; Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} &nbsp;|&nbsp; "
            f"Policy: {detail.get('policy_version_tag', '')} &nbsp;|&nbsp; Decision: <b>{outcome_text}</b>",
            styles,
        ),
        Spacer(1, 3 * mm),
    ]

    # 1. Executive Summary
    elems.append(Paragraph("<b>1. Executive Loan Summary</b>", sec_style))
    exec_rows = [
        ["Applicant Name", detail["applicant_name"], "Loan Product / Segment", f"{detail['product_type']} / {detail['segment'].upper()}"],
        ["PAN / Mobile", f"{detail.get('pan', '')} / {detail.get('phone', '')}", "City / Tier", f"{detail['city']} ({detail['city_tier']})"],
        ["Requested Amount", f"INR {detail['loan_amount']:,.0f}", "Tenure / EMI", f"{detail['tenure_months']}m / INR {detail.get('proposed_emi', 0):,.0f}"],
        ["Nominal Rate / APR", f"{detail['interest_rate_pct']}% / {detail['apr_pct']}% APR", "Score / Grade / PD", f"{detail['scorecard_score']}/900 ({detail['risk_band']}) / {detail['pd_scorecard']*100:.2f}%"],
        ["LTV (vs Cap)", f"{detail['effective_ltv']*100:.1f}% (cap {detail.get('ltv_cap', 0)*100:.0f}%)", "FOIR (vs Cap)", f"{detail['effective_foir']*100:.1f}% (cap {detail.get('foir_cap', 0)*100:.0f}%)"],
        ["Video PD Gate", "REQUIRED" if detail["video_pd_required"] else "SKIPPED", "Max Eligible Loan", f"INR {detail.get('recommended_max_loan', 0):,.0f}"],
        ["Co-Lending (80:20)", "ELIGIBLE" if clm.get("eligible") else "ON-BOOK 100%", "Blended Rate / Freed", f"{clm.get('blended_rate_pct', detail['interest_rate_pct'])}% / INR {clm.get('hhfl_capital_freed', 0):,.0f}"],
    ]
    if detail.get("bank_name") or detail.get("pincode"):
        exec_rows.append([
            "PIN / State",
            f"{detail.get('pincode') or '-'} / {detail.get('state') or '-'}",
            "Bank / IFSC",
            f"{detail.get('bank_name') or '-'} ({detail.get('bank_ifsc') or '-'})",
        ])
    t_exec = Table(exec_rows, colWidths=[35 * mm, 57 * mm, 37 * mm, 55 * mm])
    t_exec.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 7.6),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ("TEXTCOLOR", (0, 0), (0, -1), slate),
        ("TEXTCOLOR", (2, 0), (2, -1), slate),
        ("BACKGROUND", (0, 0), (-1, -1), colors.white),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, bg_alt]),
        ("GRID", (0, 0), (-1, -1), 0.35, border),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
    ]))
    elems.append(t_exec)

    # 2. Collateral Assessment
    elems.append(Paragraph("<b>2. Collateral Valuation & Title Routing</b>", sec_style))
    col_rows = [
        ["Title Class", "Agreement Value", "Raw AVM", "Total Haircut", "Assessed Value", "Valuation Route"],
        [
            detail["collateral_type"].replace("_", " ").title(),
            f"INR {col.get('agreement_value', 0):,.0f}",
            f"INR {col.get('raw_avm_value', 0):,.0f}",
            f"{col.get('haircut_breakdown', {}).get('total_haircut_pct', 0)}%",
            f"INR {col.get('assessed_value', 0):,.0f}",
            detail.get("collateral_route", "DIGITAL_AVM"),
        ],
    ]
    t_col = Table(col_rows, colWidths=[30 * mm, 32 * mm, 30 * mm, 24 * mm, 32 * mm, 36 * mm])
    t_col.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("GRID", (0, 0), (-1, -1), 0.35, border),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
    ]))
    elems.append(t_col)
    elems.append(Paragraph(f"<i>Stamp Duty Note: {col.get('stamp_duty_rule_note', '')}</i>", ParagraphStyle("N", parent=body_style, textColor=slate, spaceBefore=2)))

    # 3. Policy Rules Table
    elems.append(Paragraph("<b>3. NHB / RBI Policy & Credit Rule Trace</b>", sec_style))
    pol_rows = [["Rule ID", "Check", "Observed", "Threshold", "Status"]]
    for r in (pol.get("rules") or []):
        pol_rows.append([r["rule_id"], r["title"], str(r["observed"]), str(r["threshold"]), r["status"]])
    t_pol = Table(pol_rows, colWidths=[24 * mm, 76 * mm, 32 * mm, 32 * mm, 20 * mm])
    t_pol.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#334155")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, bg_alt]),
        ("GRID", (0, 0), (-1, -1), 0.35, border),
        ("ALIGN", (4, 0), (4, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    elems.append(t_pol)

    # 4. Risk Scorecard Drivers
    elems.append(Paragraph("<b>4. Credit Scorecard Attribution & Dual-Model Check</b>", sec_style))
    attr_rows = [["Factor", "Observed Value", "Point Impact"]]
    for a in (risk.get("attributions") or [])[:6]:
        sign = "+" if a["points_impact"] >= 0 else ""
        attr_rows.append([a["label"], str(a["observed"]), f"{sign}{a['points_impact']} pts"])
    t_attr = Table(attr_rows, colWidths=[106 * mm, 42 * mm, 36 * mm])
    t_attr.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#334155")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.4),
        ("ALIGN", (2, 0), (2, -1), "RIGHT"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, bg_alt]),
        ("GRID", (0, 0), (-1, -1), 0.35, border),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    elems.append(t_attr)
    elems.append(Paragraph(
        f"Challenger Monotonic Model PD: <b>{detail.get('pd_challenger', 0)*100:.2f}%</b> &nbsp;|&nbsp; Status: <b>{risk.get('challenger_status', 'CONVERGED')}</b>",
        ParagraphStyle("C", parent=body_style, textColor=slate, spaceBefore=2),
    ))

    # 5. Fraud, AML & Video PD
    elems.append(Paragraph("<b>5. Fraud, Forensics & Video PD Summary</b>", sec_style))
    elems.append(Paragraph(
        f"Fraud Risk Score: <b>{fraud.get('fraud_score', 0)}/100</b> &nbsp;|&nbsp; Document Tamper: <b>{'YES' if detail.get('tamper_detected') else 'NO'}</b> &nbsp;|&nbsp; "
        f"Shared Entity Collisions: <b>{detail.get('fraud_graph', {}).get('collision_apps', 0)}</b><br/>"
        f"Video PD Recommendation: <b>{vpd.get('reason', '-')}</b>",
        body_style,
    ))
    for f in (fraud.get("flags") or []):
        elems.append(Paragraph(f"• <font color='#B91C1C'><b>[{f['severity']}] {f['title']}:</b></font> {f['detail']}", body_style))

    # 6. Review Remarks & Audit Seal
    reviews: List[Dict[str, Any]] = detail.get("review_actions") or []
    if reviews:
        elems.append(Paragraph("<b>6. Credit Officer Review Notes</b>", sec_style))
        for rv in reviews:
            elems.append(Paragraph(
                f"• <b>{rv['reviewer_name']}</b> ({rv['previous_outcome']} → <b>{rv['new_outcome']}</b>): {rv['notes']}",
                body_style,
            ))

    elems.append(Spacer(1, 5 * mm))
    elems.append(Paragraph(
        f"<b>Cryptographic Audit Seal:</b> Input SHA-256: <font name='Courier' size='6.5'>{detail.get('input_sha256', '')[:40]}…</font> "
        f"&nbsp;|&nbsp; Audit Event: <b>{dp.get('audit_event_id', '-')}</b><br/>"
        f"<i>Internal appraisal template generated by PramaanUW for Hero Housing Fintech Challenge (i-Hack, IIT Bombay).</i>",
        ParagraphStyle("Seal", parent=body_style, fontSize=7, textColor=slate),
    ))

    doc.build(elems)
    return out_path
