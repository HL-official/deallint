"""Check how DealLint explains a term that has no value: blanks, signing dates and conditions."""
import unittest
from datetime import date

from docx import Document

from deallint.dates import read_dates
from deallint.extraction import TERMS, extract_terms
from deallint.terms import BLANK_TERM, CONDITIONAL, NOT_FOUND

SIGNING = "The purchase and sale of the Shares shall take place remotely, on the date of this Agreement."


def read(*texts, **answers):
    """Read the terms from these paragraphs. The model finds nothing, apart from these answers."""
    document = Document()
    for text in texts:
        document.add_paragraph(text)
    reply = {name: dict(zip(("sentence", "value"), answers.get(name, ("", "")))) for name in TERMS}
    return extract_terms(document, ask=lambda prompt, schema: reply)


class GapsTest(unittest.TestCase):
    def test_finds_blanks(self):
        cases = {
            "company": ("This is made as of [____], 20[__], by [____________], a Delaware corporation (the \u201cCompany\u201d).", "[____________]"),
            "price_per_share": ("It buys them at a purchase price of $[\u25cf] per share.", "$[\u25cf] per share"),
            "number_of_shares": ("It authorized the sale of an aggregate of [\u25cf] shares of its stock.", "[\u25cf]"),
            "closing_date": ("The Closing shall take place on or before [________].", "[________]"),
        }
        for name, (sentence, blank) in cases.items():
            with self.subTest(name):
                term = read("Heading", sentence)[name]
                self.assertEqual((term.value, term.gap, term.words, term.paragraph), (None, BLANK_TERM, blank, 1))

    def test_points_to_a_blank_the_model_gives_as_its_answer(self):
        sentence = "Investor: ____________ (the lead)"
        term = read(sentence, investor=(sentence, "____________"))["investor"]
        self.assertEqual((term.gap, term.sentence), (BLANK_TERM, sentence))

    def test_other_blanks_are_not_the_price_or_the_share_count(self):
        terms = read("It has [___] shares of common stock, $[__] par value per share, and paid $[___] in legal fees.")
        self.assertEqual({term.gap for term in terms.values()}, {NOT_FOUND})

    def test_the_price_blank_is_not_the_par_value(self):
        sentence = "It buys that number of shares, $[__] par value per share, at a purchase price of $[__] per share."
        terms = read(sentence, price_per_share=(sentence, "$[__]"), number_of_shares=(sentence, "[__]"))
        self.assertEqual(terms["price_per_share"].words, "$[__] per share")
        self.assertEqual(terms["number_of_shares"].gap, NOT_FOUND)

    def test_accepts_a_blank_in_a_short_line(self):
        term = read("Price: $[__]", price_per_share=("Price: $[__]", "$[__]"))["price_per_share"]
        self.assertEqual((term.gap, term.words), (BLANK_TERM, "[__]"))

    def test_the_size_of_the_board_is_not_the_investors_seats(self):
        sentence = "The authorized size of the Board shall be five (5)."
        others = ("It pays within five days.", "It keeps records for five years.")
        self.assertEqual(read(sentence, *others, board_seats=(sentence, "5"))["board_seats"].gap, NOT_FOUND)

    def test_uses_the_agreement_date_when_it_closes_on_signing(self):
        for written in ("April 11, 2025", "the 11th day of April, 2025"):
            term = read(f"This Purchase Agreement (this \u201cAgreement\u201d) is made as of {written}, by Acme.", SIGNING)["closing_date"]
            self.assertEqual((term.value, term.sentence, term.on_signing), (date(2025, 4, 11), SIGNING, True))

    def test_the_agreement_date_can_be_blank(self):
        term = read("This Purchase Agreement (this \u201cAgreement\u201d) is made as of [____], 20[__], by Acme.", SIGNING)["closing_date"]
        self.assertEqual((term.gap, term.words, term.paragraph), (BLANK_TERM, "[____]", 0))

    def test_a_blank_address_is_not_the_closing_date(self):
        opening = "This Agreement (the \u201cAgreement\u201d) is made as of \u25cf , 20__, by Acme."
        closing = "The Closing shall take place on the date hereof, at the offices of [\u25cf]."
        term = read(opening, closing, closing_date=(closing, "[\u25cf]"))["closing_date"]
        self.assertEqual((term.words, term.sentence), ("\u25cf", opening))

    def test_does_not_use_the_agreement_date_without_closing_on_signing(self):
        term = read("This Agreement (this \u201cAgreement\u201d) is made as of April 11, 2025.", "It is true on the date of this Agreement.")
        self.assertEqual(term["closing_date"].gap, NOT_FOUND)

    def test_a_closing_that_depends_on_conditions(self):
        term = read("\u201cClosing Date\u201d means the day when all of the conditions in Section 5 are satisfied or waived.")["closing_date"]
        self.assertEqual(term.gap, CONDITIONAL)

    def test_words_that_only_point_to_the_value_are_not_an_answer(self):
        sentence = "It buys the number of shares set forth on Exhibit A."
        term = read(sentence, number_of_shares=(sentence, "set forth on Exhibit A"))["number_of_shares"]
        self.assertEqual(term.gap, NOT_FOUND)

    def test_reads_dates_in_every_common_style(self):
        for text in ("March 3, 2027", "March 3rd, 2027", "3 March 2027", "the 3rd day of March, 2027"):
            self.assertEqual(read_dates(text), [date(2027, 3, 3)], text)
        self.assertEqual(read_dates("February 30, 2027"), [])


if __name__ == "__main__":
    unittest.main()
