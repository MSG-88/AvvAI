@echo off
setlocal
cd /d "%~dp0.."
if exist ".venv\Scripts\activate.bat" (
    call ".venv\Scripts\activate.bat"
)
rem Set PAI_API_KEY before running for proper protection
uvicorn personal_ai.backend.main:app --host 0.0.0.0 --port 8000 --reload
