"""The errors planted in the held-out contracts, which measure DealLint's score.

They use the same contract text as the samples. The checks were written before
these errors, and some errors are of a kind that no check looks for.
"""
from spa_text import CLEAN


def error(kind, expected, found, *replacements, found_in=None):
    """Describe one error. Each replacement is (sentence name, right words, wrong words)."""
    swaps = {}
    for name, right, wrong in replacements:
        assert CLEAN[name].count(right) == 1, f"{right!r} should appear once in {name}"
        swaps[name] = CLEAN[name].replace(right, wrong)
    planted = {"type": kind, "expected": expected, "found": found, "swaps": swaps}
    return {**planted, "found_in": found_in} if found_in else planted


def missing_definition(term, name, used_in):
    """Delete a definition. The error shows in every sentence that uses the term."""
    return {
        "type": "undefined_term",
        "expected": f'A definition of "{term}"',
        "found": "Used but never defined",
        "swaps": {name: ""},
        "found_in": used_in,
    }


ERRORS = {
    "spa_3.docx": [
        error("share_count_mismatch", "10,000,000 shares (term sheet)", "12,000,000 shares",
              ("shares_definition", "10,000,000", "12,000,000")),
        error("party_name_mismatch", "Lantern Robotics, Inc.", "Lantern Robotics Holdings, Inc.",
              ("company_notices", "Lantern Robotics, Inc.", "Lantern Robotics Holdings, Inc.")),
        error("broken_cross_reference", "Section 2.4", "Section 2.7, which does not exist",
              ("deliveries_reference", "2.4", "2.7")),
    ],
    "spa_4.docx": [
        error("price_mismatch", "$1.20 per share (term sheet)", "$1.15 per Share, with a total that matches it",
              ("total", "$1.20 per Share, for a total of $12,000,000", "$1.15 per Share, for a total of $11,500,000")),
        missing_definition("Confidential Information", "confidential_definition",
                           ["purchaser_confidentiality", "confidentiality_exceptions"]),
        error("wrong_cross_reference", "Section 4.5, the transfer restrictions", "Section 4.4, which exists but is unrelated",
              ("assignment", "4.5", "4.4")),
    ],
    "spa_5.docx": [
        error("closing_date_mismatch", "On or before March 31, 2027 (term sheet)", "April 15, 2027, in a second place",
              ("outside_date_termination", "by the Outside Date", "on or before April 15, 2027")),
        error("number_words_mismatch", "one hundred twenty (120)", "one hundred twenty (210)",
              ("financial_reports", "(120)", "(210)")),
        error("inconsistent_party_term", "Purchaser", "Buyer",
              ("amendment", "the Purchaser", "the Buyer")),
    ],
    "spa_6.docx": [
        error("board_seat_mismatch", "One board seat (term sheet)", "Three individuals",
              ("board_seat", "one individual", "three individuals")),
        error("total_math_error", "$12,000,000 (10,000,000 x $1.20)", "$1,200,000",
              ("total", "$12,000,000", "$1,200,000")),
        missing_definition("Lien", "lien_definition", ["valid_issuance", "no_conflict"]),
    ],
    "spa_7.docx": [
        error("party_name_mismatch", "Northfield Ventures Fund I, L.P.", "Northfield Venture Fund I, L.P.",
              ("parties", "Northfield Ventures", "Northfield Venture")),
        error("number_words_mismatch", "eighteen (18)", "eighteen (16)",
              ("survival", "(18)", "(16)")),
        error("broken_cross_reference", "Section 8", "Section 9, which does not exist",
              ("termination_effect", "Section 8", "Section 9")),
    ],
    "spa_8.docx": [
        error("price_mismatch", "$1.20 per share (term sheet)", "$1.02 per Share",
              ("price", "$1.20", "$1.02")),
        error("inconsistent_party_term", "Company", "Seller",
              ("no_conflict", "by the Company do not", "by the Seller do not")),
        error("wrong_party", "The Purchaser pays the Company", "The Company pays the Purchaser",
              ("price_delivery", "the Purchaser shall deliver to the Company", "the Company shall deliver to the Purchaser")),
    ],
    "spa_9.docx": [
        error("closing_date_mismatch", "On or before March 31, 2027 (term sheet)", "March 31, 2028",
              ("closing", "2027", "2028")),
        error("undefined_term", 'A definition of "Registration Rights Agreement"', "Used but never defined",
              ("legend_removal", "under the Securities Act", "under the Securities Act or the Registration Rights Agreement")),
        error("number_words_mismatch", "twenty-five percent (25%)", "twenty-five percent (20%)",
              ("board_rights_end", "(25%)", "(20%)")),
    ],
    "spa_10.docx": [],  # no errors, so anything DealLint reports here is a false alarm
}

# Correct sentences that look a little like errors.
HARMLESS = {
    "spa_10.docx": {
        "conduct": CLEAN["conduct"].replace("pay any dividend", "pay any dividend above $0.01 per share"),
        "accredited": (
            "The Purchaser is an accredited investor under Rule 501(a), and the sale of the Shares is exempt from "
            "registration under Section 4(a)(2) of the Securities Act."
        ),
        "confidentiality_exceptions": CLEAN["confidentiality_exceptions"].replace(
            "to its partners,", "to its manager, Northfield Ventures Management, LLC, and to its partners,"
        ),
    },
}
