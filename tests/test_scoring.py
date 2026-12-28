"""Check the scoring rules with small made-up answers."""
import unittest

from deallint.findings import Finding
from deallint.scoring import score


def finding(section, sentence="It pays.", kind="price_mismatch"):
    return Finding(kind, section, sentence, "", "", 0)


def error(*sections, kind="price_mismatch"):
    return {"type": kind, "locations": [{"section": section, "sentence": "It pays."} for section in sections]}


class ScoringTest(unittest.TestCase):
    def check(self, findings, errors, found, missed, false_alarms):
        result = score(findings, errors)
        self.assertEqual((len(result.found), len(result.missed), len(result.false_alarms)), (found, missed, false_alarms))

    def test_error_in_two_places_counts_once(self):
        self.check([finding("4.3"), finding("6.3")], [error("4.3", "6.3")], found=1, missed=0, false_alarms=0)

    def test_error_found_in_one_of_two_places_is_missed(self):
        self.check([finding("4.3")], [error("4.3", "6.3")], found=0, missed=1, false_alarms=0)

    def test_right_place_with_the_wrong_kind_of_error(self):
        self.check([finding("4.3", kind="total_math_error")], [error("4.3")], found=0, missed=1, false_alarms=1)

    def test_right_kind_in_the_wrong_sentence(self):
        self.check([finding("4.3", sentence="It paid.")], [error("4.3")], found=0, missed=1, false_alarms=1)

    def test_anything_in_a_contract_without_errors_is_a_false_alarm(self):
        self.check([finding("1.1")], [], found=0, missed=0, false_alarms=1)
        self.check([], [], found=0, missed=0, false_alarms=0)


if __name__ == "__main__":
    unittest.main()
