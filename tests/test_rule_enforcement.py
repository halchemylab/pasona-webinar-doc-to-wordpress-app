from __future__ import annotations

import unittest

from config import CONTACT_HTML, DEFAULT_LOCATION_ONLINE
from extractor import _enforce_rules
from validators import detect_paraphrasing, validate_schema


SAMPLE_TEXT = """Webinar：LP作成用フォーム

１，開催日・タイトル
【日本2026 年3月25日(水)】アメリカ赴任、最初の90日を乗り切る！『米国拠点長・マネジャーのためのサバイバルガイド 』〜人と組織のトラブルを防ぎ、成果を出すための必須知識

３，紹介文
米国への赴任。それは、日本とは全く異なる法的・文化的ルールに基づいた組織運営を担うことを意味します。
強力にバックアップいたします。

４，本セミナーから学べること：3つのポイントと内容を記載
1. 米国新任マネジャーが踏むべき「成功のステップ」
2. 知らないでは済まされない「法的リスク」の回避術
3. 日系企業の動向から探る「組織最適化」のヒント

５，登壇者・登壇者の紹介文（経歴）
石田 誠 / Makoto Ishida
株式会社パソナ グローバルHR事業部 USチーム チーム長
経歴
カリフォルニア州にてMBAプログラムを修了後、2011年米国パソナにBusiness Development として入社。

６，セミナー概要
• セミナー名
アメリカ赴任、最初の90日を乗り切る！『米国拠点長・マネジャーのためのサバイバルガイド 』〜人と組織のトラブルを防ぎ、成果を出すための必須知識
• 日時
＜日本時間＞ 2026年3月25日（水） 10:00-11:00
• 対象
• これからご赴任され、米国で人事・採用に関わる担当者、経営責任者の方
• これから米国に現地法人を設立し、現地で雇用をする予定のある企業様
• 場所
オンラインウェビナー（ツール：ZOOM）
• 参加費 無料
• 言語 日本語
"""


class RuleEnforcementTests(unittest.TestCase):
    def test_wp_title_format_and_webinar_location_default(self) -> None:
        raw = {
            "seminar_title": "アメリカ赴任、最初の90日を乗り切る！『米国拠点長・マネジャーのためのサバイバルガイド 』〜人と組織のトラブルを防ぎ、成果を出すための必須知識",
            "three_points": "<ol><li>a</li><li>b</li><li>c</li></ol>",
            "target_audience": "<ul><li>x</li></ul>",
            "speakers": [{"speaker_en_name": "", "speaker_jp_name": "", "speaker_title": "", "speaker_company": "", "speaker_bio": ""}],
        }
        data = _enforce_rules(raw, SAMPLE_TEXT)
        self.assertTrue(data["wp_title"].startswith("【3/25ウェビナー】 "))
        self.assertEqual(data["location"], DEFAULT_LOCATION_ONLINE)

    def test_default_fee_and_language_when_missing(self) -> None:
        raw = {
            "seminar_title": "タイトル",
            "three_points": "<ol><li>a</li><li>b</li><li>c</li></ol>",
            "target_audience": "<ul><li>x</li></ul>",
            "speakers": [{"speaker_en_name": "", "speaker_jp_name": "", "speaker_title": "", "speaker_company": "", "speaker_bio": ""}],
            "fee": "",
            "language": "",
        }
        data = _enforce_rules(raw, SAMPLE_TEXT)
        self.assertEqual(data["fee"], "無料")
        self.assertEqual(data["language"], "日本語")

    def test_three_points_normalized_to_exact_three_li(self) -> None:
        raw = {
            "seminar_title": "タイトル",
            "three_points": "1. ポイントA\n2. ポイントB\n3. ポイントC\n4. 余分",
            "target_audience": "<ul><li>x</li></ul>",
            "speakers": [{"speaker_en_name": "", "speaker_jp_name": "", "speaker_title": "", "speaker_company": "", "speaker_bio": ""}],
        }
        data = _enforce_rules(raw, SAMPLE_TEXT)
        self.assertEqual(data["three_points"].count("<li>"), 3)
        self.assertTrue(data["three_points"].startswith("<ol>"))
        self.assertTrue(data["three_points"].endswith("</ol>"))

    def test_target_audience_wrapped_in_ul(self) -> None:
        raw = {
            "seminar_title": "タイトル",
            "three_points": "<ol><li>a</li><li>b</li><li>c</li></ol>",
            "target_audience": "対象A\n対象B",
            "speakers": [{"speaker_en_name": "", "speaker_jp_name": "", "speaker_title": "", "speaker_company": "", "speaker_bio": ""}],
        }
        data = _enforce_rules(raw, SAMPLE_TEXT)
        self.assertTrue(data["target_audience"].startswith("<ul>"))
        self.assertTrue(data["target_audience"].endswith("</ul>"))
        self.assertGreaterEqual(data["target_audience"].count("<li>"), 1)

    def test_contact_html_is_exact_constant(self) -> None:
        raw = {
            "seminar_title": "タイトル",
            "three_points": "<ol><li>a</li><li>b</li><li>c</li></ol>",
            "target_audience": "<ul><li>x</li></ul>",
            "speakers": [{"speaker_en_name": "", "speaker_jp_name": "", "speaker_title": "", "speaker_company": "", "speaker_bio": ""}],
            "contact_html": "<p>tampered</p>",
        }
        data = _enforce_rules(raw, SAMPLE_TEXT)
        self.assertEqual(data["contact_html"], CONTACT_HTML)

    def test_schema_validation_rejects_bad_three_points(self) -> None:
        bad = {
            "wp_title": "x",
            "webinar_description": "y",
            "three_points": "<ol><li>a</li><li>b</li></ol>",
            "speakers": [{"speaker_en_name": "", "speaker_jp_name": "", "speaker_title": "", "speaker_company": "", "speaker_bio": ""}],
            "seminar_title": "z",
            "date_time": "t",
            "target_audience": "<ul><li>x</li></ul>",
            "location": "l",
            "fee": "無料",
            "language": "日本語",
            "contact_html": CONTACT_HTML,
        }
        errors = validate_schema(bad)
        self.assertTrue(any("exactly 3" in e for e in errors))

    def test_paraphrase_detection_flags_rewritten_content(self) -> None:
        output_data = {
            "webinar_description": "これは書き換えられた文章です。",
            "three_points": "<ol><li>X</li><li>Y</li><li>Z</li></ol>",
            "seminar_title": "source に存在しないタイトル",
            "date_time": "",
            "target_audience": "<ul><li>source にない対象</li></ul>",
            "location": "source にない場所",
            "speakers": [{"speaker_en_name": "John Doe", "speaker_jp_name": "山田 太郎", "speaker_title": "CTO", "speaker_company": "ABC", "speaker_bio": "source にない経歴"}],
            "fee": "無料",
            "language": "日本語",
            "contact_html": CONTACT_HTML,
        }
        flags = detect_paraphrasing(
            output_data,
            SAMPLE_TEXT,
            ignore_fields={"wp_title", "fee", "language", "contact_html"},
        )
        self.assertIn("webinar_description", flags)
        self.assertIn("seminar_title", flags)


if __name__ == "__main__":
    unittest.main()
