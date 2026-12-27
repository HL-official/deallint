"""Check how the model's answers are confirmed. The model itself is replaced by fixed replies.

scripts/check_extraction.py tests the real model.
"""
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from docx import Document

from deallint.extraction import TERMS, extract_terms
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


if __name__ == "__main__":
    unittest.main()
