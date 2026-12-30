"""Check how the model's answers are confirmed. The model itself is replaced by fixed replies.

scripts/check_extraction.py tests the real model.
"""
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from docx import Document

from deallint.extraction import PART_CHARS, TERMS, extract_terms, split_into_parts
from deallint.model import CONTEXT, ModelError, ask_model

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def extract(document, **answers):
    """Extract terms with fixed model answers, each given as (sentence, value)."""
    reply = {name: dict(zip(("sentence", "value"), answers.get(name, ("", "")))) for name in TERMS}
    return extract_terms(document, ask=lambda prompt, schema: reply)


class ExtractionTest(unittest.TestCase):
    def setUp(self):
        self.spa = Document(SAMPLES / "spa_1.docx")

    def test_accepts_a_copy_with_small_differences(self):
        term = extract(self.spa, price_per_share=("Purchase Price means $1.25 per Share.", "1.25"))["price_per_share"]
        self.assertEqual((term.value, term.section), (Decimal("1.25"), "1.1"))
        self.assertEqual(term.sentence, "\u201cPurchase Price\u201d means $1.25 per Share.")

    def test_finds_the_real_sentence_when_the_model_copies_the_wrong_one(self):
        wrong = "The date on which the Closing occurs is called the \u201cClosing Date\u201d in this Agreement."
        term = extract(self.spa, closing_date=(wrong, "April 30, 2027"))["closing_date"]
        self.assertEqual((term.value, term.section), (date(2027, 4, 30), "2.3"))

    def test_rejects_a_value_that_is_not_in_the_document(self):
        term = extract(self.spa, price_per_share=("Purchase Price means $1.35 per Share.", "$1.35"))["price_per_share"]
        self.assertIsNone(term.value)
        self.assertIn("could not be confirmed", term.problem)

    def test_does_not_guess_between_several_sentences(self):
        term = extract(self.spa, number_of_shares=("Something else entirely.", "10,000,000"))["number_of_shares"]
        self.assertIsNone(term.value)

    def test_reads_numbers_written_as_words(self):
        sentence = "the Company shall cause one individual designated by the Purchaser to be elected to the Board."
        self.assertEqual(extract(self.spa, board_seats=(sentence, "1"))["board_seats"].value, 1)

    def test_reads_tables(self):
        term_sheet = Document(SAMPLES / "term_sheet.docx")
        term = extract(term_sheet, price_per_share=("Price per share: $1.20", "$1.20"))["price_per_share"]
        self.assertEqual((term.value, term.sentence), (Decimal("1.20"), "Price per share: $1.20"))

    def test_reports_a_term_the_model_did_not_find(self):
        self.assertIn("did not find", extract(self.spa)["company"].problem)

    def test_refuses_a_document_that_is_too_long(self):
        with patch("deallint.model.requests.post") as post, self.assertRaises(ModelError):
            ask_model("word " * CONTEXT, {})
        post.assert_not_called()

    def test_rejects_a_value_that_is_about_something_else(self):
        cases = {
            "price_per_share": ("It buys 1,000 shares, no par value per share, of the Company, for a purchase price of $6,000,000.", "$6,000,000"),
            "price_per_share, par value": ("It sells common stock, par value $0.001 per share, to the Purchaser.", "$0.001"),
            "price_per_share, par value first": ("It sells common stock, par value per share $0.001.", "$0.001"),
            "price_per_share, conversion": ("Notes convert at a conversion rate of $1.00 per share.", "$1.00"),
            "number_of_shares, example": ("For example, a holder may buy 300,000 shares.", "300,000"),
            "number_of_shares": ("37,502,000 shares of Preferred Stock are authorized.", "37,502,000"),
            "board_seats": ("The authorized size of the Board shall be eight (8) as of the Closing.", "8"),
            "company": ("The Company is and always has been a C corporation.", "The Company is and always has been a C corporation."),
            "investor": ("Each of the investors listed on Exhibit A buys shares.", "the investors listed on Exhibit A"),
        }
        for case, answer in cases.items():
            name = case.split(",")[0]
            with self.subTest(case):
                document = Document()
                document.add_paragraph(answer[0])
                self.assertIsNone(extract(document, **{name: answer})[name].value)

    def test_accepts_both_ways_to_write_a_price(self):
        for sentence in ("The price is $1.20 per share.", "Price per share: $1.20"):
            document = Document()
            document.add_paragraph(sentence)
            self.assertEqual(extract(document, price_per_share=(sentence, "$1.20"))["price_per_share"].value, Decimal("1.20"))

    def test_accepts_a_price_after_the_par_value(self):
        for stock in ("par value $0.001 per share", "no par value"):
            sentence = f"It sells common stock, {stock}, $5.00 per share."
            document = Document()
            document.add_paragraph(sentence)
            self.assertEqual(extract(document, price_per_share=(sentence, "$5.00"))["price_per_share"].value, 5)

    def test_accepts_names_that_start_with_a_number_or_a_small_letter(self):
        for name, accepted in (("5 Trivedi LLC", True), ("eBay Inc.", True), ("8 shares", False), ("each investor", False)):
            document = Document()
            document.add_paragraph(f"Investor: {name}")
            value = extract(document, investor=(f"Investor: {name}", name))["investor"].value
            self.assertEqual(value, name if accepted else None)

    def shares_in_schedule(self, *cells, answer="9,000,000"):
        document = Document()
        for text in ("The price is $10.00 per share.", "IN WITNESS WHEREOF, they signed.", "SCHEDULE OF PURCHASERS", *cells):
            document.add_paragraph(text)
        return extract(
            document, price_per_share=("The price is $10.00 per share.", "$10.00"), number_of_shares=(answer, answer),
        )["number_of_shares"]

    def test_adds_up_the_schedule_of_purchasers(self):
        for paid in (("$", "100,000,000.00"), ("$100,000,000",)):
            self.assertEqual(self.shares_in_schedule("9,000,000", "1,000,000", *paid).value, 10_000_000)
        with_total_row = self.shares_in_schedule("9,000,000", "1,000,000", "10,000,000", "$100,000,000")
        self.assertEqual(with_total_row.value, 10_000_000)

    def test_adds_up_the_schedule_when_the_model_gives_no_number(self):
        cells = ("9,000,000", "1,000,000", "Total", "10,000,000")
        term = self.shares_in_schedule(*cells, "$100,000,000", answer="")
        self.assertEqual((term.value, term.sentence, term.section), (10_000_000, "10,000,000", "Schedule of Purchasers"))
        self.assertIsNone(self.shares_in_schedule(*cells, "$70,000,000", answer="").value)
        self.assertIsNone(self.shares_in_schedule("9,000,000", answer="").value)  # nothing to confirm it with

    def test_does_not_guess_a_total_that_does_not_match_the_price(self):
        self.assertIn("several numbers", self.shares_in_schedule("9,000,000", "1,000,000", "$70,000,000").problem)
        self.assertEqual(self.shares_in_schedule("9,000,000").value, 9_000_000)


