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

    def test_series_a_1_is_one_name(self):
        definitions = "It sells preferred stock (the \u201cSeries A-1 Preferred Stock\u201d and the \u201cSeries A-1 Shares\u201d)."
        self.assertEqual(undefined(definitions, "The Series A-1 Preferred Stock and the Series A-1 Shares are new. It files the Form S-1."), [])
        self.assertEqual(undefined(definitions, "It sells the Series B-1 Shares."), ["Series B-1 Shares"])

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

    def test_skips_well_known_names(self):
        self.assertEqual(undefined(
            '"Board" means the board.',
            "It uses no General Public License code and follows the Rules of Professional Conduct of the State Bar of California.",
            "It files the Second Amended and Restated Charter with the Delaware Secretary of State, or any State.",
            "Disputes go to the Judicial Arbitration and Mediation Services, Inc. in the Commonwealth of Massachusetts.",
        ), [])

    def test_skips_terms_defined_in_another_document(self):
        text = "Each Founder (as defined therein) signs, and it is not a Competitor or FOIA Party (as such terms are defined in the Charter)."
        self.assertEqual(undefined('"Board" means the board.', text), [])
        self.assertEqual(undefined('"Board" means the board.', "It sells any Milestone Shares, as defined below."), ["Milestone Shares"])

    def test_skips_exhibits_by_name(self):
        contract = ['"Board" means the board.', "It is listed on the Schedule of Purchasers.", "IN WITNESS WHEREOF, they signed."]
        for exhibit in (["Exhibit A \u2013 SCHEDULE OF PURCHASERS"], ["Exhibit A -", "Schedule of Purchasers"]):
            self.assertEqual(undefined(*contract, *exhibit), [])
        self.assertEqual(undefined(*contract), ["Schedule of Purchasers"])

    def test_reads_non_breaking_spaces_in_its_own_name(self):
        self.assertEqual(undefined(
            "THIS SERIES\u00a0A STOCK PURCHASE AGREEMENT (this \u201cAgreement\u201d) is made today.",
            "The parties executed this Series\u00a0A Stock Purchase Agreement.",
        ), [])

    def test_a_cut_off_name_is_not_a_term(self):
        board = '"Board" means the board.'
        self.assertEqual(undefined(board, "Each employee signed a Proprietary Information and Inventions Agreement."), [])
        self.assertTrue(undefined(board, "It signs the Registration Rights and Lockup Agreement."))

    def test_losses_and_loss_are_one_term(self):
        self.assertEqual(undefined("the costs (\u201cLosses\u201d) are paid.", "If a Loss occurs, it pays."), [])

    def test_leaves_out_exhibits(self):
        contract = ['"Board" means the board.', "Exhibit A", "It pays any Key Employee.", "IN WITNESS WHEREOF, the parties signed."]
        self.assertEqual(undefined(*contract, "If Purchaser is an Individual:", "Exhibit A", "It pays any Senior Holder."), ["Key Employee"])

    def test_finds_terms_without_an_article(self):
        board = '"Board" means the board.'
        self.assertEqual(undefined(board, "It buys the Purchaser\u2019s Pro Rata Share of them."), ["Pro Rata Share"])
        self.assertEqual(undefined(board, "It allows disposal of Hazardous Materials.", "It stores no Hazardous Materials."), ["Hazardous Materials"] * 2)
        self.assertEqual(undefined(board, "It is within the meaning of the DPA."), ["DPA"])
        self.assertEqual(undefined(board, "It files this with the SEC under the Investors\u2019 Rights Agreement (the \u201cIRA\u201d)."), [])
        self.assertEqual(undefined(board, "3.1 Purchaser\u2019s Trading Activity."), [])

    def test_a_date_does_not_explain_a_term(self):
        text = "It is dated as of the date of the Initial Closing, in the form of Exhibit D."
        self.assertEqual(undefined('"Board" means the board.', text), ["Initial Closing"])

    def test_reads_a_defined_term_to_its_end(self):
        definition = "Each is a \u201cSeries Seed Failure to Invest\u201d for this Agreement."
        self.assertEqual(undefined(definition, "This applies before any Series Seed Failure to Invest."), [])
        self.assertEqual(undefined(definition, "This applies before any Series Seed Failure."), ["Series Seed Failure"])

    def test_reads_unusual_quote_marks(self):
        self.assertEqual(undefined("It is dated June 30 (the \u201cBalance Sheet Date \u201c).", "Since the Balance Sheet Date, nothing changed."), [])
        self.assertEqual(undefined("(the \u201cCertificate of Series \u201cA\u201d Stock\u201d)", "It files the Certificate of Series \u201cA\u201d Stock."), [])

    def test_accepts_stray_spaces_inside_the_quotes(self):
        self.assertEqual(undefined("the terms (\u201c Personal Information \u201d) apply.", "It protects all Personal Information."), [])

    def test_does_not_pass_a_document_it_cannot_check(self):
        with self.assertRaises(ValueError):
            undefined("Any Key Employee may leave.")


if __name__ == "__main__":
    unittest.main()
