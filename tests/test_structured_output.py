from __future__ import annotations

import unittest
from unittest.mock import Mock, patch

from extractor import _call_openai


class StructuredOutputTests(unittest.TestCase):
    @patch("extractor.OpenAI")
    def test_prefers_beta_parse_when_available(self, mock_openai_cls) -> None:
        mock_client = Mock()
        mock_openai_cls.return_value = mock_client

        parsed_message = Mock()
        parsed_message.parsed = Mock()
        parsed_message.parsed.model_dump.return_value = {"seminar_title": "タイトル"}

        parsed_choice = Mock()
        parsed_choice.message = parsed_message

        parsed_response = Mock()
        parsed_response.choices = [parsed_choice]

        mock_client.beta.chat.completions.parse.return_value = parsed_response

        out = _call_openai(
            source_text="source",
            api_key="sk-test",
            model="gpt-4o-mini",
            temperature=0.2,
            strict_retry=False,
            run_id="run-1",
        )

        self.assertEqual(out["seminar_title"], "タイトル")
        self.assertEqual(mock_client.chat.completions.create.call_count, 0)

    @patch("extractor.OpenAI")
    def test_falls_back_to_json_object_when_parse_fails(self, mock_openai_cls) -> None:
        mock_client = Mock()
        mock_openai_cls.return_value = mock_client
        mock_client.beta.chat.completions.parse.side_effect = RuntimeError("parse failed")

        fallback_response = Mock()
        fallback_choice = Mock()
        fallback_choice.message.content = '{"seminar_title":"フォールバック"}'
        fallback_response.choices = [fallback_choice]
        mock_client.chat.completions.create.return_value = fallback_response

        out = _call_openai(
            source_text="source",
            api_key="sk-test",
            model="gpt-4o-mini",
            temperature=0.2,
            strict_retry=False,
            run_id="run-2",
        )

        self.assertEqual(out["seminar_title"], "フォールバック")
        self.assertEqual(mock_client.chat.completions.create.call_count, 1)


if __name__ == "__main__":
    unittest.main()
