"""Read the deal terms from a document with the model, then check its answers."""
import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from difflib import SequenceMatcher

from deallint.model import CHARS_PER_TOKEN, CONTEXT, REPLY_TOKENS, ask_model
from deallint.number_words import NUMBER_WORDS, words_to_number
from deallint.share_math import MONEY, NUMBER, PER_SHARE, amount
from deallint.text import SCHEDULE, document_lines, sentences
from deallint.words import ROLES

# Each term: (kind of value, what to tell the model)
TERMS = {
    "company": ("name", "full legal name of the company selling its shares"),
    "investor": ("name", "full legal name of the party buying the shares"),
    "price_per_share": ("money", "price of one share in dollars, not the total price or the par value"),
    "number_of_shares": ("count", "number of shares being bought in this deal, not the shares authorized, reserved or outstanding"),
    "closing_date": ("date", "latest date for the closing"),
    "board_seats": ("count", "how many board members the buyer may designate, as a number, not the size of the whole board"),
}

PROMPT = """Read this {what} and find the terms listed below.
For each term, copy the one sentence or line that states its value, word for word. Then give the value.
The sentence you copy must contain the value.
If the document does not state a term, use an empty string for both.

TERMS:
{terms}

DOCUMENT:
{document}
"""

# How much of a document goes into one request. The rest of the space is for the instructions.
PART_CHARS = (CONTEXT - REPLY_TOKENS) * CHARS_PER_TOKEN - 4_000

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
# A value can be in the document and still be about something else. These catch the usual mix-ups.
PER_SHARE_BEFORE = re.compile(r"per\s+share\b[^$]{0,30}$", re.IGNORECASE)  # "Price per share: $1.20"
OTHER_SHARES = re.compile(r"\b(?:authorized|outstanding|reserved)\b", re.IGNORECASE)
WHOLE_BOARD = re.compile(
    r"\bsize\s+of\s+the\b[^.]{0,40}\bboard\b|\bboard\b[^.]{0,60}\b(?:consists?|comprised|composed)\s+of\b", re.IGNORECASE
)
PARTY_LABELS = {word.lower() for role in ROLES for word in role} | {"investors", "purchasers", "buyers", "sellers"}
MAX_NAME_WORDS = 12

SHARE_CELL = re.compile(rf"({NUMBER})(?:\s+(thousand|million|billion))?(?:\s+shares\b.*)?", re.IGNORECASE)
DOLLAR_CELL = re.compile(r"\d[\d,]*\.\d\d")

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
    """Return {term name: Term} for every term in TERMS.

    A long document is read in parts. Then the model reads all the paragraphs that held
    an answer together, so that it can compare them.
    """
    lines = list(document_lines(document))
    parts = split_into_parts(lines)
    if len(parts) == 1:
        terms = _read(lines, ask)
    else:
        terms = _combine(lines, [_read(part, ask, "part of a deal document") for part in parts], ask)
    if terms["number_of_shares"].section == SCHEDULE:
        terms["number_of_shares"] = _total_shares(terms["number_of_shares"], terms["price_per_share"].value, lines)
    return terms


def _total_shares(term, price, lines):
    """Return the number of shares in the whole deal, when the schedule of purchasers lists several.

    The schedule can have a row for each investor or a column for each kind of share. A total is
    only used if, at the price per share, it comes to the largest dollar amount in the schedule.
    """
    cells = [cell.strip() for _, section, text in lines if section == SCHEDULE for cell in text.split(": ")]
    counts = [
        amount(match)[0] for cell in cells
        if (match := SHARE_CELL.fullmatch(cell)) and not DOLLAR_CELL.fullmatch(cell)
    ]
    if len(set(counts) | {term.value}) == 1:
        return term
    paid = max((amount(money)[0] for cell in cells for money in MONEY.finditer(cell)), default=None)
    # The dollar sign can be in a cell of its own, so "100,000,000.00" is also an amount.
    paid = max([paid or Decimal(0)] + [Decimal(cell.replace(",", "")) for cell in cells if DOLLAR_CELL.fullmatch(cell)])
    if price and paid:
        for total in [*counts, sum(counts)]:
            if total * price == paid:
                return Term(total, term.sentence, term.section, term.paragraph)
    return Term(problem="The schedule of purchasers lists several numbers of shares, and their total could not be confirmed.")


