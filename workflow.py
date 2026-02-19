from __future__ import annotations

from pathlib import Path

from config import KPI_PATH
from extractor import ExtractionResult, extract_with_openai
from kpi import increment_kpi, load_kpi


def run_extraction_workflow(
    source_text: str,
    api_key: str,
    model: str,
    temperature: float,
    strict_mode: bool,
    kpi_path: Path = KPI_PATH,
) -> tuple[ExtractionResult, dict[str, int], bool]:
    result = extract_with_openai(
        source_text=source_text,
        api_key=api_key,
        model=model,
        temperature=temperature,
        strict_mode=strict_mode,
    )
    if result.success:
        kpi = increment_kpi(kpi_path)
        return result, kpi, True
    return result, load_kpi(kpi_path), False
