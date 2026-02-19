from __future__ import annotations

import io
import unittest
from unittest.mock import patch

from docx import Document

from extractor import extract_text_from_docx


class DocxParsingTests(unittest.TestCase):
    def _doc_bytes(self, build_fn) -> bytes:
        doc = Document()
        build_fn(doc)
        buf = io.BytesIO()
        doc.save(buf)
        return buf.getvalue()

    def test_extracts_paragraphs_and_tables_in_order(self) -> None:
        def build(doc: Document) -> None:
            doc.add_paragraph("冒頭段落")
            tbl = doc.add_table(rows=1, cols=2)
            tbl.cell(0, 0).text = "左セル"
            tbl.cell(0, 1).text = "右セル"
            doc.add_paragraph("末尾段落")

        raw = extract_text_from_docx(self._doc_bytes(build))
        self.assertIn("冒頭段落", raw)
        self.assertIn("左セル | 右セル", raw)
        self.assertIn("末尾段落", raw)
        self.assertLess(raw.index("冒頭段落"), raw.index("左セル | 右セル"))
        self.assertLess(raw.index("左セル | 右セル"), raw.index("末尾段落"))

    def test_detects_numbered_and_bullet_lists(self) -> None:
        def build(doc: Document) -> None:
            p1 = doc.add_paragraph("番号付き")
            p1.style = "List Number"
            p2 = doc.add_paragraph("箇条書き")
            p2.style = "List Bullet"

        raw = extract_text_from_docx(self._doc_bytes(build))
        self.assertIn("1. 番号付き", raw)
        self.assertIn("• 箇条書き", raw)

    @patch("extractor._extract_textbox_texts")
    def test_appends_textbox_content(self, mock_txbx) -> None:
        mock_txbx.return_value = ["テキストボックス内テキスト"]

        def build(doc: Document) -> None:
            doc.add_paragraph("本文")

        raw = extract_text_from_docx(self._doc_bytes(build))
        self.assertIn("本文", raw)
        self.assertIn("テキストボックス内テキスト", raw)


if __name__ == "__main__":
    unittest.main()
