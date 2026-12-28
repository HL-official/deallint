"""Check that one check that cannot run does not stop the others."""
import unittest

from docx import Document

from deallint.checks import check_rules


class ChecksTest(unittest.TestCase):
    def test_other_checks_still_run(self):
        document = Document()
        document.add_paragraph("\u201cBoard\u201d means the board. Acme (the \u201cPurchaser\u201d) pays within thirty (45) days under Section 4.7.")
        findings = check_rules(document)
        self.assertEqual([f.type for f in findings], ["number_words_mismatch", "unfinished_check"])
        self.assertIn("references to sections cannot be checked", findings[1].message)

    def test_says_that_exhibits_were_not_checked(self):
        document = Document()
        for text in ("1. Sale.", "IN WITNESS WHEREOF, the parties signed."):
            document.add_paragraph(text)
        self.assertFalse(any("exhibits" in f.message for f in check_rules(document)))
        document.add_paragraph("EXHIBIT A")
        self.assertTrue(any("exhibits" in f.message for f in check_rules(document)))


if __name__ == "__main__":
    unittest.main()
