"""The shape of a deal term that was read from a document."""
from dataclasses import dataclass

# Why a term has no value.
NOT_FOUND = "not found"
BLANK_TERM = "blank"            # the document leaves a space for it, such as "[____]"
CONDITIONAL = "conditional"     # the closing happens when conditions are met, not on a date
UNCONFIRMED = "unconfirmed"     # there is an answer, but code could not confirm it


@dataclass
class Term:
    """A confirmed term, or the reason it could not be confirmed."""
    value: object = None    # a name, Decimal or date
    sentence: str = ""      # the real sentence in the document
    section: str = ""
    paragraph: int | None = None  # None for a line in a table
    problem: str = ""
    gap: str = UNCONFIRMED  # why there is no value; only matters when value is None
    words: str = ""         # the exact words of a blank
    on_signing: bool = False  # the closing is on the date of the agreement
