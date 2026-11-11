"""
PramaanUW FastAPI Application Server.
Serves the interactive Fintech Underwriting Command Center UI + REST APIs.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
import json
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.engine.decisioning import run_underwriting_pipeline
from app.engine.risk_model import preload_risk_artifacts
from app.schemas.underwriting import LoanApplicationRequest, UnderwritingDecisionResponse
from data.generate_sample_pdfs import create_sample_pdfs
from data.scenarios import list_scenarios

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
ARTIFACTS_DIR = BASE_DIR / "ml" / "artifacts"
SAMPLES_DIR = BASE_DIR.parent / "data" / "samples"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if not (SAMPLES_DIR / "clean_bank_statement.pdf").exists():
        create_sample_pdfs()
    if (ARTIFACTS_DIR / "risk_artifacts.pkl").exists():
        preload_risk_artifacts()
    yield


app = FastAPI(
    title="PramaanUW — Autonomous NHB-Compliant Mortgage Underwriting Engine",
    version="1.0.0",
    description="Humanless end-to-end Home Loan & LAP underwriting engine with India Stack connectors, "
                "NHB/RBI policy rules, fraud/PDF forensics, explainable scorecard, KFS, and SHA-256 audit trail.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

if ARTIFACTS_DIR.exists():
    app.mount("/artifacts", StaticFiles(directory=str(ARTIFACTS_DIR)), name="artifacts")


@app.get("/", response_class=HTMLResponse)
def serve_ui() -> HTMLResponse:
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        return HTMLResponse("<h1>PramaanUW UI missing</h1>", status_code=404)
    return HTMLResponse(index_path.read_text(encoding="utf-8"))


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "engine": "PramaanUW", "version": "1.0.0"}


@app.get("/api/scenarios")
def get_scenarios() -> dict:
    return {"scenarios": list_scenarios()}


@app.get("/api/metrics")
def get_model_metrics() -> dict:
    metrics_path = ARTIFACTS_DIR / "metrics.json"
    if not metrics_path.exists():
        raise HTTPException(status_code=404, detail="Model metrics not trained yet")
    return json.loads(metrics_path.read_text(encoding="utf-8"))


@app.get("/api/sample-pdf/{mode}")
def download_sample_pdf(mode: str) -> FileResponse:
    if mode.lower() == "clean":
        p = SAMPLES_DIR / "clean_bank_statement.pdf"
    elif mode.lower() == "tampered":
        p = SAMPLES_DIR / "tampered_bank_statement.pdf"
    else:
        raise HTTPException(status_code=400, detail="Mode must be 'clean' or 'tampered'")
    if not p.exists():
        create_sample_pdfs()
    return FileResponse(path=str(p), filename=p.name, media_type="application/pdf")


@app.post("/api/underwrite", response_model=UnderwritingDecisionResponse)
async def underwrite_json(req: LoanApplicationRequest) -> UnderwritingDecisionResponse:
    return await run_underwriting_pipeline(req)


@app.post("/api/underwrite-with-pdf", response_model=UnderwritingDecisionResponse)
async def underwrite_multipart(
    application_json: str = Form(...),
    statement_pdf: Optional[UploadFile] = File(default=None),
) -> UnderwritingDecisionResponse:
    try:
        req = LoanApplicationRequest.model_validate_json(application_json)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Invalid application JSON: {exc}") from exc

    pdf_bytes: Optional[bytes] = None
    pdf_name = "uploaded.pdf"
    if statement_pdf is not None and statement_pdf.filename:
        pdf_bytes = await statement_pdf.read()
        pdf_name = statement_pdf.filename

    return await run_underwriting_pipeline(req, uploaded_pdf_bytes=pdf_bytes, uploaded_pdf_name=pdf_name)
