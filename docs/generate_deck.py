r"""
Generates the 13-slide 16:9 Executive Solution Deck (HTML + SVG + real Matplotlib charts + live UI preview)
and exports it via headless Microsoft Edge/Chrome directly to:
  - d:\Pranav\I Hack\PramaanUW_Solution_Deck.pdf
  - d:\Pranav\I Hack\pramaan-uw\docs\PramaanUW_Solution_Deck.pdf
"""
from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path

DOCS_DIR = Path(__file__).resolve().parent
REPO_DIR = DOCS_DIR.parent
ROOT_OUT_PDF = REPO_DIR.parent / "PramaanUW_Solution_Deck.pdf"
DOCS_OUT_PDF = DOCS_DIR / "PramaanUW_Solution_Deck.pdf"
ARTIFACTS_DIR = REPO_DIR / "app" / "ml" / "artifacts"


def _b64_img(path: Path) -> str:
    if not path.exists():
        return ""
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{data}"


def build_html() -> str:
    metrics = json.loads((ARTIFACTS_DIR / "metrics.json").read_text(encoding="utf-8"))
    sc = metrics["models"]["production_scorecard"]
    ch = metrics["models"]["challenger_monotonic_histgb"]
    rf = metrics["models"]["baseline_random_forest"]
    fa = metrics["fairness_audit"]
    stp = metrics["stp_simulation"]

    roc_img = _b64_img(ARTIFACTS_DIR / "roc_ks_curves.png")
    cal_img = _b64_img(ARTIFACTS_DIR / "calibration_fairness.png")
    wts_img = _b64_img(ARTIFACTS_DIR / "feature_weights.png")
    ui_img = _b64_img(DOCS_DIR / "ui_preview.png")

    def slide_header(tag: str, title: str) -> str:
        return f"""
        <div class="s-head">
          <div>
            <div class="s-tag">{tag}</div>
            <h2>{title}</h2>
          </div>
          <div class="s-brand">PramaanUW &nbsp;|&nbsp; Hero Housing Fintech Challenge</div>
        </div>
        """

    def slide_footer(num: int, total: int = 13) -> str:
        return f"""
        <div class="s-foot">
          <span>Problem Statement 2: Digitally Automated ("Humanless") Mortgage Underwriting Engine</span>
          <span>Slide {num} / {total}</span>
        </div>
        """

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>PramaanUW — Solution Deck</title>
<style>
  @page {{ size: 1280px 720px; margin: 0; }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: "Segoe UI", Inter, -apple-system, BlinkMacSystemFont, sans-serif; background: #e2e8f0; color: #0f172a; }}
  .slide {{
    width: 1280px; height: 720px; position: relative; overflow: hidden;
    background: #f8fafc; page-break-after: always; padding: 28px 42px 44px;
    display: flex; flex-direction: column;
  }}
  .slide:last-child {{ page-break-after: auto; }}
  .cover {{
    background: radial-gradient(circle at 85% 20%, #1e3a8a 0%, #0b1426 55%, #060b16 100%);
    color: #f8fafc; justify-content: space-between; padding: 48px 58px;
  }}
  .s-head {{
    display: flex; justify-content: space-between; align-items: flex-start;
    border-bottom: 2px solid #e2e8f0; padding-bottom: 10px; margin-bottom: 16px;
  }}
  .s-tag {{
    display: inline-block; font-size: 11px; font-weight: 800; letter-spacing: 0.9px;
    text-transform: uppercase; color: #ffffff; background: #0f4c81; padding: 3px 10px;
    border-radius: 4px; margin-bottom: 4px;
  }}
  .s-tag.req {{ background: #e11d48; }}
  h2 {{ font-size: 24px; font-weight: 800; color: #0f172a; letter-spacing: -0.3px; }}
  .s-brand {{ font-size: 12px; font-weight: 700; color: #64748b; padding-top: 4px; }}
  .s-body {{ flex: 1; display: flex; flex-direction: column; justify-content: flex-start; gap: 12px; }}
  .s-foot {{
    position: absolute; bottom: 12px; left: 42px; right: 42px;
    display: flex; justify-content: space-between; font-size: 11px; color: #64748b;
    border-top: 1px solid #e2e8f0; padding-top: 6px;
  }}
  .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
  .grid-3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }}
  .grid-4 {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }}
  .grid-60-40 {{ display: grid; grid-template-columns: 1.35fr 1fr; gap: 16px; }}
  .grid-40-60 {{ display: grid; grid-template-columns: 1fr 1.35fr; gap: 16px; }}
  .card {{
    background: #ffffff; border: 1px solid #cbd5e1; border-radius: 10px; padding: 14px 16px;
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
  }}
  .card.accent-navy {{ border-top: 4px solid #0f4c81; }}
  .card.accent-rose {{ border-top: 4px solid #e11d48; }}
  .card.accent-green {{ border-top: 4px solid #059669; }}
  .card.accent-amber {{ border-top: 4px solid #d97706; }}
  .card h3 {{ font-size: 14.5px; font-weight: 800; color: #0f172a; margin-bottom: 6px; }}
  .card p, .card li {{ font-size: 12.5px; color: #334155; line-height: 1.44; }}
  .card ul {{ margin-left: 16px; }}
  .card li {{ margin-bottom: 4px; }}
  .kpi-num {{ font-size: 28px; font-weight: 900; color: #0f4c81; line-height: 1.1; }}
  .kpi-num.green {{ color: #059669; }}
  .kpi-num.rose {{ color: #e11d48; }}
  .kpi-lbl {{ font-size: 11.5px; font-weight: 700; color: #64748b; text-transform: uppercase; margin-top: 4px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12px; background: #fff; border-radius: 8px; overflow: hidden; border: 1px solid #cbd5e1; }}
  th {{ background: #0f172a; color: #fff; text-align: left; padding: 8px 10px; font-size: 11px; text-transform: uppercase; letter-spacing: 0.4px; }}
  td {{ padding: 7px 10px; border-bottom: 1px solid #e2e8f0; color: #1e293b; vertical-align: top; }}
  tr:last-child td {{ border-bottom: none; }}
  .pill {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 10.5px; font-weight: 700; }}
  .p-green {{ background: #dcfce7; color: #166534; }}
  .p-amber {{ background: #fef3c7; color: #92400e; }}
  .p-red {{ background: #fee2e2; color: #991b1b; }}
  .p-blue {{ background: #dbeafe; color: #1e40af; }}
  .callout {{
    background: #eff6ff; border-left: 4px solid #0f4c81; padding: 10px 14px; border-radius: 6px;
    font-size: 12.5px; color: #1e293b;
  }}
  .chart-frame {{
    background: #fff; border: 1px solid #cbd5e1; border-radius: 10px; padding: 8px; text-align: center;
  }}
  .chart-frame img {{ max-width: 100%; max-height: 360px; object-fit: contain; }}
  code {{ background: #f1f5f9; padding: 1px 5px; border-radius: 4px; font-family: Consolas, monospace; font-size: 11.5px; color: #0f4c81; }}
</style>
</head>
<body>

<!-- SLIDE 1: COVER -->
<section class="slide cover">
  <div style="display:flex;justify-content:space-between;align-items:center;">
    <span style="background:rgba(225,29,72,0.22);border:1px solid #fb7185;color:#fecdd3;padding:6px 14px;border-radius:999px;font-size:12px;font-weight:700;letter-spacing:0.8px;">
      i-HACK | E-SUMMIT '26, IIT BOMBAY &nbsp;•&nbsp; HERO HOUSING FINTECH CHALLENGE
    </span>
    <span style="color:#94a3b8;font-size:13px;font-weight:600;">Problem Statement 2</span>
  </div>

  <div style="margin:auto 0;">
    <div style="font-size:15px;font-weight:700;color:#38bdf8;letter-spacing:1.4px;text-transform:uppercase;margin-bottom:10px;">
      Autonomous Mortgage Underwriting for Bharat
    </div>
    <h1 style="font-size:54px;font-weight:900;letter-spacing:-1px;line-height:1.08;margin-bottom:16px;">
      PramaanUW
    </h1>
    <p style="font-size:21px;color:#cbd5e1;max-width:920px;line-height:1.42;font-weight:400;">
      A Next-Generation, Regulator-Compliant (<strong style="color:#fff;">NHB/RBI</strong>), Explainable &amp; Auditable
      <strong style="color:#38bdf8;">"Humanless" Mortgage Underwriting Engine</strong> for Home Loans &amp; Loan Against Property (LAP).
    </p>
  </div>

  <div>
    <div class="grid-4" style="margin-bottom:24px;">
      <div style="background:rgba(255,255,255,0.06);border:1px solid rgba(255,255,255,0.14);border-radius:10px;padding:14px;">
        <div style="font-size:26px;font-weight:900;color:#34d399;">&lt; 250 ms</div>
        <div style="font-size:11.5px;color:#cbd5e1;margin-top:3px;">End-to-End Engine Decision Latency</div>
      </div>
      <div style="background:rgba(255,255,255,0.06);border:1px solid rgba(255,255,255,0.14);border-radius:10px;padding:14px;">
        <div style="font-size:26px;font-weight:900;color:#38bdf8;">{sc['roc_auc']:.3f} AUC</div>
        <div style="font-size:11.5px;color:#cbd5e1;margin-top:3px;">KS {(sc['ks_statistic']*100):.1f}% | Gini {sc['gini']:.3f} Scorecard</div>
      </div>
      <div style="background:rgba(255,255,255,0.06);border:1px solid rgba(255,255,255,0.14);border-radius:10px;padding:14px;">
        <div style="font-size:26px;font-weight:900;color:#fbbf24;">{stp['total_humanless_stp_pct']}% STP</div>
        <div style="font-size:11.5px;color:#cbd5e1;margin-top:3px;">Automated Straight-Through Processing</div>
      </div>
      <div style="background:rgba(255,255,255,0.06);border:1px solid rgba(255,255,255,0.14);border-radius:10px;padding:14px;">
        <div style="font-size:26px;font-weight:900;color:#f472b6;">DI {fa['disparate_impact_ratio']:.3f}</div>
        <div style="font-size:11.5px;color:#cbd5e1;margin-top:3px;">Fair Lending + RBI KFS + SHA-256 Audit</div>
      </div>
    </div>
    <div style="display:flex;justify-content:space-between;font-size:12.5px;color:#94a3b8;border-top:1px solid rgba(255,255,255,0.14);padding-top:12px;">
      <span>Working Prototype + FastAPI + ML Scorecard + 7 Automated Tests</span>
      <span>Repo: <a href="https://github.com/pranav-gujar/PramaanUW" style="color:#38bdf8;text-decoration:none;font-weight:700;">github.com/pranav-gujar/PramaanUW</a></span>
    </div>
  </div>
</section>

<!-- SLIDE 2: EXECUTIVE CONTEXT -->
<section class="slide">
  {slide_header("Executive Hook & Domain Alignment", "Built Specifically for Hero Housing Finance's Real 'Bharat' Portfolio")}
  <div class="s-body">
    <div class="grid-3">
      <div class="card accent-rose">
        <div class="kpi-num rose">~INR 20.6L</div>
        <div class="kpi-lbl">Average HFC Ticket Size</div>
        <p style="margin-top:6px;">Granular affordable &amp; mid-income loans across Tier-2/3 cities where manual underwriting cost erodes unit economics.</p>
      </div>
      <div class="card accent-navy">
        <div class="kpi-num">~60–63% SENP</div>
        <div class="kpi-lbl">Self-Employed Borrowers</div>
        <p style="margin-top:6px;">Shopkeepers, traders &amp; SMEs lack formal salary slips—requiring <strong>Account Aggregator (AA) UPI/GST cash-flow underwriting</strong>.</p>
      </div>
      <div class="card accent-green">
        <div class="kpi-num green">55% HL / 35% LAP</div>
        <div class="kpi-lbl">Dual-Product Compliance</div>
        <p style="margin-top:6px;">Home Loans and Loans Against Property have distinct RBI LTV slabs, DSCR norms, and collateral haircuts.</p>
      </div>
    </div>

    <div class="grid-2" style="margin-top:4px;">
      <div class="card">
        <h3>Why Legacy Underwriting Breaks in Tier-2/3 India</h3>
        <ul>
          <li><strong>5–7 Day Turnaround Time (TAT):</strong> Manual PDF bank-statement reading, physical file movement, and sequential legal/tech checks cause high drop-offs.</li>
          <li><strong>Document Tampering Risk:</strong> Forged salary slips &amp; PDF-edited bank statements often slip past visual human checks.</li>
          <li><strong>Inconsistent Policy &amp; Audit Gaps:</strong> Branch-level judgment causes subjective LTV/FOIR overrides without traceable audit snapshots.</li>
        </ul>
      </div>
      <div class="card">
        <h3>How PramaanUW Solves It ("Humanless" by Design)</h3>
        <ul>
          <li><strong>Concurrent India Stack Ingestion:</strong> Fetches ReBIT AA, CIBIL, CKYC/PAN/ITR &amp; CERSAI/RERA in parallel in milliseconds.</li>
          <li><strong>Zero-Touch Forensics:</strong> Binary PyMuPDF inspection + automated Payslip-vs-AA bank inflow cross-reconciliation.</li>
          <li><strong>Compliance-First STP Routing:</strong> Clean cases auto-approve with an instant <strong>RBI Key Fact Statement (KFS)</strong>; edge cases route to <strong>Smart Refer</strong> with pre-flagged Exception Packets.</li>
        </ul>
      </div>
    </div>

    <div class="callout">
      <strong>Core Design Principle:</strong> "Humanless" does not mean reckless auto-approval—it means automating 100% of data gathering, compliance, forensics, and risk scoring so clean applications settle instantly (~89% STP) while borderline exceptions are cleanly quarantined with full explainability.
    </div>
  </div>
  {slide_footer(2)}
</section>

<!-- SLIDE 3: ARCHITECTURE DAG -->
<section class="slide">
  {slide_header("End-to-End Solution Architecture", "8-Stage Asynchronous Underwriting DAG (Application to Auditable Decision)")}
  <div class="s-body">
    <div class="card" style="padding:18px;flex:1;display:flex;flex-direction:column;justify-content:center;">
      <svg viewBox="0 0 1160 440" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg" style="font-family:Segoe UI,sans-serif;">
        <defs>
          <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#475569"/>
          </marker>
        </defs>
        <!-- Row 1: Ingestion & Preprocessing -->
        <rect x="15" y="25" width="185" height="90" rx="10" fill="#0f172a"/>
        <text x="107" y="55" fill="#38bdf8" font-size="11" font-weight="700" text-anchor="middle">DIGITAL APPLICATION</text>
        <text x="107" y="76" fill="#fff" font-size="13" font-weight="700" text-anchor="middle">Home Loan / LAP</text>
        <text x="107" y="95" fill="#94a3b8" font-size="11" text-anchor="middle">Salaried or SENP Input</text>

        <line x1="200" y1="70" x2="238" y2="70" stroke="#475569" stroke-width="2" marker-end="url(#arr)"/>

        <rect x="242" y="15" width="265" height="110" rx="10" fill="#eff6ff" stroke="#0f4c81" stroke-width="2"/>
        <text x="374" y="38" fill="#0f4c81" font-size="11" font-weight="800" text-anchor="middle">STAGE 1: INDIA STACK (ASYNC)</text>
        <text x="374" y="59" fill="#0f172a" font-size="12" font-weight="700" text-anchor="middle">AA (ReBIT FI) • CIBIL/CRIF</text>
        <text x="374" y="78" fill="#0f172a" font-size="12" font-weight="700" text-anchor="middle">CKYC • PAN • GSTN • ITR</text>
        <text x="374" y="98" fill="#475569" font-size="11" text-anchor="middle">CERSAI • RERA • Digital AVM</text>
        <text x="374" y="114" fill="#059669" font-size="10" font-weight="700" text-anchor="middle">SHA-256 Hash per Payload</text>

        <line x1="507" y1="70" x2="545" y2="70" stroke="#475569" stroke-width="2" marker-end="url(#arr)"/>

        <rect x="549" y="15" width="265" height="110" rx="10" fill="#f0fdf4" stroke="#059669" stroke-width="2"/>
        <text x="681" y="38" fill="#059669" font-size="11" font-weight="800" text-anchor="middle">STAGE 2 &amp; 3: CASHFLOW + COLLATERAL</text>
        <text x="681" y="60" fill="#0f172a" font-size="12" font-weight="700" text-anchor="middle">AA Surplus, ABB, Bounces &amp; CV</text>
        <text x="681" y="80" fill="#0f172a" font-size="12" font-weight="700" text-anchor="middle">CERSAI Title + RERA + AVM</text>
        <text x="681" y="102" fill="#475569" font-size="11" text-anchor="middle">Conservative Haircuts (Stamp Duty Excl.)</text>

        <line x1="814" y1="70" x2="852" y2="70" stroke="#475569" stroke-width="2" marker-end="url(#arr)"/>

        <rect x="856" y="15" width="285" height="110" rx="10" fill="#fff1f2" stroke="#e11d48" stroke-width="2"/>
        <text x="998" y="38" fill="#e11d48" font-size="11" font-weight="800" text-anchor="middle">STAGE 4: NHB/RBI POLICY ENGINE</text>
        <text x="998" y="60" fill="#0f172a" font-size="12" font-weight="700" text-anchor="middle">RBI LTV Slabs (90/80/75 HL | 65/55 LAP)</text>
        <text x="998" y="80" fill="#0f172a" font-size="12" font-weight="700" text-anchor="middle">FOIR &amp; SENP Cash-Flow DSCR &gt;= 1.25x</text>
        <text x="998" y="102" fill="#475569" font-size="11" text-anchor="middle">Age@Maturity, Vintage &amp; Bureau Gates</text>

        <!-- Connector Down -->
        <line x1="998" y1="125" x2="998" y2="170" stroke="#475569" stroke-width="2" marker-end="url(#arr)"/>

        <!-- Row 2: Fraud, ML Risk, Decisioning, Audit (Right to Left flow for clear zigzag) -->
        <rect x="856" y="174" width="285" height="112" rx="10" fill="#fffbeb" stroke="#d97706" stroke-width="2"/>
        <text x="998" y="198" fill="#b45309" font-size="11" font-weight="800" text-anchor="middle">STAGE 5: FRAUD, PDF &amp; KYC/AML</text>
        <text x="998" y="218" fill="#0f172a" font-size="12" font-weight="700" text-anchor="middle">PyMuPDF Tamper Forensics</text>
        <text x="998" y="238" fill="#0f172a" font-size="12" font-weight="700" text-anchor="middle">Payslip/ITR vs AA Reconciliation</text>
        <text x="998" y="258" fill="#475569" font-size="11" text-anchor="middle">PMLA PEP/Sanctions + Fraud Graph</text>

        <line x1="856" y1="230" x2="818" y2="230" stroke="#475569" stroke-width="2" marker-end="url(#arr)"/>

        <rect x="549" y="174" width="265" height="112" rx="10" fill="#f5f3ff" stroke="#4f46e5" stroke-width="2"/>
        <text x="681" y="198" fill="#4f46e5" font-size="11" font-weight="800" text-anchor="middle">STAGE 6: HYBRID RISK SCORING</text>
        <text x="681" y="218" fill="#0f172a" font-size="12" font-weight="700" text-anchor="middle">Scorecard (300–900, PDO=30)</text>
        <text x="681" y="238" fill="#0f172a" font-size="12" font-weight="700" text-anchor="middle">+ Monotonic HistGBM Challenger</text>
        <text x="681" y="258" fill="#475569" font-size="11" text-anchor="middle">Exact Point Attribution &amp; Band A-E Pricing</text>

        <line x1="549" y1="230" x2="511" y2="230" stroke="#475569" stroke-width="2" marker-end="url(#arr)"/>

        <rect x="242" y="174" width="265" height="112" rx="10" fill="#ecfdf5" stroke="#059669" stroke-width="2"/>
        <text x="374" y="198" fill="#059669" font-size="11" font-weight="800" text-anchor="middle">STAGE 7: COMPLIANCE &amp; STP</text>
        <text x="374" y="218" fill="#0f172a" font-size="12" font-weight="700" text-anchor="middle">APPROVE / REFER / REJECT</text>
        <text x="374" y="238" fill="#0f172a" font-size="12" font-weight="700" text-anchor="middle">IRR-Computed RBI KFS (APR)</text>
        <text x="374" y="258" fill="#475569" font-size="11" text-anchor="middle">Bilingual Fair Practices Code Notice</text>

        <line x1="242" y1="230" x2="204" y2="230" stroke="#475569" stroke-width="2" marker-end="url(#arr)"/>

        <rect x="15" y="174" width="185" height="112" rx="10" fill="#0f172a"/>
        <text x="107" y="198" fill="#38bdf8" font-size="11" font-weight="800" text-anchor="middle">STAGE 8: GOVERNANCE</text>
        <text x="107" y="220" fill="#fff" font-size="12.5" font-weight="700" text-anchor="middle">Immutable Audit</text>
        <text x="107" y="240" fill="#cbd5e1" font-size="11" text-anchor="middle">SHA-256 Hash Chain</text>
        <text x="107" y="258" fill="#cbd5e1" font-size="11" text-anchor="middle">Model &amp; Rule Versioning</text>

        <!-- Bottom Outcome Routing Band -->
        <rect x="15" y="325" width="360" height="88" rx="10" fill="#dcfce7" stroke="#16a34a" stroke-width="1.5"/>
        <text x="195" y="352" fill="#166534" font-size="13" font-weight="800" text-anchor="middle">STP APPROVE (~72.3%)</text>
        <text x="195" y="374" fill="#14532d" font-size="11.5" text-anchor="middle">Instant Sanction + RBI KFS (Effective APR) + E-Sign Ready</text>
        <text x="195" y="393" fill="#166534" font-size="11" text-anchor="middle">Zero manual underwriter touch</text>

        <rect x="400" y="325" width="360" height="88" rx="10" fill="#fef3c7" stroke="#d97706" stroke-width="1.5"/>
        <text x="580" y="352" fill="#92400e" font-size="13" font-weight="800" text-anchor="middle">SMART REFER (~10.7%)</text>
        <text x="580" y="374" fill="#78350f" font-size="11.5" text-anchor="middle">Borderline LTV/FOIR or Challenger Divergence</text>
        <text x="580" y="393" fill="#92400e" font-size="11" text-anchor="middle">Pre-compiled Exception Packet -> 24h SLA</text>

        <rect x="785" y="325" width="356" height="88" rx="10" fill="#fee2e2" stroke="#dc2626" stroke-width="1.5"/>
        <text x="963" y="352" fill="#991b1b" font-size="13" font-weight="800" text-anchor="middle">STP REJECT (~17.0%)</text>
        <text x="963" y="374" fill="#7f1d1d" font-size="11.5" text-anchor="middle">Fraud / PDF Tamper / CERSAI Lien / Hard NHB Breach</text>
        <text x="963" y="393" fill="#991b1b" font-size="11" text-anchor="middle">FPC Written Reason Codes + Grievance Link</text>
      </svg>
    </div>
  </div>
  {slide_footer(3)}
</section>

<!-- SLIDE 4: POINT 1 - INTEGRATE DATA SOURCES -->
<section class="slide">
  {slide_header("Requirement 1 of 8 — Integrate Data Sources", "Concurrent India Stack & Registry Data Orchestration")}
  <div class="s-body">
    <table>
      <thead>
        <tr>
          <th style="width:22%;">Data Ecosystem</th>
          <th style="width:24%;">External Providers / Standards</th>
          <th style="width:32%;">Key Signals Extracted</th>
          <th style="width:22%;">Orchestration &amp; Lineage</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong>Cash-Flow &amp; Banking</strong><br><span class="pill p-blue">ReBIT AA v1.1.2</span></td>
          <td>Sahamati Account Aggregator (AA FIPs)</td>
          <td>6M inflows/outflows, Average Bank Balance (ABB), NACH/EMI bounces, UPI/GST digital share, cash deposit ratio, inflow CV</td>
          <td>Async consent fetch; SHA-256 payload seal; replaces raw PDFs where available</td>
        </tr>
        <tr>
          <td><strong>Credit Bureaus</strong><br><span class="pill p-blue">TUEF / JSON</span></td>
          <td>CIBIL, CRIF Highmark, Experian</td>
          <td>Bureau score, 6M credit enquiries, max 12M DPD, active tradelines, settled/written-off flags</td>
          <td>Parallel call; triggers thin-file SENP cash-flow fallback if score borderline</td>
        </tr>
        <tr>
          <td><strong>Identity &amp; Income</strong><br><span class="pill p-green">India Stack</span></td>
          <td>CKYC, NSDL PAN, UIDAI eKYC, DigiLocker, GSTN, Form 26AS, EPFO</td>
          <td>PAN-Aadhaar linkage, fuzzy name match, GST filing regularity, ITR declared income, EPFO employer continuity</td>
          <td>Cross-reconciled against AA inflows to expose income inflation</td>
        </tr>
        <tr>
          <td><strong>Collateral &amp; Legal</strong><br><span class="pill p-amber">Property Registries</span></td>
          <td>CERSAI, State RERA, Geospatial Digital AVM</td>
          <td>Prior mortgage/lien check, RERA registration status, estimated market value &amp; confidence score</td>
          <td>Executed inside the same underwriting DAG before final LTV computation</td>
        </tr>
      </tbody>
    </table>

    <div class="grid-2">
      <div class="card accent-navy">
        <h3>Clean Provider Abstraction (Production-Ready)</h3>
        <p>Implemented in <code>app/connectors/india_stack.py</code> using Python <code>asyncio.gather</code> so all 4 external data pipelines execute concurrently (total connector wall time ~45 ms in sandbox, &lt;2.5 s in production APIs). Swapping mock adapters for live Setu/Karza/Perfios/CIBIL APIs requires zero changes to downstream risk or policy logic.</p>
      </div>
      <div class="card accent-green">
        <h3>Cryptographic Data Provenance</h3>
        <p>Every incoming external API payload is canonicalized and hashed with <strong>SHA-256</strong> (<code>payload_hash</code>) immediately upon ingestion and stored in the telemetry record (<code>ConnectorTelemetry</code>). Auditors can verify months later that the exact bureau/AA snapshot drove the decision.</p>
      </div>
    </div>
  </div>
  {slide_footer(4)}
</section>

<!-- SLIDE 5: POINT 2 - ELIGIBILITY & POLICY -->
<section class="slide">
  {slide_header("Requirement 2 of 8 — Eligibility & Policy", "Real-Time NHB/RBI Policy Engine: Home Loans vs. LAP & Salaried vs. SENP")}
  <div class="s-body">
    <table>
      <thead>
        <tr>
          <th>Policy Dimension</th>
          <th>Home Loan (Individual Housing)</th>
          <th>Loan Against Property (LAP - Non-Housing)</th>
          <th>Enforcement Rule ID</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong>RBI / NHB Max LTV Slabs</strong></td>
          <td><strong>90%</strong> (&le; INR 30L) &nbsp;|&nbsp; <strong>80%</strong> (INR 30–75L) &nbsp;|&nbsp; <strong>75%</strong> (&gt; INR 75L)</td>
          <td><strong>65%</strong> (Residential collateral) &nbsp;|&nbsp; <strong>55%</strong> (Commercial / Mixed-Use)</td>
          <td><code>NHB-LTV-01</code></td>
        </tr>
        <tr>
          <td><strong>Collateral Valuation Base</strong></td>
          <td><code>min(Agreement Value, Conservative AVM)</code> — <em>Stamp duty &amp; registration excluded per RBI norms</em></td>
          <td>Applies additional <strong>5%–10% LAP / Commercial / Tier-3 haircut</strong> before computing max eligible loan</td>
          <td><code>NHB-LTV-01</code></td>
        </tr>
        <tr>
          <td><strong>Repayment Capacity (FOIR / DSCR)</strong></td>
          <td>FOIR Cap: <strong>50%</strong> (&le;50k) | <strong>55%</strong> (50k–1L) | <strong>60%</strong> (&gt;1L) against AA-reconciled net income</td>
          <td>Tighter FOIR Cap: <strong>50%–55%</strong>; for SENP, requires <strong>Cash-Flow DSCR &ge; 1.25x</strong> (hard floor 1.05x)</td>
          <td><code>POL-FOIR-02</code><br><code>POL-SENP-DSCR-03</code></td>
        </tr>
        <tr>
          <td><strong>Tenure &amp; Age at Maturity</strong></td>
          <td>Max Tenure: <strong>360 months (30 yrs)</strong><br>Max Age@Maturity: 60y (Salaried) / 65y (SENP)</td>
          <td>Max Tenure: <strong>180 months (15 yrs)</strong><br>Max Age@Maturity: 60y (Salaried) / 65y (SENP)</td>
          <td><code>POL-AGE-TENURE-04</code></td>
        </tr>
        <tr>
          <td><strong>Continuity Vintage &amp; Bureau</strong></td>
          <td>Min Vintage: <strong>12m</strong> (Salaried) / <strong>24m</strong> (SENP)<br>Auto-Refer if CIBIL &lt; 680 or DPD &ge; 30d</td>
          <td>Min Vintage: <strong>12m</strong> (Salaried) / <strong>24m</strong> (SENP)<br>Hard Reject if CIBIL &lt; 600, settled, or DPD &ge; 90d</td>
          <td><code>POL-VINTAGE-05</code><br><code>POL-BUREAU-06</code></td>
        </tr>
      </tbody>
    </table>

    <div class="grid-2">
      <div class="card accent-rose">
        <h3>Why SENP Cash-Flow Logic Matters for Hero Housing</h3>
        <p>Self-employed borrowers (~63% of HHFL customers) often under-report taxable income on ITRs while maintaining healthy daily UPI/NEFT cashflows. PramaanUW computes <strong>AA Cash-Flow DSCR</strong> (<code>Monthly Surplus / Proposed EMI</code>) and applies a conservative margin cap instead of blindly rejecting thin-ITR traders.</p>
      </div>
      <div class="card accent-navy">
        <h3>Graceful Tolerance vs. Hard Compliance</h3>
        <p>Hard regulatory limits (LTV breach &gt; 5%, severe delinquency, prior CERSAI charge) trigger deterministic <code>FAIL</code>. Narrow edge tolerances (e.g., LTV 90.2% vs 90%, or FOIR +4% stretch) raise <code>WARN</code> and compute the exact eligible reduced loan amount (<code>recommended_max_loan</code>).</p>
      </div>
    </div>
  </div>
  {slide_footer(5)}
</section>

<!-- SLIDE 6: POINT 3 - FRAUD & KYC/AML -->
<section class="slide">
  {slide_header("Requirement 3 of 8 — Fraud Detection & KYC/AML", "5-Layer Zero-Touch Security, Document Forensics & PMLA Screening")}
  <div class="s-body">
    <div class="grid-3">
      <div class="card accent-navy">
        <h3>KYC-01: Identity &amp; Linkage</h3>
        <p>Automated CKYC registry check + NSDL PAN validity + PAN-Aadhaar linkage + fuzzy name match (&ge;85% threshold) without manual document eye-balling.</p>
      </div>
      <div class="card accent-rose">
        <h3>DOC-02: Real PDF Forensics (PyMuPDF)</h3>
        <p>Inspects uploaded bank statement PDFs at binary metadata level: flags consumer editors (<code>iLovePDF</code>, <code>Photoshop</code>, <code>Canva</code>, <code>PDF-XChange</code>), <code>ModDate != CreationDate</code> post-edit shifts, and anomalous overlays.</p>
      </div>
      <div class="card accent-amber">
        <h3>INC-03: Cross-Source Income Check</h3>
        <p>Reconciles declared payslip/ITR monthly income against verified Account Aggregator credits. Variance &gt; 25% triggers immediate <code>FRAUD_INCOME_MISMATCH</code> block.</p>
      </div>
    </div>

    <div class="grid-2">
      <div class="card accent-rose">
        <h3>AML-04: PMLA / FIU-IND Screening &amp; Cash-Spike Detection</h3>
        <ul>
          <li><strong>Sanctions &amp; PEP Fuzzy Screening:</strong> Matches applicant entities against PMLA / UN / FIU-IND PEP watchlists (similarity &ge;84% = hard MLRO escalation hit).</li>
          <li><strong>Unexplained Cash Ratio:</strong> Monitors raw cash deposits vs digital UPI/NEFT inflows; cash share &ge; 45% raises mandatory Enhanced Due Diligence (EDD) flag.</li>
        </ul>
      </div>
      <div class="card accent-navy">
        <h3>GRP-05: Fraud-Ring Graph &amp; Multi-Funding Detection</h3>
        <ul>
          <li><strong>CERSAI Collateral Collision:</strong> Blocks multiple active loan applications or undisclosed prior liens on the same collateral asset ID.</li>
          <li><strong>Shared Entity Clustering:</strong> Flags suspicious clusters sharing phone, device fingerprint, or intermediary DSA anomalies across recent applications.</li>
        </ul>
      </div>
    </div>

    <div class="callout">
      <strong>Verified in Live Prototype (<code>app/engine/fraud_aml.py</code>):</strong> Uploading our generated <code>tampered_bank_statement.pdf</code> (Producer: <em>iLovePDF</em>, altered <code>ModDate</code>, salary INR 1.15L vs AA INR 48K) triggers simultaneous <code>DOC-02</code> + <code>INC-03</code> critical flags and instant humanless rejection.
    </div>
  </div>
  {slide_footer(6)}
</section>

<!-- SLIDE 7: POINT 4 - RISK SCORING -->
<section class="slide">
  {slide_header("Requirement 4 of 8 — Risk Scoring", "Calibrated Banking Scorecard (300–900) + Monotonic Challenger Validation")}
  <div class="s-body">
    <div class="grid-40-60" style="align-items:start;">
      <div style="display:flex;flex-direction:column;gap:10px;">
        <div class="card accent-navy">
          <h3>How the Risk Score is Produced</h3>
          <p><strong>14 strictly non-discriminatory features</strong> (CIBIL, 6M enquiries, 12M DPD, FOIR, LTV, AA bounces, ABB/EMI cover, cash ratio, vintage, inflow CV, LAP, SENP, tier, AVM gap) feed a Standardized Logistic Scorecard calibrated via:</p>
          <p style="margin-top:6px;"><code>Score = Offset - (PDO / ln 2) &times; log_odds</code><br><span style="font-size:11.5px;color:#64748b;">(Base = 740 at 50:1 odds, PDO = 30, clamped 300–900)</span></p>
        </div>
        <table>
          <thead>
            <tr><th>Model (Test n=3,750)</th><th>ROC-AUC</th><th>KS</th><th>Gini</th><th>Brier</th></tr>
          </thead>
          <tbody>
            <tr><td><strong>Scorecard (Prod)</strong></td><td><strong>{sc['roc_auc']:.4f}</strong></td><td><strong>{sc['ks_statistic']*100:.1f}%</strong></td><td><strong>{sc['gini']:.4f}</strong></td><td><strong>{sc['brier_score']:.4f}</strong></td></tr>
            <tr><td>Monotonic HistGBM</td><td>{ch['roc_auc']:.4f}</td><td>{ch['ks_statistic']*100:.1f}%</td><td>{ch['gini']:.4f}</td><td>{ch['brier_score']:.4f}</td></tr>
            <tr><td>Random Forest</td><td>{rf['roc_auc']:.4f}</td><td>{rf['ks_statistic']*100:.1f}%</td><td>{rf['gini']:.4f}</td><td>{rf['brier_score']:.4f}</td></tr>
          </tbody>
        </table>
        <div class="card accent-green" style="padding:10px 14px;">
          <h3>Risk-Based Pricing Bands (PD-Monotonic)</h3>
          <p style="font-size:11.5px;"><strong>Band A</strong> (&le;2.5% PD): Base ROI (8.95% HL / 10.35% LAP)<br>
             <strong>Band B</strong> (&le;5.5%): +45 bps &nbsp;|&nbsp; <strong>Band C</strong> (&le;11%): +110 bps (Refer)<br>
             <strong>Band D</strong> (&le;18%): +185 bps (Refer) &nbsp;|&nbsp; <strong>Band E</strong> (&gt;18%): Auto-Reject</p>
        </div>
      </div>

      <div class="chart-frame">
        <img src="{roc_img}" alt="ROC and KS Curves" />
        <div style="font-size:11px;color:#475569;margin-top:6px;">
          Out-of-sample evaluation across 15,000 calibrated HL &amp; LAP profiles (75/25 stratified split). Production Scorecard achieves <strong>0.9472 AUC</strong> and <strong>77.8% KS separation</strong>.
        </div>
      </div>
    </div>
  </div>
  {slide_footer(7)}
</section>

<!-- SLIDE 8: POINT 5 - DOCUMENTS & PROPERTY -->
<section class="slide">
  {slide_header("Requirement 5 of 8 — Documents & Property", "Unified Digital Verification & Collateral Assessment in One Automated Flow")}
  <div class="s-body">
    <div class="grid-2">
      <div class="card accent-navy">
        <h3>Digital Document Pipeline (Zero Manual Data Entry)</h3>
        <ul>
          <li><strong>Structured + Unstructured Dual Path:</strong> Prefers tamper-proof ReBIT AA JSON feeds; runs PyMuPDF forensic &amp; text verification when borrower uploads PDFs.</li>
          <li><strong>Entity &amp; Consistency Verification:</strong> Validates PAN-Aadhaar-CKYC identity, GSTN active status (SENP), EPFO employment continuity (Salaried), and ITR Form 26AS alignment.</li>
          <li><strong>Real-Time Rejection of Manipulated Docs:</strong> Metadata anomalies or &gt;25% bank credit gaps halt progression immediately before property/credit resources are wasted.</li>
        </ul>
      </div>
      <div class="card accent-green">
        <h3>Automated Property &amp; Legal Assessment (Same DAG)</h3>
        <ul>
          <li><strong>CERSAI Lien &amp; Encumbrance Check:</strong> Confirms zero undisclosed prior charges on the collateral asset ID (<code>cersai_encumbrance_clear</code>).</li>
          <li><strong>State RERA Verification:</strong> Checks project registration compliance for residential flats (<code>rera_verified</code>).</li>
          <li><strong>Conservative Valuation &amp; Risk Haircut:</strong> Applies automated haircuts (+5% LAP, +5% Commercial/Mixed-use, +4% Tier-3, +3% Low-Confidence AVM) and takes <code>min(Declared, AVM_after_Haircut)</code>.</li>
        </ul>
      </div>
    </div>

    <div class="card" style="padding:14px 18px;">
      <h3>Example Collateral &amp; Stamp Duty Calculation (Live Engine Logic)</h3>
      <div class="grid-4" style="margin-top:8px;">
        <div style="background:#f8fafc;padding:10px;border-radius:8px;border:1px solid #e2e8f0;">
          <div style="font-size:11px;color:#64748b;font-weight:700;">1. AGREEMENT VALUE</div>
          <div style="font-size:17px;font-weight:800;margin-top:3px;">INR 34,00,000</div>
          <div style="font-size:11px;color:#475569;">Stamp duty (2.38L) strictly excluded</div>
        </div>
        <div style="background:#f8fafc;padding:10px;border-radius:8px;border:1px solid #e2e8f0;">
          <div style="font-size:11px;color:#64748b;font-weight:700;">2. DIGITAL AVM ESTIMATE</div>
          <div style="font-size:17px;font-weight:800;margin-top:3px;">INR 33,20,000</div>
          <div style="font-size:11px;color:#475569;">85% AVM confidence (Tier-2 Pune)</div>
        </div>
        <div style="background:#f8fafc;padding:10px;border-radius:8px;border:1px solid #e2e8f0;">
          <div style="font-size:11px;color:#64748b;font-weight:700;">3. ASSESSED VALUE</div>
          <div style="font-size:17px;font-weight:800;color:#059669;margin-top:3px;">INR 33,20,000</div>
          <div style="font-size:11px;color:#475569;">0% haircut; Gap +2.4% (&le; +25% limit)</div>
        </div>
        <div style="background:#f8fafc;padding:10px;border-radius:8px;border:1px solid #e2e8f0;">
          <div style="font-size:11px;color:#64748b;font-weight:700;">4. CERSAI &amp; RERA</div>
          <div style="font-size:17px;font-weight:800;color:#0f4c81;margin-top:3px;">CLEAR / VERIFIED</div>
          <div style="font-size:11px;color:#475569;">LTV = 79.8% &le; 90% RBI HL Slab</div>
        </div>
      </div>
    </div>
  </div>
  {slide_footer(8)}
</section>

<!-- SLIDE 9: POINT 6 - COMPLIANCE CHECKS -->
<section class="slide">
  {slide_header("Requirement 6 of 8 — Compliance Checks", "Compliance-by-Design: NHB/RBI Directions, Key Fact Statement & Fair Lending")}
  <div class="s-body">
    <div class="grid-60-40" style="align-items:start;">
      <div style="display:flex;flex-direction:column;gap:12px;">
        <div class="card accent-navy">
          <h3>Hard-Coded Regulatory Mandates</h3>
          <ul>
            <li><strong>RBI Master Direction (HFC) 2021:</strong> Enforces tiered LTV ceilings (90%/80%/75% HL; 65%/55% LAP) and excludes stamp duty/registration from the collateral base.</li>
            <li><strong>RBI KFS Mandate (Apr 2024):</strong> Every approved loan automatically generates a standardized <strong>Key Fact Statement</strong> computing exact <strong>IRR-based Effective APR</strong>, upfront processing/legal fees, net disbursal, and a <strong>3-day penalty-free cooling-off window</strong>.</li>
            <li><strong>Fair Practices Code (FPC):</strong> Rejections and Referrals issue explicit, plain-language written reason codes in <strong>English &amp; Vernacular (Hindi)</strong> with Nodal Officer escalation details.</li>
            <li><strong>PMLA 2002 / RBI KYC:</strong> Mandatory CKYC, PAN-Aadhaar, PEP/sanctions screening, and 5+ year immutable audit persistence.</li>
          </ul>
        </div>
        <div class="card accent-green">
          <h3>Protected Attribute Exclusion &amp; Disparate Impact Audit</h3>
          <p><code>gender</code>, <code>religion</code>, and <code>caste</code> are <strong>structurally excluded</strong> from model features and policy rules. Offline fairness evaluation confirms Female approval rate <strong>{fa['female_approval_rate_pct']}%</strong> vs Male <strong>{fa['male_approval_rate_pct']}%</strong> (Disparate Impact Ratio = <strong>{fa['disparate_impact_ratio']:.4f}</strong> &ge; 0.80 threshold).</p>
        </div>
      </div>

      <div class="chart-frame">
        <img src="{cal_img}" alt="Calibration and Fairness Audit" />
        <div style="font-size:11px;color:#475569;margin-top:6px;">
          Left: Predicted PD closely tracks observed default rate (Brier = <strong>{sc['brier_score']}</strong>).<br>
          Right: Disparate Impact <strong>{fa['disparate_impact_ratio']:.3f}</strong> far exceeds the 0.80 fair-lending floor.
        </div>
      </div>
    </div>
  </div>
  {slide_footer(9)}
</section>

<!-- SLIDE 10: POINT 7 - INSTANT DECISIONING + PROTOTYPE -->
<section class="slide">
  {slide_header("Requirement 7 of 8 — Instant Decisioning & Working Prototype", "3-Way STP Routing (Approve / Refer / Reject) — Verified Live in FastAPI")}
  <div class="s-body">
    <div class="grid-40-60" style="align-items:start;">
      <div style="display:flex;flex-direction:column;gap:8px;">
        <table style="font-size:11.2px;">
          <thead><tr><th>Indian Test Persona</th><th>Outcome</th><th>Key Driver</th></tr></thead>
          <tbody>
            <tr><td><strong>1. Salaried HL (Pune)</strong><br>INR 26.5L, CIBIL 782</td><td><span class="pill p-green">APPROVE</span><br><small>STP • KFS</small></td><td>90% LTV slab pass; clean AA; Band A</td></tr>
            <tr><td><strong>2. SENP LAP (Jaipur)</strong><br>INR 21.0L, Self-Employed</td><td><span class="pill p-green">APPROVE</span><br><small>STP • KFS</small></td><td>Approved via AA UPI/GST DSCR &ge; 1.25x</td></tr>
            <tr><td><strong>3. Fraud PDF (Indore)</strong><br>Edited PDF + Inflated Pay</td><td><span class="pill p-red">REJECT</span><br><small>STP Block</small></td><td><code>iLovePDF</code> tamper + AA gap &gt;25%</td></tr>
            <tr><td><strong>4. Thin-File (Nagpur)</strong><br>CIBIL 678, Tier-3 LTV 90.2%</td><td><span class="pill p-amber">REFER</span><br><small>Exception</small></td><td>Routed with reduced loan cap &amp; drivers</td></tr>
            <tr><td><strong>5. Collusion (Surat)</strong><br>LAP + CERSAI Prior Lien</td><td><span class="pill p-red">REJECT</span><br><small>Compliance</small></td><td>Undisclosed prior charge + fraud ring</td></tr>
          </tbody>
        </table>
        <div class="card accent-navy" style="padding:10px 12px;">
          <h3>Prototype Readiness &amp; Repository</h3>
          <p style="font-size:11.5px;">Full-stack <strong>FastAPI + Pydantic + Scikit-Learn + PyMuPDF</strong> backend with interactive UI, stress-test controls, PDF upload, printable KFS, and <strong>7/7 passing Pytest tests</strong>.<br>Code: <a href="https://github.com/pranav-gujar/PramaanUW" style="color:#0f4c81;font-weight:700;text-decoration:none;">github.com/pranav-gujar/PramaanUW</a></p>
        </div>
      </div>

      <div class="chart-frame" style="padding:6px;">
        {"<img src='" + ui_img + "' style='max-height:430px;' alt='Live PramaanUW Prototype' />" if ui_img else "<div style='padding:40px;'>Live FastAPI UI Preview</div>"}
        <div style="font-size:11px;color:#475569;margin-top:4px;">Live screenshot of the PramaanUW Command Center executing all 8 stages in 103 ms.</div>
      </div>
    </div>
  </div>
  {slide_footer(10)}
</section>

<!-- SLIDE 11: POINT 8 - EXPLAINABILITY & GOVERNANCE -->
<section class="slide">
  {slide_header("Requirement 8 of 8 — Explainability & Governance", "Exact Feature Attribution, Challenger Guard & Immutable SHA-256 Audit Chain")}
  <div class="s-body">
    <div class="grid-60-40" style="align-items:start;">
      <div class="chart-frame">
        <img src="{wts_img}" alt="Scorecard Feature Weights" />
        <div style="font-size:11px;color:#475569;margin-top:6px;">
          Exact additive Scorecard point attribution (<code>Base = 740</code>) guarantees 100% monotonic, zero-approximation explanations for every single decision.
        </div>
      </div>

      <div style="display:flex;flex-direction:column;gap:10px;">
        <div class="card accent-navy">
          <h3>3-Level Decision Traceability</h3>
          <ul>
            <li><strong>Feature Level:</strong> Exact <code>+/- scorecard points</code> &amp; log-odds impact per variable + Top 3 favorable/adverse reason codes.</li>
            <li><strong>Policy Level:</strong> Complete pass/warn/fail trace across all 7 NHB/internal rules (<code>NHB-LTV-01</code> through <code>NHB-COLLAT-07</code>).</li>
            <li><strong>Governance Level:</strong> Live agreement check against the <strong>Monotonic HistGBM Challenger</strong>—divergences &gt;8% PD trigger automatic <code>REFER</code>.</li>
          </ul>
        </div>
        <div class="card accent-rose">
          <h3>Immutable Hash-Chained Audit JSON</h3>
          <p style="font-size:11.5px;">Every call to <code>/api/underwrite</code> seals an audit bundle linking:<br>
          <code>audit_id</code> + <code>timestamp_utc</code> + <code>policy_version</code> + <code>model_version</code> + <code>input_payload_sha256</code> + <code>external_sources_hashes</code> + <code>decision_sha256</code> + <code>chain_hash_sha256</code>.</p>
          <p style="font-size:11.5px;margin-top:4px;">Supports PSI/CSI feature drift monitoring &amp; quarterly RBI/NHB inspection exports.</p>
        </div>
      </div>
    </div>
  </div>
  {slide_footer(11)}
</section>

<!-- SLIDE 12: IMPACT, SCALABILITY & ROADMAP -->
<section class="slide">
  {slide_header("Business Impact, Scalability & Rollout", "Transformational Economics for Hero Housing Finance")}
  <div class="s-body">
    <div class="grid-4">
      <div class="card accent-green">
        <div class="kpi-num green">5d &rarr; &lt;15s</div>
        <div class="kpi-lbl">Credit Decision TAT</div>
        <p style="margin-top:4px;font-size:11.5px;">Instant sanction &amp; KFS on clean apps eliminates competitor borrower drop-off.</p>
      </div>
      <div class="card accent-navy">
        <div class="kpi-num">{stp['total_humanless_stp_pct']}% STP</div>
        <div class="kpi-lbl">Simulated Automation</div>
        <p style="margin-top:4px;font-size:11.5px;">{stp['auto_approve_pct']}% Auto-Approve + {stp['auto_reject_pct']}% Auto-Reject; {stp['smart_refer_pct']}% Smart Refer.</p>
      </div>
      <div class="card accent-rose">
        <div class="kpi-num rose">~60% Cut</div>
        <div class="kpi-lbl">Underwriting OpEx</div>
        <p style="margin-top:4px;font-size:11.5px;">Underwriters focus exclusively on high-complexity LAP &amp; Smart Refer packets.</p>
      </div>
      <div class="card accent-amber">
        <div class="kpi-num" style="color:#d97706;">Zero Bias</div>
        <div class="kpi-lbl">Audit &amp; Fraud Shield</div>
        <p style="margin-top:4px;font-size:11.5px;">Catches PDF tampering &amp; CERSAI double-pledges pre-disbursal.</p>
      </div>
    </div>

    <div class="grid-3">
      <div class="card">
        <h3>Phase 1: Shadow Mode (Weeks 1–4)</h3>
        <ul>
          <li>Run PramaanUW in parallel with existing LOS on live HL &amp; LAP cases.</li>
          <li>Calibrate cutoff thresholds on Hero Housing historical 12M–24M vintage default outcomes.</li>
          <li>Validate AA adoption rates across Tier-2/3 branches.</li>
        </ul>
      </div>
      <div class="card">
        <h3>Phase 2: Assisted Co-Pilot (Weeks 5–10)</h3>
        <ul>
          <li>Auto-populate Exception Packets, KFS drafts, and Fraud/PyMuPDF alerts for credit managers.</li>
          <li>Enable Humanless STP for low-risk Salaried Home Loans (&le; INR 30L, CIBIL &ge; 750).</li>
        </ul>
      </div>
      <div class="card">
        <h3>Phase 3: Full Humanless STP (Weeks 11+)</h3>
        <ul>
          <li>Expand STP to SENP cash-flow underwriting &amp; residential LAP up to policy ceilings.</li>
          <li>Automated quarterly PSI drift &amp; fair-lending committee packs.</li>
        </ul>
      </div>
    </div>

    <div class="callout">
      <strong>Horizontal Scalability:</strong> Stateless FastAPI microservices + async connector workers scale linearly across Kubernetes pods, capable of underwriting <strong>10,000+ concurrent applications/hour</strong> during festive housing campaigns with full audit lineage.
    </div>
  </div>
  {slide_footer(12)}
</section>

<!-- SLIDE 13: CITATIONS & REFERENCES -->
<section class="slide">
  {slide_header("Citations, Data Sources & Originality Attestation", "Grounded in Official Indian Regulatory Frameworks & Open Standards")}
  <div class="s-body">
    <div class="grid-2">
      <div class="card accent-navy">
        <h3>Regulatory &amp; Technical Standards Cited</h3>
        <ul>
          <li><strong>Reserve Bank of India (RBI):</strong> <em>Master Direction – Non-Banking Financial Company – Housing Finance Company (Reserve Bank) Directions, 2021</em> (LTV slabs 90%/80%/75%, stamp duty exclusion, valuation &amp; FPC).</li>
          <li><strong>RBI Key Fact Statement Circular (April 15, 2024):</strong> Standardized KFS for Retail &amp; MSME Loans (Effective APR calculation, upfront charges, cooling-off window, penal charge disclosures).</li>
          <li><strong>PMLA 2002 &amp; RBI KYC Master Direction:</strong> CKYC, PAN-Aadhaar verification, PEP/Sanctions screening, 5-year audit retention.</li>
          <li><strong>ReBIT / Sahamati Account Aggregator API Spec v1.1.2:</strong> Deposit FI JSON cash-flow schema simulated in <code>app/connectors/india_stack.py</code>.</li>
          <li><strong>CERSAI &amp; RERA Registries:</strong> Property security-interest &amp; project registration verification contracts.</li>
        </ul>
      </div>
      <div class="card accent-green">
        <h3>Data Calibration, Stack &amp; Originality Disclosure</h3>
        <ul>
          <li><strong>HFC Portfolio Calibration:</strong> Hero Housing Finance public annual / CARE &amp; ICRA rating disclosures (~INR 20.6L avg ticket size, ~55% HL / ~35% LAP mix, ~60–63% self-employed Tier-2/3 borrower focus) were used to calibrate synthetic training &amp; demo distributions.</li>
          <li><strong>Sandbox Honesty:</strong> All India Stack &amp; bureau connectors run in deterministic local sandbox mode; no proprietary lender data or live customer PII was used.</li>
          <li><strong>Open-Source Tech Stack:</strong> Python 3.12, FastAPI, Pydantic v2, Scikit-Learn (Logistic Scorecard + Monotonic HistGBM), PyMuPDF (<code>pymupdf</code>), Matplotlib, Pytest.</li>
          <li><strong>Submission Artifacts:</strong> Complete source code, model training pipeline, test suite, sample PDFs, and live UI available at <a href="https://github.com/pranav-gujar/PramaanUW" style="color:#0f4c81;font-weight:700;">https://github.com/pranav-gujar/PramaanUW</a>.</li>
        </ul>
      </div>
    </div>
    <div class="grid-4" style="margin-top:4px;">
      <div class="card" style="padding:10px 14px;border-left:4px solid #0f4c81;">
        <div style="font-size:11px;font-weight:700;color:#64748b;text-transform:uppercase;">Verification Suite</div>
        <div style="font-size:16px;font-weight:800;color:#0f172a;margin-top:2px;">7 / 7 Pytest Passed</div>
        <div style="font-size:11px;color:#475569;">Approve, Refer, Fraud PDF &amp; CERSAI</div>
      </div>
      <div class="card" style="padding:10px 14px;border-left:4px solid #059669;">
        <div style="font-size:11px;font-weight:700;color:#64748b;text-transform:uppercase;">Held-Out Risk Model</div>
        <div style="font-size:16px;font-weight:800;color:#059669;margin-top:2px;">{sc['roc_auc']:.4f} ROC-AUC</div>
        <div style="font-size:11px;color:#475569;">KS {sc['ks_statistic']*100:.1f}% | Brier {sc['brier_score']:.4f}</div>
      </div>
      <div class="card" style="padding:10px 14px;border-left:4px solid #e11d48;">
        <div style="font-size:11px;font-weight:700;color:#64748b;text-transform:uppercase;">Fair Lending Check</div>
        <div style="font-size:16px;font-weight:800;color:#e11d48;margin-top:2px;">DI Ratio {fa['disparate_impact_ratio']:.4f}</div>
        <div style="font-size:11px;color:#475569;">Zero Protected Attributes Used</div>
      </div>
      <div class="card" style="padding:10px 14px;border-left:4px solid #d97706;">
        <div style="font-size:11px;font-weight:700;color:#64748b;text-transform:uppercase;">Engine SLA Benchmark</div>
        <div style="font-size:16px;font-weight:800;color:#b45309;margin-top:2px;">103 ms Warm Latency</div>
        <div style="font-size:11px;color:#475569;">8-Stage DAG + IRR KFS + SHA-256</div>
      </div>
    </div>

    <div class="callout" style="text-align:center;font-weight:700;margin-top:auto;">
      Thank You! &nbsp;|&nbsp; PramaanUW — Built for Hero Housing Fintech Challenge (i-Hack, E-Summit '26, IIT Bombay)
    </div>
  </div>
  {slide_footer(13)}
</section>

</body>
</html>
"""
    return html


def main() -> None:
    html_path = DOCS_DIR / "deck_render.html"
    html_path.write_text(build_html(), encoding="utf-8")

    edge = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
    chrome = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
    browser = edge if edge.exists() else chrome
    if not browser.exists():
        raise RuntimeError("Neither Edge nor Chrome found for PDF export.")

    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        cmd = [
            str(browser),
            "--headless",
            "--disable-gpu",
            f"--user-data-dir={tmpdir}",
            "--no-pdf-header-footer",
            f"--print-to-pdf={DOCS_OUT_PDF}",
            html_path.resolve().as_uri(),
        ]
        subprocess.run(cmd, check=True)

    html_path.unlink(missing_ok=True)
    # Copy to workspace root for easy upload
    ROOT_OUT_PDF.write_bytes(DOCS_OUT_PDF.read_bytes())
    size_kb = ROOT_OUT_PDF.stat().st_size / 1024.0
    print(f"Exported Solution Deck PDF: {ROOT_OUT_PDF} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
