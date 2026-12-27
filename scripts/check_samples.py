"""Run every check, with the real model, and score the findings against the answer key.

Usage: python scripts/check_samples.py [spa_1.docx ...]
"""
import json
import sys
import time
from pathlib import Path

from docx import Document

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from deallint.checks import check_agreement  # noqa: E402
from deallint.extraction import extract_terms  # noqa: E402

SAMPLES = ROOT / "samples"


def main():
    answers = json.loads((SAMPLES / "answers.json").read_text(encoding="utf-8"))
    sheet_terms = extract_terms(Document(SAMPLES / "term_sheet.docx"))
    caught = planted = false_alarms = 0

    for name in sys.argv[1:] or answers:
        start = time.time()
        findings = check_agreement(Document(SAMPLES / name), sheet_terms)
        print(f"{name} ({time.time() - start:.0f}s)")
        for finding in findings:
            print(f"  [{finding.section}] {finding.type}: {finding.message}")

        found = {(f.type, f.section, f.sentence) for f in findings}
        expected = set()
        for error in answers[name]:
            places = {(error["type"], place["section"], place["sentence"]) for place in error["locations"]}
            expected |= places
            planted += 1
            if places <= found:  # an error counts only if every place is found
                caught += 1
            else:
                print(f"  MISSED {error['type']}")
        false_alarms += len(found - expected)

    print(f"{caught} of {planted} planted errors found, {false_alarms} false alarms")
    return 0 if caught == planted and not false_alarms else 1


if __name__ == "__main__":
    sys.exit(main())
