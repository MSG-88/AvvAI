@echo off
setlocal
cd /d "%~dp0.."
if exist ".venv\Scripts\activate.bat" (
    call ".venv\Scripts\activate.bat"
)
set BACKEND_URL=http://127.0.0.1:8000
streamlit run personal_ai/frontend/streamlit_app.py --server.port 8501 --server.address 0.0.0.0
