"""The shape of an issue that DealLint reports, shared by every check."""
import re
from dataclasses import dataclass, field


@dataclass
class Source:
    """A quote that shows where a correction comes from."""
    label: str      # "Agreement", "Term sheet" or "Definition"
    sentence: str
    words: str      # the part of the sentence that matters


@dataclass
class Finding:
    type: str       # same names as in samples/answers.json
    section: str    # where the issue is, such as "6.5"
    sentence: str   # the sentence that contains it
    found: str      # the exact words with the problem
    message: str    # explanation for the reader
    paragraph: int | None  # position in document.paragraphs, or None if it has no place there
    fix: str | None = None  # words that can replace `found`, or None if a person has to decide
    sources: list[Source] = field(default_factory=list)
    term: str = ""  # the deal term it is about, such as "closing_date", or "" for a drafting issue


def find_exact(words, sentence):
    """Return the match for these exact words, or None.

    "2" must not match inside "25%", and "$1.2" must not match inside "$1.25".
    """
    return re.search(rf"(?<![\w.,]){re.escape(words)}(?![\w]|[.,]\d)", sentence)
