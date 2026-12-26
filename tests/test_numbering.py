"""Check the section numbers against the ones Microsoft Word displays."""
import json
import unittest
from pathlib import Path

from docx import Document

from deallint.numbering import format_number, read_numbers

ROOT = Path(__file__).resolve().parent.parent
# Read from Word itself: [displayed number, start of the paragraph's text]
WORD_NUMBERS = json.loads((ROOT / "tests" / "word_numbers.json").read_text(encoding="utf-8"))


class NumberingTest(unittest.TestCase):
    def test_matches_word(self):
        for name, expected in WORD_NUMBERS.items():
            with self.subTest(name):
                found = read_numbers(Document(ROOT / "samples" / name))
                self.assertEqual([[p.label, p.text[:40]] for p in found], expected)

    def test_full_references(self):
        references = [p.reference for p in read_numbers(Document(ROOT / "samples" / "spa_1.docx"))]
        self.assertEqual(len(references), len(set(references)))
        for reference in ("4", "3.10", "7.1(c)"):
            self.assertIn(reference, references)
        self.assertNotIn("4.7", references)

    def test_document_without_numbers(self):
        self.assertEqual(read_numbers(Document(ROOT / "samples" / "term_sheet.docx")), [])

    def test_number_formats(self):
        self.assertEqual(format_number(28, "lowerLetter"), "bb")
        self.assertEqual(format_number(3, "upperLetter"), "C")
        self.assertEqual(format_number(14, "lowerRoman"), "xiv")
        self.assertEqual(format_number(9, "upperRoman"), "IX")


if __name__ == "__main__":
    unittest.main()
