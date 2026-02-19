from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from extractor import ExtractionResult, extract_with_openai
from workflow import run_extraction_workflow


SAMPLE_SOURCE = """Webinar：LP作成用フォーム
【日本2026 年3月25日(水)】アメリカ赴任、最初の90日を乗り切る！『米国拠点長・マネジャーのためのサバイバルガイド 』〜人と組織のトラブルを防ぎ、成果を出すための必須知識
＜日本時間＞ 2026年3月25日（水） 10:00-11:00
オンラインウェビナー（ツール：ZOOM）
無料
日本語
石田 誠 / Makoto Ishida
株式会社パソナ グローバルHR事業部 USチーム チーム長
経歴
カリフォルニア州にてMBAプログラムを修了後、2011年米国パソナにBusiness Development として入社。
"""


def _base_payload() -> dict:
    return {
        "seminar_title": "アメリカ赴任、最初の90日を乗り切る！『米国拠点長・マネジャーのためのサバイバルガイド 』〜人と組織のトラブルを防ぎ、成果を出すための必須知識",
        "webinar_description": "カリフォルニア州にてMBAプログラムを修了後、2011年米国パソナにBusiness Development として入社。",
        "three_points": "<ol><li>アメリカ赴任</li><li>最初の90日</li><li>サバイバルガイド</li></ol>",
        "target_audience": "<ul><li>アメリカ赴任</li></ul>",
        "date_time": "＜日本時間＞ 2026年3月25日（水） 10:00-11:00",
        "location": "オンラインウェビナー（ツール：ZOOM）",
        "fee": "無料",
        "language": "日本語",
        "speakers": [
            {
                "speaker_en_name": "Makoto Ishida",
                "speaker_jp_name": "石田 誠",
                "speaker_title": "USチーム チーム長",
                "speaker_company": "株式会社パソナ グローバルHR事業部",
                "speaker_bio": "カリフォルニア州にてMBAプログラムを修了後、2011年米国パソナにBusiness Development として入社。",
            }
        ],
    }


class IntegrationMockedOpenAITests(unittest.TestCase):
    @patch("extractor._call_openai")
    def test_strict_mode_retries_when_paraphrasing_detected(self, mock_call_openai) -> None:
        first = _base_payload()
        first["webinar_description"] = "これは書き換えられた文です。"
        second = _base_payload()
        mock_call_openai.side_effect = [first, second]

        result = extract_with_openai(
            source_text=SAMPLE_SOURCE,
            api_key="sk-test",
            model="gpt-4o-mini",
            strict_mode=True,
        )

        self.assertTrue(result.success)
        self.assertEqual(mock_call_openai.call_count, 2)
        self.assertTrue(any("Retrying with stricter prompt" in w for w in result.warnings))

    @patch("extractor._call_openai")
    def test_non_strict_mode_does_not_retry(self, mock_call_openai) -> None:
        first = _base_payload()
        first["webinar_description"] = "これは書き換えられた文です。"
        mock_call_openai.return_value = first

        result = extract_with_openai(
            source_text=SAMPLE_SOURCE,
            api_key="sk-test",
            model="gpt-4o-mini",
            strict_mode=False,
        )

        self.assertTrue(result.success)
        self.assertEqual(mock_call_openai.call_count, 1)

    @patch("workflow.extract_with_openai")
    def test_kpi_increment_only_on_success(self, mock_extract) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            kpi_path = Path(tmp) / "kpi.json"

            mock_extract.return_value = ExtractionResult(
                success=False,
                data={},
                warnings=[],
                errors=["x"],
            )
            _, kpi_failed, changed_failed = run_extraction_workflow(
                source_text=SAMPLE_SOURCE,
                api_key="sk-test",
                model="gpt-4o-mini",
                temperature=0.2,
                strict_mode=True,
                kpi_path=kpi_path,
            )
            self.assertFalse(changed_failed)
            self.assertEqual(kpi_failed["times_run"], 0)

            mock_extract.return_value = ExtractionResult(
                success=True,
                data={},
                warnings=[],
                errors=[],
            )
            _, kpi_ok, changed_ok = run_extraction_workflow(
                source_text=SAMPLE_SOURCE,
                api_key="sk-test",
                model="gpt-4o-mini",
                temperature=0.2,
                strict_mode=True,
                kpi_path=kpi_path,
            )
            self.assertTrue(changed_ok)
            self.assertEqual(kpi_ok["times_run"], 1)

            persisted = json.loads(kpi_path.read_text(encoding="utf-8"))
            self.assertEqual(persisted["times_run"], 1)


if __name__ == "__main__":
    unittest.main()
