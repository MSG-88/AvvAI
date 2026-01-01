# Personal AI Assistant (Local-first, LM Studio)

Privacy-preserving executive assistant that runs entirely on your Windows 11 machine. It ingests Gmail and Google Drive, builds a RAG index, stores structured reminders, and serves a LAN/mobile-friendly Streamlit UI.

## Stack & Layout
- Python 3.10, FastAPI backend (`personal_ai/backend`)
- LM Studio OpenAI-compatible endpoint for chat & embeddings
- FAISS semantic store + SQLite structured memory
- Streamlit web UI (`personal_ai/frontend/streamlit_app.py`)
- Data & caches under `personal_ai/data/*`

## Prerequisites
1. Windows 11 with Python 3.10 and a venv (`python -m venv .venv && .venv\Scripts\activate`).
2. Install deps: `pip install -r requirements.txt`.
3. LM Studio running with an OpenAI-compatible server. Example env:
   - `PAI_LM_STUDIO_BASE_URL=http://127.0.0.1:1234/v1`
   - `PAI_LM_STUDIO_API_KEY=lm-studio`
   - `PAI_CHAT_MODEL=<model-name>`
   - `PAI_EMBEDDING_MODEL=<embedding-model>`
4. Set an API key for the backend: `set PAI_API_KEY=choose-a-strong-key`.

## Running
- Backend (FastAPI + scheduler): `personal_ai\scripts\start_backend.bat`
- Streamlit UI (desktop/mobile/LAN): `personal_ai\scripts\start_ui.bat`
- Public/tunneled mode (LM Studio remote URL): edit `personal_ai\scripts\start_public.bat` and run it.

## Gmail Setup (read-only)
1. Create OAuth credentials in Google Cloud Console (Desktop app). Download `credentials.json` and save as `google_client_secret.json` in the repo root.
2. Scopes: `https://www.googleapis.com/auth/gmail.readonly`.
3. First run of `/sync/gmail` triggers the consent screen and stores an encrypted token at `personal_ai/data/gmail_token.bin` (Fernet key at `personal_ai/data/fernet.key`; keep it safe).
4. Gmail messages and attachments are cached to `personal_ai/data/gmail_cache/`, chunked, embedded, and pushed into FAISS plus structured reminders (expiry dates, subscriptions, spends).

## Google Drive Setup
1. Use the same `google_client_secret.json` and consent flow.
2. Scopes: `https://www.googleapis.com/auth/drive.readonly`.
3. `/sync/drive` downloads updated files to `personal_ai/data/drive_cache/` and ingests them into the vector store. Only changed files are re-embedded.

## Memory System
- **Semantic memory**: `FAISS` index at `personal_ai/data/vector_db/index.faiss` with metadata alongside (`meta.pkl`).
- **Structured memory**: SQLite at `personal_ai/data/vector_db/memory.sqlite` storing reminders, finance, subscriptions, and other events.
- `personal_ai/backend/memory/long_term.py` wraps both stores; reminders live in `memory_store.MemoryEvent`.

## Reminder & Proactive Logic
- Email entity extraction looks for renewal/expiry/due-date phrases and spending amounts (INR/USD/EUR/GBP/etc.).
- Detected events are inserted into structured memory with confidence scores.
- Upcoming reminders are returned via `GET /reminders` and shown in the UI. Customize extraction rules in `connectors/gmail.py`.

## Daily Briefing
- Scheduler runs hourly and generates a morning briefing (UTC time window configured via `PAI_BRIEFING_HOUR_UTC`/`MINUTE`).
- Briefing combines upcoming deadlines and recent finance events; result is stored at `personal_ai/data/vector_db/briefing.json` and served by `GET /briefing`.

## Outside-LAN Access
- LM Studio can expose a tunnel; set `PAI_PUBLIC_BASE_URL` or edit `start_public.bat` to point the backend at the remote LM Studio URL. Keep the same API key on clients and never expose without TLS.

## Security Notes
- All endpoints require `x-api-key`.
- OAuth tokens are encrypted with Fernet; rotate `personal_ai/data/fernet.key` to revoke tokens.
- Data stays on-device; no cloud inference is used.
- Review and rotate API keys regularly, and restrict public exposure to trusted clients only.

