from __future__ import annotations

import io
import json
import logging
import re
from uuid import uuid4
from dataclasses import dataclass
from typing import Any

from docx import Document
from docx.document import Document as DocxDocument
from docx.table import Table
from docx.text.paragraph import Paragraph
from openai import OpenAI
from pydantic import BaseModel, Field

from config import (
    CANONICAL_SCHEMA,
    CONTACT_HTML,
    DEFAULT_FEE,
    DEFAULT_LANGUAGE,
    DEFAULT_LOCATION_ONLINE,
)
from observability import log_event
from security import mask_secret_text
from validators import detect_paraphrasing, validate_schema

logger = logging.getLogger(__name__)


class SpeakerModel(BaseModel):
    speaker_en_name: str = ""
    speaker_jp_name: str = ""
    speaker_title: str = ""
    speaker_company: str = ""
    speaker_bio: str = ""


class ExtractionSchemaModel(BaseModel):
    wp_title: str = ""
    webinar_description: str = ""
    three_points: str = ""
    speakers: list[SpeakerModel] = Field(default_factory=lambda: [SpeakerModel()])
    seminar_title: str = ""
    date_time: str = ""
    target_audience: str = ""
    location: str = ""
    fee: str = ""
    language: str = ""
    contact_html: str = ""


@dataclass
class ExtractionResult:
    success: bool
    data: dict[str, Any]
    warnings: list[str]
    errors: list[str]


def extract_text_from_docx(file_bytes: bytes) -> str:
    doc = Document(io.BytesIO(file_bytes))
    chunks: list[str] = []
    list_counter = 0

    for block in _iter_blocks_in_reading_order(doc):
        if isinstance(block, Paragraph):
            text = (block.text or "").strip()
            if not text:
                continue
            text = re.sub(r"[ \t\u3000]+", " ", text)
            marker = _list_marker(block, list_counter)
            if marker is None:
                list_counter = 0
                chunks.append(text)
            elif marker == "•":
                chunks.append(f"• {text}")
            else:
                list_counter += 1
                chunks.append(f"{list_counter}. {text}")
            continue

        # Table support: keep row order and preserve cell boundaries.
        list_counter = 0
        if isinstance(block, Table):
            for row in block.rows:
                cells: list[str] = []
                for cell in row.cells:
                    cell_text = " ".join(
                        re.sub(r"[ \t\u3000]+", " ", (p.text or "").strip())
                        for p in cell.paragraphs
                        if (p.text or "").strip()
                    ).strip()
                    if cell_text:
                        cells.append(cell_text)
                if cells:
                    chunks.append(" | ".join(cells))

    for t in _extract_textbox_texts(doc):
        norm = re.sub(r"[ \t\u3000]+", " ", t.strip())
        if norm and norm not in chunks:
            chunks.append(norm)

    raw = "\n\n".join(chunks)
    raw = re.sub(r"\n{3,}", "\n\n", raw)
    return raw.strip()


def _iter_blocks_in_reading_order(doc: DocxDocument):
    body = doc.element.body
    for child in body.iterchildren():
        if child.tag.endswith("}p"):
            yield Paragraph(child, doc)
        elif child.tag.endswith("}tbl"):
            yield Table(child, doc)


def _list_marker(p: Paragraph, list_counter: int) -> str | None:
    style_name = (p.style.name if p.style else "").lower()
    has_numpr = bool(
        getattr(getattr(getattr(p._p, "pPr", None), "numPr", None), "numId", None)
        or getattr(getattr(p._p, "pPr", None), "numPr", None)
    )
    if "list bullet" in style_name:
        return "•"
    if "list number" in style_name or has_numpr:
        return str(list_counter + 1)
    text = (p.text or "").strip()
    if text.startswith("•"):
        return "•"
    return None


