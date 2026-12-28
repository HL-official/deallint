"""Run every check on an agreement."""
from deallint.comparison import compare_terms
from deallint.cross_references import check_cross_references
from deallint.defined_terms import check_undefined_terms
from deallint.extraction import extract_terms
from deallint.findings import Finding
from deallint.model import ask_model
from deallint.number_words import check_number_words
from deallint.party_terms import check_party_terms
from deallint.share_math import check_share_math

RULE_CHECKS = [
    check_cross_references,
    check_undefined_terms,
    check_party_terms,
    check_share_math,
    check_number_words,
]


def check_agreement(agreement, sheet_terms, ask=ask_model):
    """Return every Finding, in document order.

    sheet_terms comes from extract_terms(term_sheet), so one term sheet can be
    read once and used for several drafts.
    """
    return _in_order(check_rules(agreement) + check_terms(agreement, sheet_terms, ask))


def check_rules(agreement):
    """Run the checks that need no model. They take less than a second."""
    findings = []
    for check in RULE_CHECKS:
        try:
            findings += check(agreement)
        except ValueError as problem:  # say so, and still run the other checks
            findings.append(Finding(
                type="unfinished_check", section="", sentence="", found="", message=str(problem), paragraph=None,
            ))
    return _in_order(findings)


def check_terms(agreement, sheet_terms, ask=ask_model):
    """Compare the agreement with the term sheet. The model reads the agreement first."""
    return _in_order(compare_terms(sheet_terms, extract_terms(agreement, ask), agreement))


def _in_order(findings):
    # Findings with no place in the document go last.
    return sorted(findings, key=lambda f: (f.paragraph is None, f.paragraph or 0))
