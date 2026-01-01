from __future__ import annotations

import os
import requests
import streamlit as st


BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")

st.set_page_config(page_title="Personal AI", layout="wide")

if "api_key" not in st.session_state:
    st.session_state.api_key = os.getenv("PAI_API_KEY", "change-me")


def call_api(path: str, method: str = "get", payload: dict | None = None):
    url = f"{BACKEND_URL.rstrip('/')}/{path.lstrip('/')}"
    headers = {"x-api-key": st.session_state.api_key}
    try:
        if method == "get":
            resp = requests.get(url, headers=headers, timeout=30)
        else:
            resp = requests.post(url, json=payload or {}, headers=headers, timeout=60)
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:
        st.error(f"API error: {exc}")
        return None


st.title("Local-first Executive Assistant")
st.caption("Runs against LM Studio locally. Mobile-friendly and LAN-accessible.")

with st.sidebar:
    st.subheader("Connection")
    BACKEND_URL = st.text_input("Backend URL", BACKEND_URL)
    st.session_state.api_key = st.text_input("API Key (x-api-key)", st.session_state.api_key, type="password")
    if st.button("Sync Gmail"):
        result = call_api("sync/gmail", method="post")
        if result:
            st.success(f"Gmail sync: {result}")
    if st.button("Sync Drive"):
        result = call_api("sync/drive", method="post")
        if result:
            st.success(f"Drive sync: {result}")


chat_col, reminders_col = st.columns([2, 1])

with chat_col:
    st.subheader("Chat")
    prompt = st.text_area("Ask anything", height=140, placeholder="Summarize important emails and upcoming renewals...")
    if st.button("Send", type="primary"):
        if not prompt.strip():
            st.warning("Enter a message first.")
        else:
            resp = call_api("chat", method="post", payload={"message": prompt})
            if resp and "reply" in resp:
                st.markdown("**Assistant**")
                st.write(resp["reply"])
                if resp.get("context"):
                    with st.expander("Context used"):
                        st.json(resp["context"])
            else:
                st.write(resp)

with reminders_col:
    st.subheader("Reminders")
    if st.button("Refresh reminders"):
        st.session_state.reminders = call_api("reminders")
    reminders = st.session_state.get("reminders") or call_api("reminders")
    if reminders:
        for r in reminders.get("reminders", []):
            st.markdown(f"- **{r.get('date','')}**: {r.get('description','')} ({r.get('category')})")
    else:
        st.caption("No reminders yet.")

st.divider()
st.subheader("Daily Briefing")
if st.button("Generate briefing"):
    st.session_state.briefing = call_api("briefing")
briefing = st.session_state.get("briefing") or call_api("briefing")
if briefing:
    st.markdown(briefing.get("text") or briefing.get("briefing", ""))
else:
    st.caption("Briefing not available yet.")

