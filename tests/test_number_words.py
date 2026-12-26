"""Check the words and figures results against the sample answer key."""
import json
import unittest
from pathlib import Path

from docx import Document

from deallint.number_words import check_number_words, find_mismatches, words_to_number

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
ANSWERS = json.loads((SAMPLES / "answers.json").read_text(encoding="utf-8"))


class NumberWordsTest(unittest.TestCase):
    def test_matches_answer_key(self):
        for name, errors in ANSWERS.items():
            with self.subTest(name):
                expected = [
                    (place["section"], place["sentence"])
                    for error in errors if error["type"] == "number_words_mismatch"
                    for place in error["locations"]
                ]
                found = check_number_words(Document(SAMPLES / name))
                self.assertEqual([(f.section, f.sentence) for f in found], expected)

    def test_turns_words_into_numbers(self):
        for words, number in {
            "zero": 0,
            "Thirty": 30,
            "twenty-five": 25,
            "one hundred twenty": 120,
            "one hundred and twenty": 120,
            "twelve million": 12_000_000,
            "two million three hundred forty-five thousand six hundred seventy-eight": 2_345_678,
        }.items():
            with self.subTest(words):
                self.assertEqual(words_to_number(words), number)

    def test_rejects_words_that_are_not_one_number(self):
        for words in ("thirty forty", "five six", "twenty and thirty", "one hundred and two hundred", "one thousand two million"):
            with self.subTest(words):
                self.assertIsNone(words_to_number(words))

    def test_accepts_matching_pairs(self):
        for text in (
            "within thirty (30) days",
            "twenty-five percent (25%) of the Shares",
            "Twelve Million Dollars ($12,000,000)",
            "twelve million and 50/100 dollars ($12,000,000.50)",
            "sixty days (60 days)",
            "two point five percent (2.5%)",
            "between one hundred and two hundred (200)",
        ):
            with self.subTest(text):
                self.assertEqual(find_mismatches(text), [])

    def test_reports_mismatches(self):
        found, message, _ = find_mismatches("cure it within thirty (45) days")[0]
        self.assertEqual(found, "thirty (45)")
        self.assertEqual(
            message, "The words say \u201cthirty\u201d but the figures say 45. Check which one is right."
        )
        for text in ("twenty percent (25%)", "Twelve Million Dollars ($11,000,000)", "ninety days (60 days)"):
            with self.subTest(text):
                self.assertEqual(len(find_mismatches(text)), 1)


if __name__ == "__main__":
    unittest.main()
