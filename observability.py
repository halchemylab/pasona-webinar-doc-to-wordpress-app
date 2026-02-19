from __future__ import annotations

import json
import logging
from typing import Any


def configure_logging(level: int = logging.INFO) -> None:
    root = logging.getLogger()
    if root.handlers:
        return
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def log_event(logger: logging.Logger, event: str, **fields: Any) -> None:
    payload_parts: list[str] = [f"event={event}"]
    for key, value in fields.items():
        try:
            encoded = json.dumps(value, ensure_ascii=False)
        except TypeError:
            encoded = json.dumps(str(value), ensure_ascii=False)
        payload_parts.append(f"{key}={encoded}")
    logger.info(" ".join(payload_parts))
