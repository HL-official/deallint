"""Work out why a document gives no value for a deal term: a blank, a signing date or conditions."""
import re

from deallint.dates import DATE, read_dates
from deallint.terms import BLANK_TERM, CONDITIONAL, NOT_FOUND, Term
from deallint.text import sentences

# "[____]", "[●]", "$[●]", "____" or "●", and "[insert name]"
BLANK = re.compile(r"\[\s*\$?[\s_\u25cf\u2022]*[_\u25cf\u2022][\s_\u25cf\u2022]*\]|_{2,}|\u25cf|\[insert\b[^\]]*\]", re.IGNORECASE)
_BLANK = rf"(?P<blank>{BLANK.pattern})"
_NO_BLANK = rf"(?:(?!{BLANK.pattern})[^(\u201c]){{0,80}}"  # so that a party gets the blank right before its label

# Where each term's blank stands.
BLANK_PLACES = {
    "company": rf"{_BLANK}{_NO_BLANK}\(the\s+[\u201c\"]\s*(?:Company|Issuer)\b",
    "investor": rf"{_BLANK}{_NO_BLANK}\((?:the\s+|each,?\s+an?\s+)?[\u201c\"]\s*(?:Purchaser|Investor|Buyer)",
    "price_per_share": rf"\$\s?{_BLANK}\s*per\s+share\b|price\s+per\s+share:?\s*\$?\s?{_BLANK.replace('<blank>', '<blank_after>')}",
    "number_of_shares": rf"\b(?:sale|issuance)\b[^.;]{{0,60}}\baggregate\s+of\s+(?:up\s+to\s+)?{_BLANK}\s+shares\b|number\s+of\s+shares:\s*{_BLANK.replace('<blank>', '<blank_after>')}",
    "closing_date": rf"\bClosing(?:\s+date)?:?\s[^.;]{{0,120}}\b(?:on|before|by|than)\s+{_BLANK}",
}
BLANK_PLACES = {name: re.compile(pattern, re.IGNORECASE) for name, pattern in BLANK_PLACES.items()}
THE_AGREEMENT = re.compile(r"\(\s*th(?:is|e)\s+[\u201c\"]\s*Agreement")

CLOSES = re.compile(r"\b(?:Closing|purchase\s+and\s+sale)\b[^;]{0,300}?\b(?:take\s+place|occur|be\s+held)\b")
ON_SIGNING = re.compile(r"\bon\s+(?:the\s+date\s+(?:of\s+this\s+Agreement|hereof|first\s+(?:above\s+written|written\s+above)))\b")
CLOSING_DATE_MEANS = re.compile(r"[\u201c\"]\s*Closing\s+Date\s*[\u201d\"],?\s+(?:means|shall\s+mean)\b|\bClosing\b[^;]{0,200}\btake\s+place\b")
CONDITIONS = re.compile(r"\bconditions?\b[^;]{0,200}\b(?:satisf\w+|waive\w*|fulfill\w*|met)\b|\b(?:satisfaction|waiver)\b[^;]{0,80}\bconditions?\b", re.IGNORECASE)
MADE_AS_OF = re.compile(r"\b(?:made|dated|entered\s+into|effective)\b[^.;]{0,40}?\b(?:as\s+of|on)\s+(?:the\s+)?", re.IGNORECASE)


def explain_gap(name, term, lines):
    """Return a Term that says why there is no value, or one with the date the agreement was signed."""
    if name == "closing_date":
        found = _signing_date(lines) or _conditional_closing(lines)
        if found:
            return found
    pattern = BLANK_PLACES.get(name)
    if pattern and term.gap in (NOT_FOUND, BLANK_TERM):  # code knows better than the model which blank it is
        for paragraph, section, text in lines:
            for sentence in sentences(text):
                match = pattern.search(sentence)
                if match:
                    blank = next(words for words in match.groupdict().values() if words)
                    if name == "price_per_share":  # "$[__] per share", because the par value can be "$[__]" too
                        blank = match.group()
                    return Term(None, sentence, section, paragraph, gap=BLANK_TERM, words=blank)
    return term


def _signing_date(lines):
    """Use the agreement's own date when the closing is "on the date of this Agreement"."""
    for paragraph, section, text in lines:
        for sentence in sentences(text):
            if not (CLOSES.search(sentence) and ON_SIGNING.search(sentence)):
                continue
            for opening, opening_section, opening_text in lines:
                made = THE_AGREEMENT.search(opening_text) and MADE_AS_OF.search(opening_text)
                if not made:
                    continue
                after = opening_text[made.end():]
                date, blank = DATE.match(after), BLANK.match(after)
                if date and read_dates(date.group()):
                    return Term(read_dates(date.group())[0], sentence, section, paragraph, on_signing=True)
                if blank:
                    return Term(None, opening_text, opening_section, opening, gap=BLANK_TERM, words=blank.group())
    return None


def _conditional_closing(lines):
    """Find a closing that depends on conditions and has no date."""
    for paragraph, section, text in lines:
        for sentence in sentences(text):
            if CLOSING_DATE_MEANS.search(sentence) and CONDITIONS.search(sentence) and not DATE.search(sentence):
                return Term(None, sentence, section, paragraph, gap=CONDITIONAL)
    return None