def _extract_textbox_texts(doc: DocxDocument) -> list[str]:
    texts: list[str] = []
    for txbx in doc.element.xpath(".//*[local-name()='txbxContent']"):
        parts = [
            node.text
            for node in txbx.xpath(".//*[local-name()='t']")
            if getattr(node, "text", None)
        ]
        joined = "".join(parts).strip()
        if joined:
            texts.append(joined)
    return texts


def _safe_json_loads(content: str) -> dict[str, Any]:
    content = content.strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?", "", content).strip()
        content = re.sub(r"```$", "", content).strip()
    return json.loads(content)


def _is_webinar(source_text: str) -> bool:
    s = source_text.lower()
    return any(token in s for token in ["ウェビナー", "webinar", "zoom", "オンライン", "online"])


def _extract_month_day(source_text: str) -> tuple[str, str]:
    patterns = [
        r"(\d{1,2})\s*月\s*(\d{1,2})\s*日",
        r"(\d{1,2})\s*/\s*(\d{1,2})",
        r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日",
    ]
    for pat in patterns:
        m = re.search(pat, source_text)
        if not m:
            continue
        if len(m.groups()) == 3:
            return m.group(2), m.group(3)
        return m.group(1), m.group(2)
    return "", ""


def _first_non_empty(*vals: str) -> str:
    for val in vals:
        if val and str(val).strip():
            return str(val).strip()
    return ""


def _extract_title_from_source(source_text: str) -> str:
    lines = [ln.strip() for ln in source_text.splitlines() if ln.strip()]
    for i, line in enumerate(lines):
        if "セミナー名" in line or "タイトル" in line:
            if i + 1 < len(lines):
                return lines[i + 1]
    # fallback: likely title line after date brackets
    for line in lines:
        line2 = re.sub(r"^【[^】]+】", "", line).strip()
        if len(line2) >= 8 and any(token in line2 for token in ["セミナー", "ウェビナー", "ガイド", "開催", "赴任"]):
            return line2
    return ""


def _ensure_ol_three_items(raw: Any) -> str:
    if isinstance(raw, list):
        items = [str(x).strip() for x in raw if str(x).strip()]
    else:
        txt = str(raw or "")
        lis = re.findall(r"<li>(.*?)</li>", txt, flags=re.IGNORECASE | re.DOTALL)
        if lis:
            items = [re.sub(r"\s+", " ", x).strip() for x in lis if x.strip()]
        else:
            lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
            items = []
            for ln in lines:
                cleaned = re.sub(r"^[0-9]+[\.)]\s*", "", ln).strip()
                if cleaned:
                    items.append(cleaned)

    items = (items + ["", "", ""])[:3]
    body = "".join(f"<li>{item}</li>" for item in items)
    return f"<ol>{body}</ol>"


def _ensure_ul(raw: Any) -> str:
    txt = str(raw or "").strip()
    if re.search(r"<ul>.*</ul>", txt, flags=re.IGNORECASE | re.DOTALL):
        return txt
    lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
    if not lines:
        return "<ul><li></li></ul>"
    body = "".join(f"<li>{ln}</li>" for ln in lines)
    return f"<ul>{body}</ul>"


def _normalize_speakers(raw: Any) -> list[dict[str, str]]:
    if not isinstance(raw, list) or not raw:
        raw = [{}]

    normalized: list[dict[str, str]] = []
    for sp in raw:
        sp = sp or {}
        normalized.append(
            {
                "speaker_en_name": str(sp.get("speaker_en_name", "")).strip(),
                "speaker_jp_name": str(sp.get("speaker_jp_name", "")).strip(),
                "speaker_title": str(sp.get("speaker_title", "")).strip(),
                "speaker_company": str(sp.get("speaker_company", "")).strip(),
                "speaker_bio": str(sp.get("speaker_bio", "")).strip(),
            }
        )
    return normalized


