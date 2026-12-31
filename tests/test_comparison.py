"""Check the comparison, and all the checks together, with fixed model answers."""
import json
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from docx import Document

from deallint.checks import check_agreement
from deallint.comparison import compare_terms, score_terms
from deallint.findings import Source
from deallint.terms import BLANK_TERM, CONDITIONAL, NOT_FOUND, Term

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
ANSWERS = json.loads((SAMPLES / "answers.json").read_text(encoding="utf-8"))
DEAL = {
    "company": "Lantern Robotics, Inc.",
    "investor": "Northfield Ventures Fund I, L.P.",
    "price_per_share": Decimal("1.20"),
    "number_of_shares": Decimal(10_000_000),
    "closing_date": date(2027, 3, 31),
    "board_seats": Decimal(1),
}
SHEET = {name: Term(value, "term sheet") for name, value in DEAL.items()}

INTRO = "Lantern Robotics, Inc., a Delaware corporation, and Northfield Ventures Fund I, L.P., a Delaware limited partnership"
CLOSING = "The purchase and sale of the Shares (the Closing) shall take place remotely, by electronic exchange of documents"
# In SPA 1 the model picks the correct price, which must not hide the wrong one.
REPLIES = {
    "spa_1.docx": {"closing_date": (CLOSING, "April 30, 2027"), "board_seats": ("cause one individual designated by the Purchaser", "1")},
    "spa_2.docx": {"closing_date": (CLOSING, "March 31, 2027"), "board_seats": ("cause two individuals designated by the Purchaser", "2")},
}
SHARED = {
    "company": (INTRO, DEAL["company"]),
    "investor": (INTRO, DEAL["investor"]),
    "price_per_share": ("the Purchaser shall pay the Company for 10,000,000 Shares at $1.20 per Share", "1.20"),
    "number_of_shares": ("the Purchaser shall pay the Company for 10,000,000 Shares at $1.20 per Share", "10,000,000"),
}


def compare(*texts, **changes):
    """Compare an agreement made of these texts. Its terms match the deal, apart from the changes."""
    document = Document()
    for text in texts:
        document.add_paragraph(text)
    terms = {name: Term(value, "a sentence", "1.1", 0) for name, value in DEAL.items()} | changes
    return compare_terms(SHEET, terms, document)


