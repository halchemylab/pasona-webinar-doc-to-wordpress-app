from __future__ import annotations

import re
from html import unescape
from typing import Any

from config import CONTACT_HTML

TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"[ \t\u3000]+")


def normalize_text_for_match(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = WS_RE.sub(" ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def strip_html(text: str) -> str:
    return unescape(TAG_RE.sub("", text or ""))


def to_candidate_chunks(value: str) -> list[str]:
    value = normalize_text_for_match(strip_html(value))
    rough = re.split(r"[\n。！？]+", value)
    return [chunk.strip() for chunk in rough if len(chunk.strip()) >= 8]


def find_missing_verbatim_chunks(value: str, source_text: str) -> list[str]:
    src = normalize_text_for_match(source_text)
    missing: list[str] = []
    for chunk in to_candidate_chunks(value):
        if chunk and chunk not in src:
            missing.append(chunk)
    return missing


def detect_paraphrasing(
    output_data: dict[str, Any], source_text: str, ignore_fields: set[str] | None = None
) -> dict[str, list[str]]:
    ignore = ignore_fields or set()
    flagged: dict[str, list[str]] = {}

    for key in [
        "webinar_description",
        "three_points",
        "seminar_title",
        "date_time",
        "target_audience",
        "location",
    ]:
        if key in ignore:
            continue
        missing = find_missing_verbatim_chunks(str(output_data.get(key, "")), source_text)
        if missing:
            flagged[key] = missing

    speakers = output_data.get("speakers", []) or []
    for i, sp in enumerate(speakers, start=1):
        for sp_key in [
            "speaker_en_name",
            "speaker_jp_name",
            "speaker_title",
            "speaker_company",
            "speaker_bio",
        ]:
            field_name = f"{sp_key}_{i}"
            if field_name in ignore:
                continue
            missing = find_missing_verbatim_chunks(str(sp.get(sp_key, "")), source_text)
            if missing:
                flagged[field_name] = missing

    return flagged


def count_html_list_items(html: str, tag: str) -> int:
    return len(re.findall(rf"<{tag}>", html or "", flags=re.IGNORECASE))


def validate_schema(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    required = [
        "wp_title",
        "webinar_description",
        "three_points",
        "speakers",
        "seminar_title",
        "date_time",
        "target_audience",
        "location",
        "fee",
        "language",
        "contact_html",
    ]
    for key in required:
        if key not in data:
            errors.append(f"Missing field: {key}")

    three_points = str(data.get("three_points", ""))
    if count_html_list_items(three_points, "li") != 3:
        errors.append("three_points must contain exactly 3 <li> items")
    if "<ol>" not in three_points.lower() or "</ol>" not in three_points.lower():
        errors.append("three_points must be wrapped in <ol>...</ol>")

    target = str(data.get("target_audience", ""))
    if "<ul>" not in target.lower() or "</ul>" not in target.lower():
        errors.append("target_audience must be wrapped in <ul>...</ul>")

    speakers = data.get("speakers")
    if not isinstance(speakers, list) or not speakers:
        errors.append("speakers must be a non-empty list")
    else:
        for idx, sp in enumerate(speakers, start=1):
            if not isinstance(sp, dict):
                errors.append(f"speakers[{idx}] must be an object")
                continue
            for k in [
                "speaker_en_name",
                "speaker_jp_name",
                "speaker_title",
                "speaker_company",
                "speaker_bio",
            ]:
                if k not in sp:
                    errors.append(f"speakers[{idx}] missing {k}")

    if str(data.get("contact_html", "")) != CONTACT_HTML:
        errors.append("contact_html must match configured constant exactly")

    return errors