def _enforce_rules(extracted: dict[str, Any], source_text: str) -> dict[str, Any]:
    data = dict(CANONICAL_SCHEMA)
    data.update(extracted or {})

    is_webinar = _is_webinar(source_text)
    month, day = _extract_month_day(source_text)
    title = _first_non_empty(
        str(data.get("seminar_title", "")).strip(),
        _extract_title_from_source(source_text),
    )

    kind = "ウェビナー" if is_webinar else "セミナー"
    md = f"{int(month)}/{int(day)}" if month.isdigit() and day.isdigit() else ""
    if md:
        data["wp_title"] = f"【{md}{kind}】 {title}".strip()
    elif title:
        data["wp_title"] = f"【{kind}】 {title}".strip()

    data["seminar_title"] = title
    data["three_points"] = _ensure_ol_three_items(data.get("three_points", ""))
    data["target_audience"] = _ensure_ul(data.get("target_audience", ""))
    data["speakers"] = _normalize_speakers(data.get("speakers"))

    location = str(data.get("location", "")).strip()
    if is_webinar:
        data["location"] = DEFAULT_LOCATION_ONLINE
    else:
        data["location"] = location

    fee = str(data.get("fee", "")).strip()
    data["fee"] = fee if fee else DEFAULT_FEE

    language = str(data.get("language", "")).strip()
    data["language"] = language if language else DEFAULT_LANGUAGE

    data["contact_html"] = CONTACT_HTML

    for key in ["webinar_description", "date_time"]:
        data[key] = str(data.get(key, "")).strip()

    return data


def _build_messages(source_text: str, strict_retry: bool) -> list[dict[str, str]]:
    base_system = (
        "You are an information extraction engine. "
        "Do not rewrite. All output must be copied verbatim from source where applicable. "
        "If information is missing, output empty string."
    )
    if strict_retry:
        base_system += (
            " You must only copy/paste contiguous substrings from source. "
            "If you cannot find exact text, leave blank."
        )

    schema_text = {
        "wp_title": "",
        "webinar_description": "",
        "three_points": "<ol><li>...</li><li>...</li><li>...</li></ol>",
        "speakers": [
            {
                "speaker_en_name": "",
                "speaker_jp_name": "",
                "speaker_title": "",
                "speaker_company": "",
                "speaker_bio": "",
            }
        ],
        "seminar_title": "",
        "date_time": "",
        "target_audience": "<ul><li>...</li></ul>",
        "location": "",
        "fee": "",
        "language": "",
        "contact_html": CONTACT_HTML,
    }

    user_prompt = f"""
Source text:
-----
{source_text}
-----

Return only valid JSON object matching this schema keys exactly:
{json.dumps(schema_text, ensure_ascii=False, indent=2)}

Rules:
- Do not paraphrase or rephrase. Copy from source text.
- Keep Japanese punctuation and wording exactly.
- three_points must contain exactly 3 items in <ol><li>...</li></ol>.
- target_audience must be HTML <ul><li>...</li></ul>.
- wp_title must include date and webinar/seminar prefix format: 【M/Dウェビナー】 + space + title.
- Use ウェビナー if source indicates online/Zoom/ウェビナー, else セミナー.
- date M/D must come from source.
- location default for webinar/online: オンラインウェビナー（ツール：ZOOM）
- fee default 無料 if missing.
- language default 日本語 if missing.
- contact_html must be exactly the provided constant.
- If unknown, use empty string.
""".strip()

    return [
        {"role": "system", "content": base_system},
        {"role": "user", "content": user_prompt},
    ]


