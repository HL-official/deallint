"""Check how each deal term counts towards the match score."""
import unittest
from datetime import date

from docx import Document

from deallint.comparison import compare_terms, score_terms
from deallint.terms import BLANK_TERM, NOT_FOUND, UNCONFIRMED, Term
from tests.test_comparison import DEAL, SHEET


def score(text="The parties agree.", sheet=None, **changes):
    """Score an agreement with this text. Its terms match the deal, apart from the changes."""
    document = Document()
    document.add_paragraph(text)
    sheet = SHEET | (sheet or {})
    terms = {name: Term(value, "a sentence", "1.1", 0) for name, value in DEAL.items()} | changes
    results = score_terms(sheet, terms, compare_terms(sheet, terms, document))
    return {result.name: result for result in results}


class ScoreTest(unittest.TestCase):
    def test_every_term_can_match(self):
        self.assertEqual([result.status for result in score().values()], ["match"] * 6)

    def test_shows_both_values_when_they_differ(self):
        result = score(closing_date=Term(date(2027, 4, 30), "a sentence", "2.3", 0))["closing_date"]
        self.assertEqual((result.status, result.term_sheet, result.agreement), ("differs", "March 31, 2027", "April 30, 2027"))

    def test_one_wrong_place_is_enough_to_differ(self):
        result = score("The price is $1.25 per share.")["price_per_share"]  # the model's own answer is right
        self.assertEqual((result.status, result.agreement), ("differs", "$1.25"))

    def test_a_term_without_a_confirmed_value_is_not_a_match(self):
        for gap in (BLANK_TERM, NOT_FOUND, UNCONFIRMED):
            with self.subTest(gap):
                result = score(board_seats=Term(gap=gap, problem="Why."))["board_seats"]
                self.assertEqual((result.status, result.agreement), ("check", None))

    def test_a_term_the_term_sheet_leaves_out_is_not_counted(self):
        self.assertEqual(score(sheet={"board_seats": Term(gap=NOT_FOUND)})["board_seats"].status, "not_given")
        # But a value that is there and could not be confirmed is something to check.
        unclear = Term(gap=UNCONFIRMED, problem="Why.")
        self.assertEqual(score(sheet={"board_seats": unclear})["board_seats"].status, "check")

    def test_company_and_investor_are_scored_apart(self):
        results = score(investor=Term("Alder Partners, LLC", "a sentence", "1.1", 0))
        self.assertEqual((results["company"].status, results["investor"].status), ("match", "differs"))


if __name__ == "__main__":
    unittest.main()
