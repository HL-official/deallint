"""Check the cross-reference results against the sample answer key."""
import json
import unittest
from pathlib import Path

from docx import Document

from deallint.cross_references import check_cross_references, find_references
from deallint.text import sentence_at

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
ANSWERS = json.loads((SAMPLES / "answers.json").read_text(encoding="utf-8"))


def numbers(text):
    return [number for number, _ in find_references(text)]


class CrossReferenceTest(unittest.TestCase):
    def test_matches_answer_key(self):
        for name, errors in ANSWERS.items():
            with self.subTest(name):
                expected = [
                    (place["section"], place["sentence"])
                    for error in errors if error["type"] == "broken_cross_reference"
                    for place in error["locations"]
                ]
                found = check_cross_references(Document(SAMPLES / name))
                self.assertEqual([(f.section, f.sentence) for f in found], expected)

    def test_reads_every_kind_of_reference(self):
        self.assertEqual(numbers("as described in Section 4.7."), ["4.7"])
        self.assertEqual(numbers("under Section 7.1(c), either party"), ["7.1(c)"])
        self.assertEqual(numbers("Sections 3, 4.1 and 5 survive"), ["3", "4.1", "5"])
        self.assertEqual(numbers("Section 6.3 and Section 8 remain"), ["6.3", "8"])
        self.assertEqual(numbers("under Section 7.1 and 30 days later"), ["7.1"])

    def test_skips_sections_of_laws(self):
        self.assertEqual(numbers("exempt under Section 4(a)(2) of the Securities Act"), [])
        self.assertEqual(numbers("Section 4.5 of this Agreement"), ["4.5"])
        self.assertEqual(numbers("Section 4.5 of the Agreement"), ["4.5"])

    def test_skips_laws_written_other_ways(self):
        self.assertEqual(numbers("Code Section 1202(c)(3)(B), Treasury Regulation Section 1.1202-2 and Section 409A"), [])
        self.assertEqual(numbers("Section 121.103 of Title 13, and 42 U.S.C. Section 1320a-7"), [])

    def test_typed_section_numbers(self):
        document = Document()
        for text in ("1. Sale.", "1.1 Price. The price is due under Section 1.2.", "1.2 Closing.", "(a) It closes; and (i) it pays.",
                     "2. General. See Section 1.2(a), Section 1.2(a)(i), Section 1.7 and Section 25100."):
            document.add_paragraph(text)
        self.assertEqual([f.found for f in check_cross_references(document)], ["Section 1.7"])

    def test_finds_the_sentence(self):
        text = "Legends. Lantern Robotics, Inc. Shares follow Section 4.7. The Company agrees."
        self.assertEqual(sentence_at(text, text.index("4.7")), "Lantern Robotics, Inc. Shares follow Section 4.7.")

    def test_does_not_pass_a_document_it_cannot_check(self):
        document = Document()
        document.add_paragraph("See Section 4.7.")
        with self.assertRaises(ValueError):
            check_cross_references(document)


if __name__ == "__main__":
    unittest.main()
