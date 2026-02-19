from __future__ import annotations

import json
from pathlib import Path

from config import KPI_PATH


def ensure_kpi_file(path: Path = KPI_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(json.dumps({"times_run": 0}, ensure_ascii=False), encoding="utf-8")


def load_kpi(path: Path = KPI_PATH) -> dict[str, int]:
    ensure_kpi_file(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        times = int(data.get("times_run", 0))
        return {"times_run": max(times, 0)}
    except Exception:
        return {"times_run": 0}


def save_kpi(times_run: int, path: Path = KPI_PATH) -> None:
    ensure_kpi_file(path)
    path.write_text(json.dumps({"times_run": int(times_run)}, ensure_ascii=False), encoding="utf-8")


def increment_kpi(path: Path = KPI_PATH) -> dict[str, int]:
    kpi = load_kpi(path)
    kpi["times_run"] += 1
    save_kpi(kpi["times_run"], path)
    return kpi
