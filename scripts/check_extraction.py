"""Run the real model on the sample documents and compare its answers with the known terms.

Usage: python scripts/check_extraction.py [document name ...]
"""
import sys
import time
from datetime import date
from decimal import Decimal
from pathlib import Path

from docx import Document

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from deallint.extraction import extract_terms  # noqa: E402

DEAL = {
    "company": "Lantern Robotics, Inc.",
    "investor": "Northfield Ventures Fund I, L.P.",
    "price_per_share": Decimal("1.20"),
    "number_of_shares": Decimal(10_000_000),
    "closing_date": date(2027, 3, 31),
    "board_seats": Decimal(1),
}
EXPECTED = {
    "term_sheet": DEAL,
    "spa_1": {**DEAL, "price_per_share": Decimal("1.25"), "closing_date": date(2027, 4, 30)},
    "spa_2": {**DEAL, "board_seats": Decimal(2)},
}


def main():
    correct = total = 0
    for name in sys.argv[1:] or EXPECTED:
        start = time.time()
        terms = extract_terms(Document(ROOT / "samples" / f"{name}.docx"))
        print(f"{name} ({time.time() - start:.0f}s)")
        for term, expected in EXPECTED[name].items():
            found = terms[term]
            right = found.value == expected
            correct, total = correct + right, total + 1
            print(f"  {'ok  ' if right else 'MISS'} {term}: {found.value or found.problem} [{found.section}]")
    print(f"{correct} of {total} correct")
    return 0 if correct == total else 1


if __name__ == "__main__":
    sys.exit(main())
