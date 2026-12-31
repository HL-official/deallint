"""Check the section numbers against the ones Microsoft Word displays."""
import json
import unittest
from pathlib import Path

from docx import Document
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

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

    def references(self, *texts):
        document = Document()
        for text in texts:
            document.add_paragraph(text)
        return [p.reference for p in read_numbers(document)]

    def test_typed_numbers(self):
        self.assertEqual(
            self.references("1. Sale.", "1.1 Price.", "(a) One", "(i) One", "(ii) Two", "(b) Two", "Section 1.2. Closing", "2. General"),
            ["1", "1.1", "1.1(a)", "1.1(a)(i)", "1.1(a)(ii)", "1.1(b)", "1.2", "2"],
        )

    def test_typed_i_after_h_is_a_letter(self):
        marks = [f"({letter}) Text" for letter in "abcdefghij"]
        self.assertEqual(self.references("1.5 Terms.", *marks)[-2:], ["1.5(i)", "1.5(j)"])

    def test_starts_again_after_a_table_of_contents(self):
        contents = ["1.", "1.1", "1.2", "2.", "3.", "3.10"]
        self.assertEqual(
            self.references(*contents, "1. Sale.", "1.1Price. It pays.", "(a)The price.", "1.2 Closing.")[len(contents):],
            ["1", "1.1", "1.1(a)", "1.2"],
        )

    def test_page_numbers_are_not_sections(self):
        self.assertEqual(
            self.references("1. Sale", "1.1 Price.", "2.", "1.2 Closing.", "(a) It closes.", "3.", "(b) It pays.", "2. Promises"),
            ["1", "1.1", "1.2", "1.2(a)", "1.2(b)", "2"],
        )

    def test_a_title_can_start_with_a_section_of_a_law(self):
        self.assertEqual(self.references("1. Sale", "1.1 Price", "1.2 83(b) Elections. None.", "1.3 409A Plans"), ["1", "1.1", "1.2", "1.3"])

    def test_other_numbers_are_not_sections(self):
        self.assertEqual(self.references("1050 Walnut St.", "30 days later", "1. Sale", "45. Not a section", "1.2 million"), ["1"])

    def test_section_headings_without_a_dot(self):
        self.assertEqual(
            self.references("SECTION 1", "Sale of the Shares", "1.1 Price.", "SECTION 2", "Closing", "Section 3 General"),
            ["1", "1.1", "2", "3"],
        )
        self.assertEqual(self.references("1. Sale", "Section 2 of the Act applies.", "2 Closings", "SECTION 40"), ["1"])

    def test_word_lists_that_restart_and_articles(self):
        document = Document()
        numbering = document.part.numbering_part.element
        numbering.insert(0, parse_xml(
            f'<w:abstractNum {nsdecls("w")} w:abstractNumId="90">'
            '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="upperRoman"/><w:lvlText w:val="ARTICLE %1"/></w:lvl>'
            '<w:lvl w:ilvl="1"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:isLgl/><w:lvlText w:val="Section %1.%2"/></w:lvl>'
            "</w:abstractNum>"
        ))
        first = numbering.add_num(90)
        again = numbering.add_num(90)
        again.add_lvlOverride(ilvl=1).add_startOverride(1)
        for num, level in ((first, 0), (first, 1), (first, 1), (again, 1), (again, 1)):
            properties = document.add_paragraph("Text")._p.get_or_add_pPr().get_or_add_numPr()
            properties.get_or_add_ilvl().val, properties.get_or_add_numId().val = level, num.numId
        self.assertEqual([p.reference for p in read_numbers(document)], ["I", "1.1", "1.2", "1.1", "1.2"])

    def test_number_formats(self):
        self.assertEqual(format_number(28, "lowerLetter"), "bb")
        self.assertEqual(format_number(3, "upperLetter"), "C")
        self.assertEqual(format_number(14, "lowerRoman"), "xiv")
        self.assertEqual(format_number(9, "upperRoman"), "IX")


if __name__ == "__main__":
    unittest.main()
