"""Read the deal terms from a document with the model, then check its answers."""
import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from difflib import SequenceMatcher

from deallint.model import ask_model
from deallint.number_words import NUMBER_WORDS, words_to_number
from deallint.share_math import MONEY, NUMBER, amount
from deallint.text import document_lines, sentences

# Each term: (kind of value, what to tell the model)
TERMS = {
    "company": ("name", "full legal name of the company selling its shares"),
    "investor": ("name", "full legal name of the party buying the shares"),
    "price_per_share": ("money", "price of one share in dollars, not the par value"),
    "number_of_shares": ("count", "number of shares being bought"),
    "closing_date": ("date", "latest date for the closing"),
    "board_seats": ("count", "how many board members the buyer may designate, as a number"),
}

PROMPT = """Read this deal document and find the terms listed below.
For each term, copy the one sentence or line that states its value, word for word. Then give the value.
The sentence you copy must contain the value.
If the document does not state a term, use an empty string for both.

TERMS:
{terms}

DOCUMENT:
{document}
"""

_ANSWER = {
    "type": "object",
    "properties": {"sentence": {"type": "string"}, "value": {"type": "string"}},
    "required": ["sentence", "value"],
}
SCHEMA = {"type": "object", "properties": {name: _ANSWER for name in TERMS}, "required": list(TERMS)}

COUNT = re.compile(rf"(?<![$\d.,])({NUMBER})(?:\s+(thousand|million|billion))?", re.IGNORECASE)
DATE = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+(\d{1,2}),\s+(\d{4})\b"
)
MIN_MATCH = 0.6  # how much of the model's copied sentence must match the real one


@dataclass
class Term:
    """A confirmed term, or the reason it could not be confirmed."""
    value: object = None    # a name, Decimal or date
    sentence: str = ""      # the real sentence in the document
    section: str = ""
    paragraph: int | None = None  # None for a line in a table
    problem: str = ""


def extract_terms(document, ask=ask_model):
    """Return {term name: Term} for every term in TERMS."""
    lines = list(document_lines(document))
    prompt = PROMPT.format(
        terms="\n".join(f"- {name}: {meaning}" for name, (_, meaning) in TERMS.items()),
        document="\n".join(text for _, _, text in lines),
    )
    answers = ask(prompt, SCHEMA)
    places = [
        (sentence, section, paragraph)
        for paragraph, section, text in lines
        for sentence in sentences(text)
    ]
    return {name: _confirm(kind, answers.get(name, {}), places) for name, (kind, _) in TERMS.items()}


def _confirm(kind, answer, places):
    """Accept the model's answer only if a sentence in the document contains it."""
    stated = answer.get("value", "").strip()
    if not stated:
        return Term(problem="The model did not find this term.")
    values = _read_values(kind, stated)
    if not values:
        return Term(problem=f"The model's answer \u201c{stated}\u201d could not be read.")
    value = values[0]

    containing = [place for place in places if _contains(kind, value, place[0])]
    copied = answer.get("sentence", "")
    best = max(containing, key=lambda place: _similarity(copied, place[0]), default=None)
    if best and (_similarity(copied, best[0]) >= MIN_MATCH or len(containing) == 1):
        sentence, section, paragraph = best
        return Term(value, sentence, section, paragraph)
    return Term(problem=f"The model's answer \u201c{stated}\u201d could not be confirmed in the document.")


def _read_values(kind, text):
    """Return every value of this kind that appears in the text."""
    if kind == "name":
        return [text]
    if kind == "money":
        return [amount(match)[0] for match in MONEY.finditer(text)] or _read_values("count", text)
    if kind == "date":
        return read_dates(text)
    numbers = [amount(match)[0] for match in COUNT.finditer(text)]
    words = [words_to_number(match.group()) for match in NUMBER_WORDS.finditer(text)]
    return numbers + [Decimal(number) for number in words if number is not None]


def read_dates(text):
    return [datetime.strptime(" ".join(parts), "%B %d %Y").date() for parts in DATE.findall(text)]


def _contains(kind, value, sentence):
    if kind == "name":
        return _plain(value) in _plain(sentence)
    if kind == "money":  # in the document, a price must have a dollar sign
        return value in [amount(match)[0] for match in MONEY.finditer(sentence)]
    return value in _read_values(kind, sentence)


def _similarity(copied, sentence):
    """Return how much of the shorter text appears unbroken in the other, from 0 to 1."""
    copied, sentence = _plain(copied), _plain(sentence)
    if not copied or not sentence:
        return 0
    match = SequenceMatcher(None, copied, sentence, autojunk=False).find_longest_match()
    return match.size / min(len(copied), len(sentence))


def _plain(text):
    """Ignore capitals, quote marks and spacing when comparing text."""
    return " ".join(re.sub(r"[\u201c\u201d\"\u2018\u2019']", "", text).lower().split())
