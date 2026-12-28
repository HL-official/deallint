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


if __name__ == "__main__":
    unittest.main()
