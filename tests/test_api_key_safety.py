from __future__ import annotations

import unittest
from unittest.mock import patch

from extractor import extract_with_openai
from security import is_likely_openai_api_key, mask_secret_text


class ApiKeySafetyTests(unittest.TestCase):
    def test_is_likely_openai_api_key(self) -> None:
        self.assertTrue(is_likely_openai_api_key("sk-proj-abcdefghijklmnopqrstuvwxyz123456"))
        self.assertFalse(is_likely_openai_api_key("not-a-key"))
        self.assertFalse(is_likely_openai_api_key("sk-short"))

    def test_mask_secret_text(self) -> None:
        text = "failed with sk-proj-abcdefghijklmnopqrstuvwxyz123456 token"
        masked = mask_secret_text(text)
        self.assertNotIn("sk-proj-abcdefghijklmnopqrstuvwxyz123456", masked)
        self.assertIn("sk-***REDACTED***", masked)

    @patch("extractor._call_openai")
    def test_openai_error_masks_key_in_user_error(self, mock_call_openai) -> None:
        mock_call_openai.side_effect = RuntimeError(
            "401 invalid key sk-proj-abcdefghijklmnopqrstuvwxyz123456"
        )
        result = extract_with_openai(
            source_text="x",
            api_key="sk-proj-abcdefghijklmnopqrstuvwxyz123456",
            model="gpt-4o-mini",
            strict_mode=True,
        )
        self.assertFalse(result.success)
        self.assertTrue(result.errors)
        self.assertNotIn("sk-proj-abcdefghijklmnopqrstuvwxyz123456", result.errors[0])
        self.assertIn("sk-***REDACTED***", result.errors[0])


if __name__ == "__main__":
    unittest.main()
