"""Check an agreement against its term sheet and save a copy with Word comments.

Usage: python -m deallint agreement.docx term_sheet.docx
"""
import argparse
import sys
from pathlib import Path

from docx import Document

from deallint.checks import check_agreement
from deallint.comments import add_comments
from deallint.extraction import extract_terms
from deallint.model import ModelError


def main():
    parser = argparse.ArgumentParser(prog="deallint", description="Check an agreement against its term sheet.")
    parser.add_argument("agreement", type=Path)
    parser.add_argument("term_sheet", type=Path)
    parser.add_argument("--output", type=Path, default=Path("output"), help="folder for the commented copy")
    args = parser.parse_args()

    agreement = Document(args.agreement)
    try:
        findings = check_agreement(agreement, extract_terms(Document(args.term_sheet)))
    except (ModelError, ValueError) as error:
        print(f"Could not check the agreement: {error}", file=sys.stderr)
        return 1

    add_comments(agreement, findings)
    args.output.mkdir(parents=True, exist_ok=True)
    path = args.output / f"{args.agreement.stem}_checked.docx"  # never the original's name
    agreement.save(path)

    for finding in findings:
        print(f"[{finding.section or '-'}] {finding.message}")
    print(f"{len(findings)} comments saved in {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
