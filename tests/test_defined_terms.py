"""Check the undefined terms results against the sample answer key."""
import json
import unittest
from pathlib import Path

from docx import Document

from deallint.defined_terms import check_undefined_terms

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
ANSWERS = json.loads((SAMPLES / "answers.json").read_text(encoding="utf-8"))


def undefined(*texts):
    document = Document()
    for text in texts:
        document.add_paragraph(text)
    return [finding.found for finding in check_undefined_terms(document)]


class DefinedTermsTest(unittest.TestCase):
    def test_matches_answer_key(self):
        for name, errors in ANSWERS.items():
            with self.subTest(name):
                expected = [
                    (place["section"], place["sentence"])
                    for error in errors if error["type"] == "undefined_term"
                    for place in error["locations"]
                ]
                found = check_undefined_terms(Document(SAMPLES / name))
                self.assertEqual([(f.section, f.sentence) for f in found], expected)

    def test_accepts_defined_terms(self):
        definitions = '"Business Day" means a weekday. "Common Stock" means stock of Acme (the "Company").'
        self.assertEqual(undefined(definitions, "On each Business Day and on any two Business Days."), [])
        self.assertEqual(undefined(definitions, "The Company Common Stock is listed."), [])

    def test_accepts_a_definition_that_comes_later(self):
        self.assertEqual(undefined("The Closing Date is near.", 'The day of closing is the "Closing Date."'), [])

    def test_skips_names(self):
        text = "Lantern Robotics, 100 Example Way, files with the Secretary of State of the State of Delaware."
        self.assertEqual(undefined('"Board" means the board.', text), [])

    def test_series_a_is_not_the_word_a(self):
        definitions = '"Series A Preferred Stock" means the Series A preferred stock.'
        self.assertEqual(undefined(definitions, "It holds Series A Preferred Stock."), [])

    def test_reports_part_of_a_longer_term_only_when_used_alone(self):
        definitions = '"Series A Preferred Stock" means the Series A preferred stock.'
        found = undefined(definitions, "It holds Series A Preferred Stock.", "A Preferred Stock dividend is paid.")
        self.assertEqual(found, ["Preferred Stock"])

    def test_reports_a_term_that_starts_with_a_name(self):
        self.assertEqual(undefined('"Board" means the board.', "Any Series A Director may vote."), ["Series A Director"])

    def test_reports_every_use(self):
        found = undefined('"Board" means the board.', "Any Key Employee may leave.", "If Key Employees leave, tell us.")
        self.assertEqual(found, ["Key Employee", "Key Employee"])

    def test_reports_single_words(self):
        board = '"Board" means the board.'
        found = undefined(board, "It is free of any Lien.", "Liens on its assets are listed.", "No Lien exists.")
        self.assertEqual(found, ["Lien", "Lien", "Lien"])
        self.assertEqual(undefined(board, '"Lien" means a pledge.', "It is free of all Liens."), [])

    def test_skips_single_words_that_are_not_terms(self):
        self.assertEqual(undefined(
            '"Board" means the board.',
            "No Conflict. It is a Delaware corporation and shall not close on a Saturday or a Sunday.",
            "It files a Form D with the State, under any Rule 501 exemption, and an Investor may see a Section of it.",
        ), [])

    def test_skips_laws_and_public_bodies(self):
        self.assertEqual(undefined(
            '"Board" means the board.',
            "It follows the Resource Conservation and Recovery Act and the Federal Food, Drug, and Cosmetic Act.",
            "It reports to the Commodity Futures Trading Commission and the Office of Foreign Assets Control.",
            "The Chief Executive Officer signs under the Delaware General Corporation Law.",
        ), [])

    def test_a_law_nearby_does_not_hide_a_term(self):
        found = undefined('"Board" means the board.', "It has a Material Adverse Effect and the Securities Act applies.")
        self.assertEqual(found, ["Material Adverse Effect"])
        self.assertEqual(undefined('"Board" means the board.', "It follows all Environmental Laws."), ["Environmental Laws"])

    def test_skips_documents_that_are_defined_or_attached(self):
        self.assertEqual(undefined(
            "\u201cRight of First Refusal and Co-Sale Agreement\u201d means the agreement among the parties.",
            "It signs the Right of First Refusal and Co-Sale Agreement.",
            "See the Disclosure Schedule attached as Exhibit C. The Disclosure Schedule is complete.",
            "It is a Liquidation Event (as defined in the certificate).",
        ), [])

    def test_reads_a_possessive_name_as_one_term(self):
        text = "It signs the Investors\u2019 Rights Agreement."
        self.assertEqual(undefined('"Board" means the board.', text), ["Investors\u2019 Rights Agreement"])
        self.assertEqual(undefined("\u201cInvestors\u2019 Rights Agreement\u201d means the agreement.", text), [])

    def test_skips_headings_and_its_own_name(self):
        self.assertEqual(undefined(
            "THIS PREFERRED STOCK PURCHASE AGREEMENT (this \u201cAgreement\u201d) is made today.",
            "3.6 No Public Market. The Company agrees.", "Conditions to the Purchasers\u2019 Obligations at Closing",
            "The parties sign this Preferred Stock Purchase Agreement.",
        ), [])

    def test_skips_filings_exchanges_and_dated_documents(self):
        self.assertEqual(undefined(
            '"Board" means the board. "Shareholder" means a holder of "Shares".',
            "It files a Current Report on Form 8-K under this Article IV, and lists on the Nasdaq Capital Market.",
            "It signed the Mutual Nondisclosure Agreement, dated as of April 22, 2019. (k)No General Solicitation.",
            "It votes all Shareholders\u2019 Shares.", "(k)No General Solicitation. The Company did not advertise.",
        ), ["General Solicitation"])  # the one in the middle of a paragraph

    def test_losses_and_loss_are_one_term(self):
        self.assertEqual(undefined("the costs (\u201cLosses\u201d) are paid.", "If a Loss occurs, it pays."), [])

    def test_leaves_out_exhibits(self):
        contract = ['"Board" means the board.', "Exhibit A", "IN WITNESS WHEREOF, the parties signed."]
        self.assertEqual(undefined(*contract, "It pays any Key Employee.", "Exhibit A", "It pays any Senior Holder."), ["Key Employee"])

    def test_accepts_stray_spaces_inside_the_quotes(self):
        self.assertEqual(undefined("the terms (\u201c Personal Information \u201d) apply.", "It protects all Personal Information."), [])

    def test_does_not_pass_a_document_it_cannot_check(self):
        with self.assertRaises(ValueError):
            undefined("Any Key Employee may leave.")


if __name__ == "__main__":
    unittest.main()
