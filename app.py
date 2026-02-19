from __future__ import annotations

import json
import logging
import os

import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

from config import DEFAULT_MODEL, EXPORT_FIELD_ORDER, MODEL_OPTIONS
from exporters import concat_txt, flatten_for_export
from extractor import extract_text_from_docx
from kpi import load_kpi
from observability import configure_logging, log_event
from security import is_likely_openai_api_key
from workflow import run_extraction_workflow

load_dotenv()
configure_logging()
logger = logging.getLogger(__name__)


st.set_page_config(page_title="WordPress Webinar Field Extractor", layout="wide")


def copy_button(field_key: str, value: str) -> None:
    payload = json.dumps(value, ensure_ascii=False)
    html = f"""
    <div style="margin: 0.25rem 0 1rem 0;">
      <button id="btn_{field_key}" style="padding: 0.35rem 0.75rem; border-radius: 6px; border: 1px solid #ccc; background: #fff; cursor: pointer;">
        Copy {field_key}
      </button>
      <script>
        const btn = document.getElementById("btn_{field_key}");
        btn.onclick = async () => {{
          try {{
            await navigator.clipboard.writeText({payload});
            btn.textContent = "Copied";
          }} catch (e) {{
            btn.textContent = "Copy failed";
          }}
        }};
      </script>
    </div>
    """
    components.html(html, height=60)


st.title("WordPress Webinar/Seminar Field Extractor")

kpi = load_kpi()
with st.sidebar:
    st.subheader("KPI")
    st.metric("Times Run", kpi["times_run"])
    st.metric("Time Saved", f"{kpi['times_run'] * 30} minutes")
    st.metric("Money Saved", f"${kpi['times_run'] * 15}")

    st.divider()
    st.subheader("OpenAI Settings")

    env_key = os.getenv("OPENAI_API_KEY", "").strip()
    if env_key:
        st.caption("OPENAI_API_KEY loaded from .env")
        api_key = env_key
    else:
        api_key = st.text_input("OpenAI API Key", type="password", key="api_key_input")

    if api_key and not is_likely_openai_api_key(api_key):
        st.warning("API key format looks unusual. OpenAI keys typically start with 'sk-'.")
        log_event(logger, "api_key_format_warning", source="env_or_ui")

    model = st.selectbox(
        "Model",
        options=MODEL_OPTIONS,
        index=MODEL_OPTIONS.index(DEFAULT_MODEL),
    )
    temperature = st.slider("Temperature", min_value=0.0, max_value=1.0, value=0.2, step=0.1)
    strict_mode = st.toggle("Strict extraction mode", value=True)

mode = st.radio("Input source", ["Upload Word (.docx)", "Paste text"], horizontal=True)

raw_text = ""
if mode == "Upload Word (.docx)":
    uploaded = st.file_uploader("Upload .docx file", type=["docx"])
    if uploaded is not None:
        try:
            raw_text = extract_text_from_docx(uploaded.getvalue())
        except Exception as exc:
            st.error(f"Failed to parse .docx: {exc}")
else:
    raw_text = st.text_area("Paste source text", height=300)

with st.expander("Preview extracted raw text", expanded=False):
    st.text(raw_text if raw_text else "(No text loaded)")

run_clicked = st.button("Run extraction", type="primary")

if run_clicked:
    log_event(logger, "ui_run_clicked", mode=mode, has_api_key=bool(api_key), input_length=len(raw_text or ""))
    if not raw_text.strip():
        st.error("Please upload a .docx or paste source text before running extraction.")
        log_event(logger, "ui_validation_error", reason="empty_input")
    elif not api_key:
        st.error("OpenAI API key is required. Set OPENAI_API_KEY in .env or paste it in sidebar.")
        log_event(logger, "ui_validation_error", reason="missing_api_key")
    else:
        with st.spinner("Extracting fields..."):
            result, kpi, _ = run_extraction_workflow(
                source_text=raw_text,
                api_key=api_key,
                model=model,
                temperature=temperature,
                strict_mode=strict_mode,
            )

        if result.success:
            st.success("Extraction completed successfully.")
            log_event(logger, "ui_run_complete", success=True, times_run=kpi["times_run"])
        else:
            st.error("Extraction completed with schema errors.")
            for err in result.errors:
                st.error(err)
            log_event(logger, "ui_run_complete", success=False, error_count=len(result.errors))

        for w in result.warnings:
            st.warning(w)

        st.session_state["last_result"] = result.data

output_data = st.session_state.get("last_result")
if output_data:
    st.subheader("Output")
    flat = flatten_for_export(output_data)

    for key in EXPORT_FIELD_ORDER:
        if key not in flat:
            continue
        st.markdown(f"**{key}**")
        language = "html" if any(x in key for x in ["html", "points", "audience"]) else None
        st.code(flat[key], language=language)
        copy_button(key, flat[key])

    for key, value in flat.items():
        if key in EXPORT_FIELD_ORDER:
            continue
        st.markdown(f"**{key}**")
        st.code(value)
        copy_button(key, value)

    json_bytes = json.dumps(output_data, ensure_ascii=False, indent=2).encode("utf-8")
    st.download_button(
        "Download JSON",
        data=json_bytes,
        file_name="wordpress_fields.json",
        mime="application/json",
    )

    txt_bytes = concat_txt(flat).encode("utf-8")
    st.download_button(
        "Download TXT (all fields concatenated)",
        data=txt_bytes,
        file_name="wordpress_fields.txt",
        mime="text/plain",
    )
