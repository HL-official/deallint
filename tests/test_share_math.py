"""Check the share math results against the sample answer key."""
import json
import unittest
from pathlib import Path

from docx import Document

from deallint.share_math import check_sentence, check_share_math

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
ANSWERS = json.loads((SAMPLES / "answers.json").read_text(encoding="utf-8"))


class ShareMathTest(unittest.TestCase):
    def test_matches_answer_key(self):
        for name, errors in ANSWERS.items():
            with self.subTest(name):
                expected = [
                    (place["section"], place["sentence"], error["found"])
                    for error in errors if error["type"] == "total_math_error"
                    for place in error["locations"]
                ]
                found = check_share_math(Document(SAMPLES / name))
                self.assertEqual([(f.section, f.sentence, f.found) for f in found], expected)

    def test_shows_the_correct_total(self):
        _, message, fix = check_sentence("It buys 10,000,000 Shares at $1.20 per Share for $11,000,000.")
        self.assertEqual(message, "10,000,000 shares at $1.20 is $12,000,000, not $11,000,000.")
        self.assertEqual(fix, "$12,000,000")

    def test_accepts_correct_totals(self):
        for sentence in (
            "It pays $12,000,000 for 10,000,000 shares at $1.20 per share.",
            "It buys 10 million shares at $1.20 a share, or $12 million.",
            "It buys 3,333,333 shares at $1.5001 per share for $5,000,332.83.",  # rounded to the cent
        ):
            with self.subTest(sentence):
                self.assertIsNone(check_sentence(sentence))

    def test_catches_small_errors(self):
        self.assertIsNotNone(check_sentence("It buys 3,333,333 shares at $1.5001 per share for $5,000,332.38."))
        self.assertIsNotNone(check_sentence("It buys 10 million shares at $1.20 a share, or $11 million."))

    def test_ignores_par_value(self):
        self.assertIsNone(check_sentence("It pays $500 for 100 shares, par value $0.0001 per share."))
        self.assertIsNotNone(check_sentence("It buys 100 shares, par value $0.0001 per share, at $2.00 per share for $300."))

    def test_does_not_guess_which_numbers_belong_together(self):
        self.assertIsNone(check_sentence("It buys 100 shares at $1 per share for $100 and 50 shares at $2 per share for $90."))


if __name__ == "__main__":
    unittest.main()
