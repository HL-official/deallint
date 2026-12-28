"""Compare the deal terms in an agreement with its term sheet."""
import re
from decimal import Decimal

from deallint.findings import Finding, Source, find_exact
from deallint.extraction import DATE, read_dates
from deallint.share_math import MONEY, PAR_VALUE, PER_SHARE, SHARES, amount
from deallint.text import document_lines, sentence_at, sentences

# Term name: (finding type, what to call it in a message)
LABELS = {
    "company": ("party_name_mismatch", "company name"),
    "investor": ("party_name_mismatch", "investor name"),
    "price_per_share": ("price_mismatch", "price per share"),
    "number_of_shares": ("share_count_mismatch", "number of shares"),
    "closing_date": ("closing_date_mismatch", "closing date"),
    "board_seats": ("board_seat_mismatch", "number of board seats"),
}

COMPANY_ENDING = r"(?:Incorporated|Inc|L\.?L\.?C|L\.?L\.?P|L\.?P|Corporation|Corp|Limited|Ltd)\b\.?"

# Clues in the words just before a match.
OTHER_AMOUNT = re.compile(r"\b(?:dividends?|distributions?|exercise\s+price)\b[^.;]{0,60}$", re.IGNORECASE)
OTHER_COMPANY = re.compile(  # "its manager, Northfield Ventures Management, LLC"
    r"\b(?:affiliates?|parent|subsidiary|manager|advis[eo]r|general\s+partner|management\s+company),?\s+$", re.IGNORECASE
)
SHARES_MEANS = re.compile(r"[\u201c\"]Shares[\u201d\"],?\s+means\b")
AT_PRICE = re.compile(r"\s+at\s+(?:a\s+(?:purchase\s+)?price\s+of\s+)?\$")
# The Closing "shall take place on or before", or "has not occurred by", the date that follows.
CLOSING_BY = re.compile(
    r"\bClosing[\u201d\")]*\s+(?:shall|will|must|has\s+not|does\s+not|is\s+not|is\s+to)\b[^.;]{0,250}"
    r"\b(?:on\s+or\s+before|no\s+later\s+than|not\s+later\s+than|by|before|prior\s+to)\s+$"
)


def compare_terms(sheet_terms, agreement_terms, agreement):
    """Return a Finding for each term that differs from the term sheet or could not be checked."""
    lines = list(document_lines(agreement))
    findings = []
    for name in LABELS:
        expected, stated = sheet_terms[name], agreement_terms[name]
        if expected.value is None:
            findings.append(_unconfirmed(name, "term sheet", expected))
            continue

        # The model gives one answer, but an agreement can state the same term several times.
        mentions = []
        if name == "price_per_share":
            mentions = _every_price(lines)
        elif name in ("company", "investor"):
            mentions = _every_full_name(expected.value, lines)
        elif name == "number_of_shares":
            mentions = _every_share_count(lines)
        elif name == "closing_date":
            mentions = _every_closing_date(lines)

        if stated.value is not None:
            place = (stated.value, _display(name, stated.value), stated.sentence, stated.section, stated.paragraph)
            if place[2:] not in [mention[2:] for mention in mentions]:
                mentions.append(place)
        elif not mentions:
            findings.append(_unconfirmed(name, "agreement", stated))

        for value, shown, sentence, section, paragraph in mentions:
            if not _same(value, expected.value):
                finding_type, label = LABELS[name]
                correct = _display(name, expected.value)
                message = f"The {label} here is {shown}, but the term sheet says {correct}"
                findings.append(Finding(
                    type=finding_type,
                    section=section,
                    sentence=sentence,
                    found=shown,
                    message=message.removesuffix(".") + ".",  # "L.P." already ends in a dot
                    paragraph=paragraph,
                    # If the agreement writes the value another way, such as "two" for 2,
                    # there are no exact words to replace, so a person has to edit it.
                    fix=correct if find_exact(shown, sentence) else None,
                    sources=[
                        Source("Agreement", sentence, shown),
                        Source("Term sheet", expected.sentence, correct),
                    ],
                ))
    return findings


def _every_price(lines):
    """Find each "$1.20 per share" in the agreement, except par value, dividends and exercise prices."""
    mentions = []
    for paragraph, section, text in lines:
        for money in MONEY.finditer(text):
            before = text[:money.start()]
            if PER_SHARE.match(text, money.end()) and not PAR_VALUE.search(before) and not OTHER_AMOUNT.search(before):
                value, _ = amount(money)
                sentence = sentence_at(text, money.start())
                mentions.append((value, _display("price_per_share", value), sentence, section, paragraph))
    return mentions


def _every_share_count(lines):
    """Find how many shares are sold, where "Shares" is defined and where the Shares are priced."""
    mentions = []
    for paragraph, section, text in lines:
        for sentence in sentences(text):
            for position, match in enumerate(SHARES.finditer(sentence)):
                defined = position == 0 and SHARES_MEANS.search(sentence[:match.start()])
                # A capital marks the shares in this deal: "10,000,000 Shares at $1.20".
                priced = match.group().endswith("Shares") and AT_PRICE.match(sentence, match.end())
                if defined or priced:
                    count, _ = amount(match)
                    mentions.append((count, _display("number_of_shares", count), sentence, section, paragraph))
    return mentions


def _every_closing_date(lines):
    """Find each date by which the Closing has to happen."""
    return [
        (value, _display("closing_date", value), sentence, section, paragraph)
        for paragraph, section, text in lines
        for sentence in sentences(text)
        for match in DATE.finditer(sentence)
        if CLOSING_BY.search(sentence[:match.start()])
        for value in read_dates(match.group())
    ]


def _every_full_name(name, lines):
    """Find each full name that starts with the same two words, such as "Northfield Ventures ... L.P."."""
    start = r",?\s+".join(re.escape(word.strip(",.")) for word in name.split()[:2])
    pattern = re.compile(rf"\b(?i:{start})(?:,?\s+[A-Z]\w*){{0,5}}?,?\s+(?i:{COMPANY_ENDING})")
    return [
        (match.group(), match.group(), sentence_at(text, match.start()), section, paragraph)
        for paragraph, section, text in lines
        for match in pattern.finditer(text)
        if not OTHER_COMPANY.search(text[:match.start()])
    ]


def _same(value, expected):
    if isinstance(expected, str):  # ignore capitals, commas and dots in names
        return re.sub(r"[\s,.]+", "", value).lower() == re.sub(r"[\s,.]+", "", expected).lower()
    return value == expected


def _display(name, value):
    """Write a value the way a reader expects to see it."""
    if name == "price_per_share":
        return f"${value:,f}" if value.as_tuple().exponent < -2 else f"${value.quantize(Decimal('0.01')):,f}"
    if name == "closing_date":
        return f"{value:%B} {value.day}, {value.year}"
    return value if isinstance(value, str) else f"{value.normalize():,f}"


def _unconfirmed(name, document, term):
    return Finding(
        type="unconfirmed_term",
        section="",
        sentence="",
        found="",
        message=f"Please check the {LABELS[name][1]} in the {document} yourself. {term.problem}",
        paragraph=None,
    )
