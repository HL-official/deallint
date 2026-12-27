"""The shape of an issue that DealLint reports, shared by every check."""
from dataclasses import dataclass


@dataclass
class Finding:
    type: str       # same names as in samples/answers.json
    section: str    # where the issue is, such as "6.5"
    sentence: str   # the sentence that contains it
    found: str      # the exact words with the problem
    message: str    # explanation for the reader
    paragraph: int | None  # position in document.paragraphs, or None if it has no place there
