"""Find party words that do not match the names the agreement defines."""
import re

from deallint.defined_terms import QUOTED, find_definitions
from deallint.findings import Finding, Source, find_exact
from deallint.text import before_signatures, paragraphs_with_sections, sentence_at
from deallint.words import OPENING_WORDS, ROLES

PARTY_WORD = re.compile(rf"\b({'|'.join(sorted(set().union(*ROLES)))})s?\b")


def check_party_terms(document):
    """Return a Finding for each sentence that uses an undefined party word."""
    paragraphs = list(paragraphs_with_sections(document))
    definitions = find_definitions(text for _, _, text in paragraphs)
    if not any(role & definitions for role in ROLES):
        raise ValueError("No party definitions found, so party words cannot be checked.")

    findings = []
    for index, section, text in before_signatures(paragraphs):
        reported = set()
        for match in PARTY_WORD.finditer(text):
            word = match.group(1)
            sentence = sentence_at(text, match.start())
            if word in definitions or (word, sentence) in reported or _is_part_of_name(text, match):
                continue
            reported.add((word, sentence))
            defined_word = _defined_word(word, definitions)
            findings.append(Finding(
                type="inconsistent_party_term",
                section=section,
                sentence=sentence,
                found=word,
                message=_message(word, defined_word),
                paragraph=index,
                fix=defined_word if find_exact(word, sentence) else None,
                sources=_definition(defined_word, paragraphs),
            ))
    return findings


def _is_part_of_name(text, match):
    """True for "Investor" in "Investors' Rights Agreement" or "Accredited Investor"."""
    if re.match(r"(?:['\u2019]s?)?\s+[A-Z]", text[match.end():]):
        return True
    before = re.search(r"([A-Z][A-Za-z]*)\s+$", text[:match.start()])
    return before is not None and before.group(1) not in OPENING_WORDS


def _defined_word(word, definitions):
    """Return the agreement's word for the same party, but only when there is exactly one candidate."""
    candidates = [term for role in ROLES if word in role for term in role & definitions]
    return candidates[0] if len(candidates) == 1 else None


def _message(word, defined_word):
    message = f"\u201c{word}\u201d is not a defined party."
    if defined_word:
        message += f" This agreement uses \u201c{defined_word}\u201d."
    return message


def _definition(word, paragraphs):
    """Quote the sentence that defines the word."""
    for _, _, text in paragraphs:
        for match in QUOTED.finditer(text):
            if match.group(1) == word:
                return [Source("Definition", sentence_at(text, match.start()), word)]
    return []
