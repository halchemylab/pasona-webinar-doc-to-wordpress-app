from __future__ import annotations

import logging
from pathlib import Path

from config import KPI_PATH
from extractor import ExtractionResult, extract_with_openai
from kpi import increment_kpi, load_kpi
from observability import log_event

logger = logging.getLogger(__name__)

def run_extraction_workflow(
    source_text: str,
    api_key: str,
    model: str,
    temperature: float,
    strict_mode: bool,
    kpi_path: Path = KPI_PATH,
) -> tuple[ExtractionResult, dict[str, int], bool]:
    log_event(logger, "workflow_start", model=model, strict_mode=strict_mode, temperature=temperature)
    result = extract_with_openai(
        source_text=source_text,
        api_key=api_key,
        model=model,
        temperature=temperature,
        strict_mode=strict_mode,
    )
    if result.success:
        kpi = increment_kpi(kpi_path)
        log_event(logger, "workflow_complete", success=True, times_run=kpi["times_run"])
        return result, kpi, True
    kpi = load_kpi(kpi_path)
    log_event(logger, "workflow_complete", success=False, times_run=kpi["times_run"], errors=result.errors)
    return result, kpi, False
