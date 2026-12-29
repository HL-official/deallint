"""Run DealLint on real agreements and print what it finds next to the correct answers.

Each agreement is checked three times: with a correct term sheet, with a term sheet that has
wrong terms, and with errors planted in the agreement. The agreements are not in this repository.
Download them from the links in docs/scores/real_contracts_answers.json and save them as Word files.

Usage: python scripts/check_real_contracts.py folder/ [name ...] [--answers file.json] [--dry-run]
"""
import argparse
import json
import sys
from pathlib import Path

from docx import Document

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from deallint.checks import check_rules, check_terms  # noqa: E402
from deallint.extraction import extract_terms  # noqa: E402
from deallint.service import ask_once  # noqa: E402

ANSWERS = ROOT / "docs" / "scores" / "real_contracts_answers.json"
LABELS = {
    "company": "Company", "investor": "Investor", "price_per_share": "Price per share",
    "number_of_shares": "Number of shares", "closing_date": "Closing date", "board_seats": "Board seats for the Investor",
}


def make_term_sheet(values):
    document = Document()
    document.add_paragraph("TERM SHEET")
    for name, value in values.items():
        document.add_paragraph(f"{LABELS[name]}: {value}")
    return document


def plain(text):
    return text.replace("\u00a0", " ")  # Word's non-breaking space


def plant(document, errors):
    """Make each edit once. An edit with no new text removes the whole paragraph."""
    for error in errors:
        places = [p for p in document.paragraphs if error["old"] in plain(p.text)]
        if len(places) != 1:
            raise ValueError(f"{error['old']!r} is in {len(places)} paragraphs")
        paragraph = places[0]
        if error["new"] is None:
            paragraph._p.getparent().remove(paragraph._p)
            continue
        text = plain(paragraph.text).replace(error["old"], error["new"], 1)
        paragraph.runs[0].text = text
        for run in paragraph.runs[1:]:
            run.text = ""
    return document


def show(findings):
    for finding in findings:
        print(f"    [{finding.section or '-'}] {finding.type}: {finding.message}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--answers", type=Path, default=ANSWERS)
    parser.add_argument("--dry-run", action="store_true", help="only check that the errors can be planted")
    args = parser.parse_args()
    answers = json.loads(args.answers.read_text(encoding="utf-8"))

    for name in args.names or [key for key in answers if key != "about"]:
        answer = answers[name]
        path = args.folder / f"{name}.docx"
        planted = plant(Document(path), answer["planted"])
        if args.dry_run:
            print(f"{name}: {len(answer['planted'])} errors planted")
            continue
        correct = {term: details["value"] for term, details in answer["terms"].items()}
        versions = [
            ("correct term sheet", Document(path), correct),
            ("wrong term sheet", Document(path), correct | answer["wrong_term_sheet"]),
            ("errors planted in the agreement", planted, correct),
        ]
        print(f"\n===== {answer['name']}")
        rules_before = []
        for version, agreement, values in versions:
            findings, results = check_terms(agreement, extract_terms(make_term_sheet(values), ask_once), ask_once)
            print(f"\n  --- {version}")
            for result in results:
                print(f"    {result.name:17}{result.status:10} term sheet: {result.term_sheet} | agreement: {result.agreement}")
            show(findings)
            if version == "wrong term sheet":
                for term, value in answer["wrong_term_sheet"].items():
                    status = next(result.status for result in results if result.name == term)
                    print(f"    {'CAUGHT' if status == 'differs' else 'NOT CAUGHT, status ' + status}: {term} {value}")
                continue
            rules = check_rules(agreement)
            new = [f for f in rules if (f.type, f.section, f.message) not in rules_before]
            rules_before = [(f.type, f.section, f.message) for f in rules]
            print(f"    drafting issues{' that were not there before' if version.startswith('errors') else ''}: {len(new)}")
            show(new)
            if version.startswith("errors"):
                for error in answer["planted"]:
                    hits = [f for f in findings + new if error["finds"] in f"{f.found} {f.message}"]
                    print(f"    {'CAUGHT' if hits else 'NOT CAUGHT'}: {error['error']}, {error['finds']}")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
