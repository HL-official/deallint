"""Check how the schedule of purchasers is read when a round has several investors."""
import unittest
from decimal import Decimal

from docx import Document

from deallint.comparison import compare_terms
from deallint.extraction import TERMS
from deallint.schedule import find_row, total_shares
from deallint.terms import NOT_FOUND, Term
from deallint.text import SCHEDULE, document_lines

ROWS = [
    ("Name and Address", "Purchase Price", "Shares"),
    ("Blue Harbor Fund II, L.P.\nBoston, MA 02110", "$6,000,000", "5,000,000"),
    ("Alder Partners, LLC", "$3,600,000", "3,000,000"),
]
TOTAL = ("Total", "$9,600,000", "8,000,000")
PRICE = Decimal("1.20")


def agreement(rows, in_table=True):
    document = Document()
    document.add_paragraph("Made by Acme, Inc. and the investors listed on Exhibit A (together, the \u201cPurchasers\u201d).")
    document.add_paragraph("IN WITNESS WHEREOF, the parties signed.")
    document.add_paragraph("SCHEDULE OF PURCHASERS")
    if in_table:
        table = document.add_table(rows=0, cols=3)
        for row in rows:
            for cell, text in zip(table.add_row().cells, row):
                cell.text = text
    else:
        for row in rows:
            for text in row:
                document.add_paragraph(text)
    return document


def compare(document, investor, shares, stated=Decimal(8_000_000)):
    """Compare only the investor and the number of shares with the term sheet."""
    nothing = {name: Term(gap=NOT_FOUND) for name in TERMS}
    sheet = nothing | {"investor": Term(investor, "s"), "number_of_shares": Term(Decimal(shares), "s")}
    terms = nothing | {
        "investor": Term("Blue Harbor Fund II, L.P.", "s"),  # the model names one of them
        "price_per_share": Term(PRICE, "s"),
        "number_of_shares": Term(stated, "8,000,000", SCHEDULE),
    }
    return [f for f in compare_terms(sheet, terms, document) if f.type != "not_compared"]


class ScheduleTest(unittest.TestCase):
    def test_adds_up_the_round_with_or_without_a_total_row(self):
        for rows in (ROWS, [*ROWS, TOTAL]):
            self.assertEqual(total_shares([cell for row in rows for cell in row], PRICE), 8_000_000)

    def test_does_not_trust_a_total_that_does_not_fit_the_price(self):
        self.assertIsNone(total_shares(["5,000,000", "3,000,000", "$1,000,000"], PRICE))
        self.assertIsNone(total_shares(["5,000,000", "3,000,000", "Total", "9,000,000", "$10,800,000"], PRICE))

    def test_two_equal_investors_are_added_up(self):
        self.assertEqual(total_shares(["5,000,000", "$6,000,000", "5,000,000", "$6,000,000"], PRICE), 10_000_000)

    def test_finds_one_investors_row(self):
        for in_table in (True, False):
            lines = list(document_lines(agreement([*ROWS, TOTAL], in_table)))
            self.assertEqual(find_row("Blue Harbor Fund II, L.P.", lines, PRICE).shares, 5_000_000)
            self.assertEqual(find_row("ALDER PARTNERS LLC", lines, PRICE).shares, 3_000_000)
            self.assertIsNone(find_row("Zephyr Capital, LLC", lines, PRICE))

    def test_accepts_any_investor_in_the_list_and_its_shares_or_the_round(self):
        for shares in (3_000_000, 8_000_000):
            self.assertEqual(compare(agreement(ROWS), "Alder Partners, LLC", shares), [])

    def test_reports_the_wrong_shares_without_a_one_click_fix(self):
        finding, = compare(agreement(ROWS), "Alder Partners, LLC", 4_000_000)
        self.assertEqual((finding.type, finding.found, finding.fix), ("share_count_mismatch", "3,000,000", None))
        self.assertIn("buys 3,000,000 shares of 8,000,000 in total", finding.message)

    def test_asks_when_the_round_total_is_unknown(self):
        finding, = compare(agreement(ROWS), "Alder Partners, LLC", 8_000_000, stated=None)
        self.assertEqual(finding.type, "unconfirmed_term")
        self.assertIn("this investor buys 3,000,000", finding.message)
        self.assertEqual(compare(agreement(ROWS), "Alder Partners, LLC", 3_000_000, stated=None), [])

    def test_accepts_an_investor_named_only_where_it_signs(self):
        document = agreement(ROWS)
        nothing = {name: Term(gap=NOT_FOUND) for name in TERMS}
        sheet, terms = (nothing | {"investor": Term(name, "s")} for name in ("5 Trivedi LLC", "5 TRIVEDI, LLC"))
        self.assertEqual([f.type for f in compare_terms(sheet, terms, document)], ["not_compared"])

    def test_an_investor_who_is_not_in_the_list(self):
        found = compare(agreement(ROWS), "Zephyr Capital, LLC", 8_000_000)
        self.assertEqual([f.type for f in found], ["unconfirmed_term"])
        self.assertIn("Zephyr Capital, LLC was not found in it", found[0].message)
        round_differs = compare(agreement(ROWS), "Zephyr Capital, LLC", 1_000_000)
        self.assertEqual([(f.type, f.fix) for f in round_differs][1:], [("share_count_mismatch", None)])
        similar = compare(agreement(ROWS), "Alder Partners, L.P.", 8_000_000)
        self.assertEqual([(f.type, f.found) for f in similar], [("party_name_mismatch", "Alder Partners, LLC")])


if __name__ == "__main__":
    unittest.main()
