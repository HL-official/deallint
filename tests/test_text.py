"""Check which parts of a document are read, and how they are labeled."""
import unittest

from docx import Document

from deallint.text import document_lines


def lines(*texts):
    document = Document()
    for text in texts:
        document.add_paragraph(text)
    return [(section, text) for _, section, text in document_lines(document)]


class DocumentLinesTest(unittest.TestCase):
    def test_reads_the_schedule_of_purchasers_but_no_other_exhibit(self):
        found = lines(
            "1. Sale.", "IN WITNESS WHEREOF, the parties signed.",
            "EXHIBIT A", "SCHEDULE OF PURCHASERS", "Acme Fund: 500 shares", "EXHIBIT B", "FORM OF CHARTER", "1. Name.",
        )
        self.assertEqual([text for _, text in found], [
            "1. Sale.", "IN WITNESS WHEREOF, the parties signed.", "SCHEDULE OF PURCHASERS", "Acme Fund: 500 shares",
        ])
        self.assertEqual(found[-1][0], "Schedule of Purchasers")

    def test_the_introduction_is_not_part_of_the_contents_list(self):
        found = lines("1.", "2.", "This Purchase Agreement (this \u201cAgreement\u201d) is made today.", "1. Sale.")
        self.assertEqual([section for section, _ in found], ["1", "2", "Introduction", "1"])


if __name__ == "__main__":
    unittest.main()
