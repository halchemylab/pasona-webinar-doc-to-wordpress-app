from __future__ import annotations

import re

OPENAI_KEY_RE = re.compile(r"\bsk-[A-Za-z0-9_-]{10,}\b")


def is_likely_openai_api_key(value: str) -> bool:
    if not value:
        return False
    value = value.strip()
    return value.startswith("sk-") and len(value) >= 20


def mask_secret_text(text: str) -> str:
    if not text:
        return text
    return OPENAI_KEY_RE.sub("sk-***REDACTED***", text)
