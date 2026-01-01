@echo off
setlocal
cd /d "%~dp0.."
if exist ".venv\Scripts\activate.bat" (
    call ".venv\Scripts\activate.bat"
)
rem Point to LM Studio's remote tunnel URL if applicable
rem Example: set LM_STUDIO_BASE_URL=https://your-tunnel-url/v1
rem Ensure the same API key is configured both locally and remotely
uvicorn personal_ai.backend.main:app --host 0.0.0.0 --port 8000
