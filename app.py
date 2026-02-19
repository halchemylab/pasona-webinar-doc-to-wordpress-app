from __future__ import annotations

import json
import os
from typing import Any

import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

from config import DEFAULT_MODEL, EXPORT_FIELD_ORDER, KPI_PATH, MODEL_OPTIONS
from extractor import extract_text_from_docx, extract_with_openai

load_dotenv()


st.set_page_config(page_title="WordPress Webinar Field Extractor", layout="wide")


def ensure_kpi_file() -> None:
    KPI_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not KPI_PATH.exists():
        KPI_PATH.write_text(json.dumps({"times_run": 0}, ensure_ascii=False), encoding="utf-8")


def load_kpi() -> dict[str, int]:
    ensure_kpi_file()
    try:
        data = json.loads(KPI_PATH.read_text(encoding="utf-8"))
        times = int(data.get("times_run", 0))
        return {"times_run": max(times, 0)}
    except Exception:
        return {"times_run": 0}


def save_kpi(times_run: int) -> None:
    ensure_kpi_file()
    KPI_PATH.write_text(json.dumps({"times_run": int(times_run)}, ensure_ascii=False), encoding="utf-8")


def increment_kpi() -> dict[str, int]:
    kpi = load_kpi()
    kpi["times_run"] += 1
    save_kpi(kpi["times_run"])
    return kpi


def flatten_for_export(data: dict[str, Any]) -> dict[str, str]:
    speakers = data.get("speakers", []) or [{}]
    s1 = speakers[0] if speakers else {}

    first_blob = "\n".join(
        [
            s1.get("speaker_jp_name", ""),
            s1.get("speaker_en_name", ""),
            s1.get("speaker_company", ""),
            s1.get("speaker_title", ""),
            s1.get("speaker_bio", ""),
        ]
    ).strip()

    out: dict[str, str] = {
        "wp_title": str(data.get("wp_title", "")),
        "webinar_description": str(data.get("webinar_description", "")),
        "three_points": str(data.get("three_points", "")),
        "speaker_1": first_blob,
        "speaker_en_name": str(s1.get("speaker_en_name", "")),
        "speaker_jp_name": str(s1.get("speaker_jp_name", "")),
        "speaker_title": str(s1.get("speaker_title", "")),
        "speaker_company": str(s1.get("speaker_company", "")),
        "speaker_bio": str(s1.get("speaker_bio", "")),
        "seminar_title": str(data.get("seminar_title", "")),
        "date_time": str(data.get("date_time", "")),
        "target_audience": str(data.get("target_audience", "")),
        "location": str(data.get("location", "")),
        "fee": str(data.get("fee", "")),
        "language": str(data.get("language", "")),
        "contact_html": str(data.get("contact_html", "")),
    }

    for idx, sp in enumerate(speakers[1:], start=2):
        blob = "\n".join(
            [
                str(sp.get("speaker_jp_name", "")),
                str(sp.get("speaker_en_name", "")),
                str(sp.get("speaker_company", "")),
                str(sp.get("speaker_title", "")),
                str(sp.get("speaker_bio", "")),
            ]
        ).strip()
        out[f"speaker_{idx}"] = blob
        out[f"speaker_en_name_{idx}"] = str(sp.get("speaker_en_name", ""))
        out[f"speaker_jp_name_{idx}"] = str(sp.get("speaker_jp_name", ""))
        out[f"speaker_title_{idx}"] = str(sp.get("speaker_title", ""))
        out[f"speaker_company_{idx}"] = str(sp.get("speaker_company", ""))
        out[f"speaker_bio_{idx}"] = str(sp.get("speaker_bio", ""))

    return out


def concat_txt(fields: dict[str, str]) -> str:
    ordered = [k for k in EXPORT_FIELD_ORDER if k in fields]
    extras = [k for k in fields.keys() if k not in ordered]
    lines: list[str] = []
    for key in ordered + extras:
        lines.append(f"[{key}]\n{fields.get(key, '')}\n")
    return "\n".join(lines)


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
    if not raw_text.strip():
        st.error("Please upload a .docx or paste source text before running extraction.")
    elif not api_key:
        st.error("OpenAI API key is required. Set OPENAI_API_KEY in .env or paste it in sidebar.")
    else:
        with st.spinner("Extracting fields..."):
            result = extract_with_openai(
                source_text=raw_text,
                api_key=api_key,
                model=model,
                temperature=temperature,
                strict_mode=strict_mode,
            )

        if result.success:
            kpi = increment_kpi()
            st.success("Extraction completed successfully.")
        else:
            st.error("Extraction completed with schema errors.")
            for err in result.errors:
                st.error(err)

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
