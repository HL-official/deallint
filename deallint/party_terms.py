"""Find party words that do not match the names the agreement defines."""
import re

from deallint.defined_terms import find_definitions
from deallint.findings import Finding
from deallint.text import paragraphs_with_sections, sentence_at

# Words that agreements use for the same side of the deal.
ROLES = [
    {"Purchaser", "Buyer", "Investor", "Acquirer", "Acquiror"},
    {"Company", "Issuer", "Corporation"},
    {"Seller", "Vendor"},
]
PARTY_WORD = re.compile(rf"\b({'|'.join(sorted(set().union(*ROLES)))})s?\b")

# Capitalized words that can come before a party word without being part of a name.
OPENING_WORDS = set(
    "A After All An And Any As At Before Both By Each Either Every For From If In Neither No Nor "
    "Of On Or Such That The This To Unless Until Upon When Where With".split()
)


def check_party_terms(document):
    """Return a Finding for each sentence that uses an undefined party word."""
    paragraphs = list(paragraphs_with_sections(document))
    definitions = find_definitions(text for _, _, text in paragraphs)
    if not any(role & definitions for role in ROLES):
        raise ValueError("No party definitions found, so party words cannot be checked.")

    findings = []
    for index, section, text in paragraphs:
        reported = set()
        for match in PARTY_WORD.finditer(text):
            word = match.group(1)
            sentence = sentence_at(text, match.start())
            if word in definitions or (word, sentence) in reported or _is_part_of_name(text, match):
                continue
            reported.add((word, sentence))
            findings.append(Finding(
                type="inconsistent_party_term",
                section=section,
                sentence=sentence,
                found=word,
                message=_message(word, definitions),
                paragraph=index,
            ))
    return findings


def _is_part_of_name(text, match):
    """True for "Investor" in "Investor Rights Agreement" or "Accredited Investor"."""
    if re.match(r"\s+[A-Z]", text[match.end():]):
        return True
    before = re.search(r"([A-Z][A-Za-z]*)\s+$", text[:match.start()])
    return before is not None and before.group(1) not in OPENING_WORDS


def _message(word, definitions):
    """Suggest the defined word, but only when there is exactly one candidate."""
    message = f"\u201c{word}\u201d is not a defined party."
    candidates = [term for role in ROLES if word in role for term in role & definitions]
    if len(candidates) == 1:
        message += f" This agreement uses \u201c{candidates[0]}\u201d."
    return message
