"""Check the party word results against the sample answer key."""
import json
import unittest
from pathlib import Path

from docx import Document

from deallint.findings import Source
from deallint.party_terms import check_party_terms

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
ANSWERS = json.loads((SAMPLES / "answers.json").read_text(encoding="utf-8"))
PARTIES = 'This is between Acme (the "Company") and Birch (the "Purchaser").'


def check(*texts):
    document = Document()
    for text in texts:
        document.add_paragraph(text)
    return check_party_terms(document)


class PartyTermsTest(unittest.TestCase):
    def test_matches_answer_key(self):
        for name, errors in ANSWERS.items():
            with self.subTest(name):
                expected = [
                    (place["section"], place["sentence"], error["found"])
                    for error in errors if error["type"] == "inconsistent_party_term"
                    for place in error["locations"]
                ]
                found = check_party_terms(Document(SAMPLES / name))
                self.assertEqual([(f.section, f.sentence, f.found) for f in found], expected)

    def test_suggests_the_defined_word(self):
        self.assertIn("uses \u201cPurchaser\u201d", check(PARTIES, "The Buyer shall pay.")[0].message)
        self.assertIn("uses \u201cCompany\u201d", check(PARTIES, "It binds the Issuer.")[0].message)

    def test_gives_the_fix_and_quotes_the_definition(self):
        finding = check(PARTIES, "The Buyer shall pay.")[0]
        self.assertEqual(finding.fix, "Purchaser")
        self.assertEqual(finding.sources, [Source("Definition", PARTIES, "Purchaser")])

    def test_does_not_guess_a_word(self):
        finding = check(PARTIES, "The Seller shall pay.")[0]
        self.assertNotIn("uses", finding.message)
        self.assertEqual((finding.fix, finding.sources), (None, []))

    def test_skips_other_meanings(self):
        for text in (
            "The Purchaser is an accredited investor.",
            "The Purchaser is an Accredited Investor.",
            "The Company shall sign the Investor Rights Agreement.",
        ):
            with self.subTest(text):
                self.assertEqual(check(PARTIES, text), [])

    def test_accepts_a_defined_party(self):
        self.assertEqual(check(PARTIES, 'Cedar (the "Investor") joins.', "The Investor shall pay."), [])

    def test_reports_a_sentence_once(self):
        self.assertEqual(len(check(PARTIES, "If Investor sells, the Investor and other Investors pay.")), 1)

    def test_does_not_pass_a_document_it_cannot_check(self):
        with self.assertRaises(ValueError):
            check("The Investor shall pay.")

    def test_accepts_the_word_in_a_possessive_name(self):
        document = Document()
        document.add_paragraph("Acme (the \u201cPurchaser\u201d) signs the Investors\u2019 Rights Agreement.")
        self.assertEqual(check_party_terms(document), [])


if __name__ == "__main__":
    unittest.main()