def _call_openai(
    source_text: str,
    api_key: str,
    model: str,
    temperature: float,
    strict_retry: bool,
    run_id: str,
) -> dict[str, Any]:
    client = OpenAI(api_key=api_key)
    messages = _build_messages(source_text, strict_retry=strict_retry)
    log_event(logger, "openai_request_start", run_id=run_id, model=model, strict_retry=strict_retry)

    # Prefer schema-constrained parsing when available in the SDK.
    try:
        parsed_response = client.beta.chat.completions.parse(
            model=model,
            temperature=temperature,
            response_format=ExtractionSchemaModel,
            messages=messages,
        )
        request_id = getattr(parsed_response, "id", "")
        parsed = parsed_response.choices[0].message.parsed
        if parsed is not None:
            log_event(
                logger,
                "openai_request_success",
                run_id=run_id,
                model=model,
                request_id=request_id,
                mode="structured_parse",
            )
            return parsed.model_dump()
        # Refusal/incomplete fallback path.
        content = parsed_response.choices[0].message.content or "{}"
        log_event(
            logger,
            "openai_request_partial",
            run_id=run_id,
            model=model,
            request_id=request_id,
            mode="structured_parse_content_fallback",
        )
        return _safe_json_loads(content)
    except Exception as exc:
        log_event(
            logger,
            "openai_structured_parse_failed",
            run_id=run_id,
            model=model,
            error=mask_secret_text(str(exc)),
        )

    response = client.chat.completions.create(
        model=model,
        temperature=temperature,
        response_format={"type": "json_object"},
        messages=messages,
    )
    request_id = getattr(response, "id", "")
    log_event(
        logger,
        "openai_request_success",
        run_id=run_id,
        model=model,
        request_id=request_id,
        mode="json_object",
    )
    content = response.choices[0].message.content or "{}"
    return _safe_json_loads(content)


def extract_with_openai(
    source_text: str,
    api_key: str,
    model: str,
    temperature: float = 0.2,
    strict_mode: bool = True,
) -> ExtractionResult:
    warnings: list[str] = []
    run_id = str(uuid4())
    log_event(
        logger,
        "extraction_start",
        run_id=run_id,
        model=model,
        strict_mode=strict_mode,
        temperature=temperature,
    )

    if not source_text.strip():
        log_event(logger, "extraction_error", run_id=run_id, error="source_text_empty")
        return ExtractionResult(False, dict(CANONICAL_SCHEMA), [], ["Source text is empty"])

    try:
        first_raw = _call_openai(source_text, api_key, model, temperature, strict_retry=False, run_id=run_id)
    except Exception as exc:
        safe_error = mask_secret_text(str(exc))
        log_event(logger, "extraction_error", run_id=run_id, error=f"openai_request_failed:{safe_error}")
        return ExtractionResult(False, dict(CANONICAL_SCHEMA), [], [f"OpenAI request failed: {safe_error}"])

    data = _enforce_rules(first_raw, source_text)
    paraphrase_flags = detect_paraphrasing(
        data,
        source_text,
        ignore_fields={"wp_title", "fee", "language", "contact_html"},
    )

    if strict_mode and paraphrase_flags:
        warnings.append("Potential paraphrasing detected. Retrying with stricter prompt.")
        log_event(
            logger,
            "paraphrase_detected",
            run_id=run_id,
            flag_count=len(paraphrase_flags),
            retrying=True,
        )
        try:
            retry_raw = _call_openai(source_text, api_key, model, temperature, strict_retry=True, run_id=run_id)
            retry_data = _enforce_rules(retry_raw, source_text)
            retry_flags = detect_paraphrasing(
                retry_data,
                source_text,
                ignore_fields={"wp_title", "fee", "language", "contact_html"},
            )
            data = retry_data
            paraphrase_flags = retry_flags
        except Exception as exc:
            safe_error = mask_secret_text(str(exc))
            warnings.append(f"Retry failed: {safe_error}")
            log_event(logger, "retry_failed", run_id=run_id, error=safe_error)

    if strict_mode and paraphrase_flags:
        warnings.append("Potential paraphrasing detected")
        for key, misses in paraphrase_flags.items():
            warnings.append(f"{key}: {misses[0]}")

    errors = validate_schema(data)
    success = len(errors) == 0
    log_event(
        logger,
        "extraction_complete",
        run_id=run_id,
        success=success,
        warning_count=len(warnings),
        error_count=len(errors),
    )
    return ExtractionResult(success, data, warnings, errors)