def split_into_parts(lines, limit=PART_CHARS):
    """Split the lines into parts that the model can read at once, without cutting a paragraph."""
    parts, size = [[]], 0
    for line in lines:
        length = len(line[2]) + 1
        if parts[-1] and size + length > limit:
            parts.append([])
            size = 0
        parts[-1].append(line)
        size += length
    return parts


def _combine(lines, readings, ask):
    """Turn the answers from each part into one answer for each term."""
    candidates = {name: [r[name] for r in readings if r[name].value is not None] for name in TERMS}
    places = {(term.paragraph, term.section) for terms in candidates.values() for term in terms}
    sentences_found = [term.sentence for terms in candidates.values() for term in terms]
    kept = [
        line for line in lines
        if (line[0], line[1]) in places and any(sentence in line[2] for sentence in sentences_found)
    ]
    final = _read(kept, ask) if kept else {name: Term() for name in TERMS}

    result = {}
    for name in TERMS:
        values = list(dict.fromkeys(term.value for term in candidates[name]))
        if final[name].value is not None:
            result[name] = final[name]
        elif len(values) == 1:
            result[name] = candidates[name][0]
        elif values:
            result[name] = Term(problem="The document seems to state more than one value.")
        else:
            result[name] = readings[0][name] if len({r[name].problem for r in readings}) == 1 else next(
                r[name] for r in readings if "did not find" not in r[name].problem
            )
    return result


def _read(lines, ask, what="deal document"):
    """Ask the model for every term in these lines, and confirm each answer."""
    prompt = PROMPT.format(
        what=what,
        terms="\n".join(f"- {name}: {meaning}" for name, (_, meaning) in TERMS.items()),
        document="\n".join(text for _, _, text in lines),
    )
    answers = ask(prompt, SCHEMA)
    places = [
        (sentence, section, paragraph)
        for paragraph, section, text in lines
        for sentence in sentences(text)
    ]
    return {name: _confirm(name, answers.get(name, {}), places) for name in TERMS}


def _confirm(name, answer, places):
    """Accept the model's answer only if a sentence in the document contains it, about the right thing."""
    kind = TERMS[name][0]
    stated = answer.get("value", "").strip()
    if not stated:
        return Term(problem="The model did not find this term.")
    values = _read_values(kind, stated)
    if kind == "name" and not _is_full_name(stated):
        return Term(problem="The model did not find this term.")
    if not values:
        return Term(problem=f"The model's answer \u201c{stated}\u201d could not be read.")
    value = values[0]

    containing = [place for place in places if _contains(kind, value, place[0]) and _is_about(name, value, place[0])]
    copied = answer.get("sentence", "")
    best = max(containing, key=lambda place: _similarity(copied, place[0]), default=None)
    if best and (_similarity(copied, best[0]) >= MIN_MATCH or len(containing) == 1):
        sentence, section, paragraph = best
        return Term(value, sentence, section, paragraph)
    return Term(problem=f"The model's answer \u201c{stated}\u201d could not be confirmed in the document.")


def _is_full_name(text):
    """False for "the Purchaser", or for a whole sentence given as a name."""
    words = re.sub(r"^the\s+", "", text.strip(), flags=re.IGNORECASE).split()
    return 0 < len(words) <= MAX_NAME_WORDS and words[0][0].isupper() and " ".join(words).lower() not in PARTY_LABELS


def _is_about(name, value, sentence):
    """True if the sentence gives this value for this term, not for something close to it."""
    if name == "price_per_share":
        return any(
            PER_SHARE.match(sentence, money.end()) or PER_SHARE_BEFORE.search(sentence[:money.start()])
            for money in MONEY.finditer(sentence) if amount(money)[0] == value
        )
    if name == "number_of_shares":
        return not OTHER_SHARES.search(sentence)
    if name == "board_seats":
        return not WHOLE_BOARD.search(sentence)
    return True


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
