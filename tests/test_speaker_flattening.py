from __future__ import annotations

import unittest

from exporters import concat_txt, flatten_for_export


class SpeakerFlatteningTests(unittest.TestCase):
    def test_flattens_multiple_speakers_with_numbered_keys(self) -> None:
        data = {
            "wp_title": "t",
            "webinar_description": "d",
            "three_points": "<ol><li>a</li><li>b</li><li>c</li></ol>",
            "seminar_title": "s",
            "date_time": "dt",
            "target_audience": "<ul><li>x</li></ul>",
            "location": "loc",
            "fee": "無料",
            "language": "日本語",
            "contact_html": "<p>h</p>",
            "speakers": [
                {
                    "speaker_en_name": "Makoto Ishida",
                    "speaker_jp_name": "石田 誠",
                    "speaker_title": "Title1",
                    "speaker_company": "Company1",
                    "speaker_bio": "Bio1",
                },
                {
                    "speaker_en_name": "Hanako Sato",
                    "speaker_jp_name": "佐藤 花子",
                    "speaker_title": "Title2",
                    "speaker_company": "Company2",
                    "speaker_bio": "Bio2",
                },
                {
                    "speaker_en_name": "Taro Suzuki",
                    "speaker_jp_name": "鈴木 太郎",
                    "speaker_title": "Title3",
                    "speaker_company": "Company3",
                    "speaker_bio": "Bio3",
                },
            ],
        }
        flat = flatten_for_export(data)

        self.assertIn("speaker_2", flat)
        self.assertIn("speaker_3", flat)
        self.assertEqual(flat["speaker_en_name_2"], "Hanako Sato")
        self.assertEqual(flat["speaker_jp_name_3"], "鈴木 太郎")
        self.assertIn("Company2", flat["speaker_2"])
        self.assertIn("Bio3", flat["speaker_3"])

    def test_concat_txt_contains_numbered_speaker_fields(self) -> None:
        fields = {
            "wp_title": "title",
            "speaker_1": "one",
            "speaker_2": "two",
            "speaker_en_name_2": "Hanako Sato",
        }
        txt = concat_txt(fields)
        self.assertIn("[speaker_2]", txt)
        self.assertIn("Hanako Sato", txt)


if __name__ == "__main__":
    unittest.main()
