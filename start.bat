@echo off
title PramaanUW - Mortgage Underwriting Portal
echo =====================================================================
echo   PramaanUW - Mortgage Underwriting Portal (Hero Housing Finance)
echo   Open in browser: http://127.0.0.1:8000
echo =====================================================================
cd /d "%~dp0backend"
set PYTHONPATH=%~dp0backend
start "" http://127.0.0.1:8000
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
