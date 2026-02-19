from __future__ import annotations

from typing import Any

from config import EXPORT_FIELD_ORDER


def flatten_for_export(data: dict[str, Any]) -> dict[str, str]:
    speakers = data.get("speakers", []) or [{}]
    s1 = speakers[0] if speakers else {}

    first_blob = "\n".join(
        [
            str(s1.get("speaker_jp_name", "")),
            str(s1.get("speaker_en_name", "")),
            str(s1.get("speaker_company", "")),
            str(s1.get("speaker_title", "")),
            str(s1.get("speaker_bio", "")),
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
