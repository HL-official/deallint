"""Run every check, with the real model, and score the findings against the answer key.

Usage: python scripts/check_samples.py [--held-out] [spa_1.docx ...]

--held-out scores the contracts in samples/held_out/ instead of the two samples.
"""
import argparse
import json
import sys
import time
from pathlib import Path

from docx import Document

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from deallint.checks import check_agreement  # noqa: E402
from deallint.extraction import extract_terms  # noqa: E402
from deallint.scoring import score  # noqa: E402

SAMPLES = ROOT / "samples"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--held-out", action="store_true", help="score the held-out contracts")
    parser.add_argument("names", nargs="*", help="only these contracts")
    args = parser.parse_args()

    folder = SAMPLES / "held_out" if args.held_out else SAMPLES
    answers = json.loads((folder / "answers.json").read_text(encoding="utf-8"))
    sheet_terms = extract_terms(Document(SAMPLES / "term_sheet.docx"))
    caught = planted = false_alarms = 0

    for name in args.names or answers:
        start = time.time()
        findings = check_agreement(Document(folder / name), sheet_terms)
        result = score(findings, answers[name])
        print(f"{name} ({time.time() - start:.0f}s)")
        for finding in findings:
            mark = "  FALSE ALARM" if finding in result.false_alarms else ""
            print(f"  [{finding.section}] {finding.type}: {finding.message}{mark}")
        for error in result.missed:
            sections = ", ".join(place["section"] for place in error["locations"])
            print(f"  MISSED [{sections}] {error['type']}: {error['found']}")
        caught += len(result.found)
        planted += len(answers[name])
        false_alarms += len(result.false_alarms)

    print(f"{caught} of {planted} planted errors found, {false_alarms} false alarms")
    return 0 if caught == planted and not false_alarms else 1


if __name__ == "__main__":
    sys.exit(main())