class ComparisonTest(unittest.TestCase):
    def test_all_checks_find_every_planted_error_and_nothing_else(self):
        for name, errors in ANSWERS.items():
            with self.subTest(name):
                expected = {
                    (error["type"], place["section"], place["sentence"])
                    for error in errors for place in error["locations"]
                }
                answers = {**SHARED, **REPLIES[name]}
                reply = {term: dict(zip(("sentence", "value"), answer)) for term, answer in answers.items()}
                found = check_agreement(Document(SAMPLES / name), SHEET, ask=lambda prompt, schema: reply)
                self.assertEqual({(f.type, f.section, f.sentence) for f in found}, expected)
                self.assertEqual(len(found), len(expected))

    def test_matching_terms_give_no_findings(self):
        self.assertEqual(compare("The price is $1.20 per share, par value $0.0001 per share."), [])

    def test_message_shows_both_values(self):
        finding = compare(closing_date=Term(date(2027, 4, 30), "a sentence", "2.3", 0))[0]
        self.assertEqual(finding.message, "The closing date here is April 30, 2027, but the term sheet says March 31, 2027.")
        finding = compare(number_of_shares=Term(Decimal(9_000_000), "a sentence", "2.1", 0))[0]
        self.assertEqual(finding.message, "The number of shares here is 9,000,000, but the term sheet says 10,000,000.")

    def test_gives_the_fix_and_quotes_both_documents(self):
        finding = compare("The price is $1.25 per share.")[0]
        self.assertEqual(finding.fix, "$1.20")
        self.assertEqual(finding.sources, [
            Source("Agreement", "The price is $1.25 per share.", "$1.25"),
            Source("Term sheet", "term sheet", "$1.20"),
        ])

    def test_offers_no_fix_without_exact_words_to_replace(self):
        finding = compare(board_seats=Term(Decimal(2), "It may designate two directors.", "5.1", 0))[0]
        self.assertEqual((finding.found, finding.fix), ("2", None))

    def test_checks_every_price(self):
        found = compare("It pays $1.20 per share.", "The price is $1.25 per share.", "It repays $1.255 per share.")
        self.assertEqual([f.found for f in found], ["$1.25", "$1.255"])

    def test_checks_every_full_name(self):
        same = ("NORTHFIELD VENTURES FUND I, L.P.", "Northfield Ventures Fund I LP", "Northfield Ventures agrees.")
        self.assertEqual(compare(*same), [])
        found = compare("Send it to Northfield Ventures Fund II, L.P., in Delaware.", "Lantern Robotics, LLC signs.")
        self.assertEqual({f.found for f in found}, {"Northfield Ventures Fund II, L.P.", "Lantern Robotics, LLC"})
        self.assertTrue(all(f.message.endswith(".") and not f.message.endswith("..") for f in found))

    def test_checks_every_name_even_after_a_comma(self):
        found = compare("Send it to Lantern Robotics Holdings, Inc., in Delaware.")
        self.assertEqual([f.found for f in found], ["Lantern Robotics Holdings, Inc."])

    def test_skips_a_company_presented_as_another_one(self):
        self.assertEqual(compare("It may tell its manager, Northfield Ventures Management, LLC, and its partners."), [])

    def test_skips_other_amounts_per_share(self):
        self.assertEqual(compare(
            "It shall not pay any dividend above $0.01 per share.", "Each option has an exercise price of $0.40 per share."
        ), [])
        self.assertEqual(len(compare("It pays no dividend. The price is $1.25 per share.")), 1)

    def test_checks_the_share_count_where_it_is_defined_and_priced(self):
        found = compare(
            "\u201cShares\u201d means the 12,000,000 shares of preferred stock, convertible into 9,000,000 shares of common stock.",
            "The Purchaser pays for 11,000,000 Shares at $1.20 per Share.",
            "It has 30,000,000 shares outstanding and sold 500,000 shares of common stock last year.",
        )
        self.assertEqual([f.found for f in found], ["12,000,000", "11,000,000"])

    def test_checks_every_place_where_shares_are_bought(self):
        found = compare(
            "The Company desires to issue to the Purchaser, on these terms, 1,200 shares of Series A Preferred Stock.",
            "The Purchaser agrees to purchase from the Company 1,300 shares of Series A Convertible Preferred Stock.",
        )
        self.assertEqual([f.found for f in found], ["1,200", "1,300"])

    def test_skips_shares_that_are_not_being_bought_now(self):
        self.assertEqual(compare(
            "The investor shall have the option (but not the obligation) to purchase up to 500 shares of Series A Preferred Stock.",
            "It may sell 600 additional shares of Series A Preferred Stock later.",
            "It reserved for issuance 700 shares of its stock.",
            "It will issue 800 shares on conversion of the Shares.",
            "It agreed to issue 900 shares of Common Stock to its founder.",
            "Under the Purchase Agreement it has 950 shares.",
        ), [])

    def test_shares_sold_in_parts(self):
        parts = ["The Purchaser shall purchase 6,000,000 Shares.", "Later it shall purchase another {} Shares."]
        self.assertEqual(compare(parts[0], parts[1].format("4,000,000")), [])
        self.assertEqual(len(compare(parts[0], parts[1].format("5,000,000"))), 2)

    def test_the_most_shares_that_can_be_sold(self):
        text = "The aggregate number of Shares sold at all Closings shall not exceed {} shares."
        self.assertEqual(compare(text.format("10,000,000")), [])
        self.assertEqual([f.found for f in compare(text.format("10,500,000"))], ["10,500,000"])

    def test_a_match_shows_the_confirmed_value(self):
        document = Document()
        for text in ("The Purchaser shall purchase 6,000,000 Shares.", "Later it shall purchase another 4,000,000 Shares."):
            document.add_paragraph(text)
        terms = SHEET | {"number_of_shares": Term(Decimal(6_000_000), "The Purchaser shall purchase 6,000,000 Shares.", "Introduction", 0)}
        result = next(r for r in score_terms(SHEET, terms, compare_terms(SHEET, terms, document)) if r.name == "number_of_shares")
        self.assertEqual((result.status, result.agreement), ("match", "10,000,000"))

    def test_each_series_has_its_own_price(self):
        text = "It buys Series Seed-1 Preferred Stock at {} per share and Series Seed-2 Preferred Stock at $0.90 per share."
        self.assertEqual(compare(text.format("$1.20")), [])
        self.assertEqual(len(compare(text.format("$1.30"))), 2)
        self.assertEqual(len(compare("It costs $1.20 per share, and later $0.90 per share.")), 1)

    def test_an_investor_named_only_where_it_signs(self):
        contract = ["Made by the investors listed on Exhibit A (the \u201cPurchasers\u201d).", "1. Sale", "IN WITNESS WHEREOF, they signed.", "{}"]
        unknown = Term(None, problem="It could not be confirmed.")
        found = compare(*contract[:3], "NORTHFIELD VENTURES FUND I, L.P.", investor=unknown)
        self.assertEqual([f for f in found if f.term == "investor"], [])
        found = compare(*contract[:3], "NORTHFIELD VENTURES FUND II, L.P.", investor=unknown)
        self.assertEqual([f.term for f in found if f.term == "investor"], ["investor"])

    def test_checks_common_stock_when_that_is_the_deal(self):
        found = compare("The Purchaser agrees to purchase 900 shares of Common Stock.")
        self.assertEqual([f.found for f in found], ["900"])

    def test_checks_every_closing_deadline(self):
        found = compare(
            "The sale (the \u201cClosing\u201d) shall take place remotely, on a day that is on or before March 31, 2027.",
            "Either party may end this if the Closing has not occurred on or before April 15, 2027, unless it caused the delay.",
            "After the Closing, the Company shall file its report by June 30, 2027.",
            "At the Closing, it shall deliver the accounts signed before January 5, 2027.",
        )
        self.assertEqual([f.found for f in found], ["April 15, 2027"])

    def test_skips_examples_conversion_rates_and_names_with_a_number(self):
        self.assertEqual(compare(
            "The sale of the Series A-1 Shares takes place today.",
            "By way of illustration, if a holder agrees to purchase 300,000 shares at $9.00 per share, it pays more.",
            "Notes convert at the conversion rate of one share of Series A-1 Preferred Stock for each $1.00 per share of principal.",
        ), [])

    def test_no_reminder_when_code_finds_the_share_count_itself(self):
        unread = Term(problem="could not be confirmed")
        self.assertEqual(compare("The Purchaser pays for 10,000,000 Shares at $1.20 per Share.", number_of_shares=unread), [])

    def test_asks_the_reader_to_check_unconfirmed_terms(self):
        finding = compare(board_seats=Term(problem="The model did not find this term."))[0]
        self.assertEqual(finding.type, "unconfirmed_term")
        self.assertIn("Please check the number of board seats in the agreement yourself.", finding.message)

    def test_terms_missing_from_the_term_sheet_are_one_note(self):
        gaps = {"board_seats": Term(gap=NOT_FOUND), "closing_date": Term(gap=BLANK_TERM)}
        found = compare_terms(SHEET | gaps, SHEET, Document())
        self.assertEqual([f.type for f in found], ["not_compared"])
        self.assertIn("closing date, number of board seats.", found[0].message)

    def test_blank_term_points_to_the_blank(self):
        finding = compare(price_per_share=Term(None, "It is $[__] per share.", "1.1", 0, gap=BLANK_TERM, words="[__]"))[0]
        self.assertEqual((finding.type, finding.found, finding.section, finding.fix), ("blank_term", "[__]", "1.1", None))
        self.assertEqual(finding.message, "The price per share is not filled in. The term sheet says $1.20.")

    def test_term_that_is_not_in_the_agreement(self):
        message = compare(board_seats=Term(gap=NOT_FOUND))[0].message
        self.assertEqual(message, "The number of board seats was not found in this agreement. It may be in another one, such as a voting agreement.")

    def test_conditional_closing_unless_a_deadline_is_stated(self):
        term = Term(None, "It closes when all conditions are met.", "2", 0, gap=CONDITIONAL)
        self.assertIn("no fixed date", compare(closing_date=term)[0].message)
        self.assertEqual(compare("The Closing shall occur on or before March 31, 2027.", closing_date=term), [])

    def test_says_when_the_date_is_the_agreements_own(self):
        term = Term(date(2027, 1, 5), "It closes on the date of this Agreement.", "2", 0, on_signing=True)
        finding = compare(closing_date=term)[0]
        self.assertEqual(finding.message, "The closing is on the date of this agreement, January 5, 2027, but the term sheet says March 31, 2027.")
        self.assertIsNone(finding.fix)


if __name__ == "__main__":
    unittest.main()