FILLER = "The Company keeps its records in good order. " * 200  # about 9,000 characters
PRICE = "The price is {} per share."


class LongDocumentTest(unittest.TestCase):
    def read(self, answer, *texts):
        """Read a long agreement. answer(prompt) gives the model's price, and the prompts are recorded."""
        document = Document()
        for text in texts:
            document.add_paragraph(text)
        self.prompts = []

        def ask(prompt, schema):
            self.prompts.append(prompt)
            value = answer(prompt)
            reply = {name: {"sentence": "", "value": ""} for name in TERMS}
            return reply | {"price_per_share": {"sentence": PRICE.format(value), "value": value}} if value else reply

        return extract_terms(document, ask)["price_per_share"]

    def test_every_paragraph_is_read_once_and_every_request_fits(self):
        lines = [(n, "1", "x" * 7_000) for n in range(10)]
        parts = split_into_parts(lines)
        self.assertEqual([line for part in parts for line in part], lines)
        self.assertGreater(len(parts), 1)
        self.assertTrue(all(sum(len(text) + 1 for *_, text in part) <= PART_CHARS for part in parts))

    def test_short_documents_are_read_once(self):
        self.read(lambda prompt: "", PRICE.format("$1.20"))
        self.assertEqual(len(self.prompts), 1)

    def test_finds_a_term_at_the_end(self):
        term = self.read(lambda prompt: "$1.20" if "$1.20" in prompt else "", *[FILLER] * 5, PRICE.format("$1.20"))
        self.assertEqual((term.value, term.paragraph), (Decimal("1.20"), 5))

    def test_compares_the_answers_from_different_parts(self):
        def answer(prompt):
            if "$9.00" in prompt and "$1.20" in prompt:
                return "$1.20"  # with both in front of it, the model can tell them apart
            return "$9.00" if "$9.00" in prompt else "$1.20" if "$1.20" in prompt else ""

        term = self.read(answer, PRICE.format("$9.00"), *[FILLER] * 5, PRICE.format("$1.20"))
        self.assertEqual(term.value, Decimal("1.20"))
        self.assertLess(len(self.prompts[-1]), 3_000)  # the last request holds only the two candidates

    def test_does_not_choose_when_the_last_answer_is_missing(self):
        def answer(prompt):
            found = [price for price in ("$9.00", "$1.20") if price in prompt]
            return found[0] if len(found) == 1 else ""

        term = self.read(answer, PRICE.format("$9.00"), *[FILLER] * 5, PRICE.format("$1.20"))
        self.assertIsNone(term.value)
        self.assertIn("more than one value", term.problem)

    def test_reports_a_term_that_no_part_has(self):
        self.assertIn("did not find", self.read(lambda prompt: "", *[FILLER] * 5).problem)


if __name__ == "__main__":
    unittest.main()
