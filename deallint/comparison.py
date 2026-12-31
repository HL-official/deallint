"""Compare the deal terms in an agreement with its term sheet."""
import re
from dataclasses import dataclass
from decimal import Decimal

from deallint.findings import Finding, Source, find_exact
from deallint.dates import DATE, read_dates
from deallint.numbering import SIGNING
from deallint.schedule import find_row, has_several_investors, plain_name
from deallint.share_math import AUTHORIZED, EXAMPLE, MONEY, OTHER_AMOUNT, PAR_VALUE, PER_SHARE, SHARES, amount
from deallint.text import SCHEDULE, document_lines, sentence_at, sentences
from deallint.terms import BLANK_TERM, CONDITIONAL, NOT_FOUND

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
OTHER_COMPANY = re.compile(  # "its manager, Northfield Ventures Management, LLC"
    r"\b(?:affiliates?|parent|subsidiary|manager|advis[eo]r|general\s+partner|management\s+company),?\s+$", re.IGNORECASE
)
SHARES_MEANS = re.compile(r"[\u201c\"]Shares[\u201d\"],?\s+means\b")
AT_PRICE = re.compile(r"\s+at\s+(?:a\s+(?:purchase\s+)?price\s+of\s+)?\$")
# "agrees to purchase 1,000 shares". Lowercase only, so that "Purchase Price" doesn't count.
BUYING = re.compile(r"\b(?:purchase|buy|sell|issue)s?\b|\b(?:sale|issuance)\b")
OTHER_SHARES = re.compile(  # shares that are not the ones being bought now
    rf"\b(?:{AUTHORIZED}|outstanding|reserved?|options?|up\s+to|additional|convert(?:s|ed)?|convertible\s+into|conversion"
    r"|exercis\w+|granted|dividends?|plan)\b|(?<!and\s)\bwarrants?\b",  # but not "represents and warrants"
    re.IGNORECASE,
)
# "the aggregate number of Shares sold at all Closings" shall not "exceed 9,676,396 shares"
MOST_SOLD = re.compile(r"\baggregate\s+number\s+of\s+shares\s+(?:sold|issued|purchased)\b[^.;]{0,60}\bexceed\s+$", re.IGNORECASE)
SERIES = re.compile(r"\bSeries\s+[A-Z][A-Za-z]*(?:-\d+)?")
COMMON_STOCK = re.compile(r"\s*(?:of\s+)?(?:the\s+)?(?:Company\S*\s+)?common\b", re.IGNORECASE)
# The Closing "shall take place on or before", or "has not occurred by", the date that follows.
CLOSING_BY = re.compile(
    r"\bClosing[\u201d\")]*\s+(?:shall|will|must|has\s+not|does\s+not|is\s+not|is\s+to)\b[^.;]{0,250}"
    r"\b(?:on\s+or\s+before|no\s+later\s+than|not\s+later\s+than|by|before|prior\s+to)\s+$"
)


@dataclass
class TermResult:
    """How one deal term compares, for the match score."""
    name: str               # a key of LABELS
    status: str             # "match", "differs", "check" (a person has to look) or "not_given" (by the term sheet)
    term_sheet: str | None  # the values as a reader expects to see them, or None if unknown
    agreement: str | None


def score_terms(sheet_terms, agreement_terms, findings):
    """Return a TermResult for each term. A term matches only if compare_terms found nothing to report about it."""
    results = []
    for name in LABELS:
        expected, stated = sheet_terms[name], agreement_terms[name]
        about = [finding for finding in findings if finding.term == name]
        wrong = [finding for finding in about if finding.type == LABELS[name][0]]
        if _is_missing(expected):
            status = "not_given"
        elif wrong:
            status = "differs"
        else:
            status = "check" if about else "match"
        shown = wrong[0].found if wrong else _display(name, stated.value) if stated.value is not None else None
        if status == "match" and not (shown and _same(stated.value, expected.value)):
            # Code confirmed the match itself, such as 2,300,000 + 1,700,000 shares for 4,000,000.
            shown = _display(name, expected.value)
        results.append(TermResult(name, status, _display(name, expected.value) if expected.value is not None else None, shown))
    return results


def _is_missing(expected):
    """Say whether the term sheet gives no value, so there is nothing to compare."""
    return expected.value is None and expected.gap in (NOT_FOUND, BLANK_TERM)


def compare_terms(sheet_terms, agreement_terms, agreement):
    """Return a Finding for each term that differs from the term sheet or could not be checked."""
    lines = list(document_lines(agreement))
    several = has_several_investors(lines)
    findings, not_compared = [], []
    for name in LABELS:
        expected, stated = sheet_terms[name], agreement_terms[name]
        if expected.value is None:
            if _is_missing(expected):
                not_compared.append(name)
            else:
                findings.append(_unconfirmed(name, "term sheet", expected))
            continue
        if several and name == "investor":
            findings += _compare_listed_investor(expected, stated, lines)
            continue
        if several and name == "number_of_shares":
            investor = sheet_terms["investor"].value
            row = find_row(investor, lines, agreement_terms["price_per_share"].value) if investor else None
            if row and row.shares is not None:
                findings += _compare_listed_shares(expected, stated, row)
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
        elif stated.gap == BLANK_TERM or (stated.gap == CONDITIONAL and not mentions):
            findings.append(_gap(name, stated, expected))
        elif not mentions:
            findings.append(_not_found(name) if stated.gap == NOT_FOUND else _unconfirmed(name, "agreement", stated))

        mentions = _this_deal(name, mentions, expected.value)
        for value, shown, sentence, section, paragraph in mentions:
            if not _same(value, expected.value):
                findings.append(_mismatch(
                    name, value, sentence, section, paragraph, expected,
                    shown=shown, on_signing=stated.on_signing and sentence == stated.sentence,
                    can_fix=section != SCHEDULE,  # the schedule holds totals, which one edit would not put right
                ))
    if not_compared:
        names = ", ".join(LABELS[name][1] for name in not_compared)
        findings.append(_note("not_compared", f"Not compared, because the term sheet doesn\u2019t seem to give a value: {names}."))
    return findings


def _this_deal(name, mentions, expected):
    """Leave out values that differ for a good reason: another series has its own price, and shares can be sold in parts."""
    if name == "price_per_share":
        right = {mention[2] for mention in mentions if mention[0] == expected}
        return [
            mention for mention in mentions
            if mention[0] == expected or mention[2] not in right or len(set(SERIES.findall(mention[2]))) < 2
        ]
    if name == "number_of_shares":
        parts = {mention[0] for mention in mentions} - {expected}
        if len(parts) > 1 and sum(parts) == expected:  # "2,300,000 Shares" now and "another 1,700,000 Shares" later
            return [mention for mention in mentions if mention[0] == expected]
    return mentions


def _mismatch(name, value, sentence, section, paragraph, expected, shown=None, on_signing=False, whole=None, can_fix=True):
    """Return the Finding for a value that differs from the term sheet."""
    finding_type, label = LABELS[name]
    shown = shown or _display(name, value)
    correct = _display(name, expected.value)
    message = f"The {label} here is {shown}, but the term sheet says {correct}"
    if on_signing:
        message = f"The closing is on the date of this agreement, {shown}, but the term sheet says {correct}"
    elif whole is not None:
        message = f"This investor buys {shown} shares of {_display(name, whole)} in total, but the term sheet says {correct}"
    return Finding(
        type=finding_type,
        section=section,
        sentence=sentence,
        found=shown,
        message=message.removesuffix(".") + ".",  # "L.P." already ends in a dot
        paragraph=paragraph,
        # If the agreement writes the value another way, such as "two" for 2,
        # there are no exact words to replace, so a person has to edit it.
        fix=correct if can_fix and find_exact(shown, sentence) else None,
        sources=[Source("Agreement", sentence, shown), Source("Term sheet", expected.sentence, correct)],
        term=name,
    )


def _compare_listed_investor(expected, stated, lines):
    """The term sheet's investor only has to be one of the investors in the agreement."""
    if stated.value is not None and _same(stated.value, expected.value):  # it can be named only where it signs
        return []
    if any(
        plain_name(expected.value) in plain_name(text)
        for _, section, text in lines if section in ("Introduction", SCHEDULE)
    ):
        return []
    signing = next((position for position, line in enumerate(lines) if SIGNING.search(line[2])), len(lines))
    if any(plain_name(expected.value) == plain_name(text) for _, _, text in lines[signing:]):  # a line of its own
        return []
    findings = [
        _mismatch("investor", value, sentence, section, paragraph, expected)
        for value, _, sentence, section, paragraph in _every_full_name(expected.value, lines)
        if not _same(value, expected.value)
    ]
    return findings or [_note("unconfirmed_term", (
        f"This agreement has a list of investors, but {expected.value} was not found in it. Please check the list yourself."
    ), "investor")]


def _compare_listed_shares(expected, stated, row):
    """The term sheet can give one investor's shares or the whole round. Either one is fine."""
    if expected.value in (row.shares, stated.value):
        return []
    if stated.value is None:  # the term sheet may give the round's total, which is not known
        return [_note("unconfirmed_term", (
            f"The term sheet says {_display('number_of_shares', expected.value)} shares, but this investor buys "
            f"{_display('number_of_shares', row.shares)}, and the total for all investors could not be confirmed. "
            "Please check the number of shares yourself."
        ), "number_of_shares")]
    paragraph, text = row.place
    whole = stated.value if stated.value != row.shares else None
    return [_mismatch("number_of_shares", row.shares, text, SCHEDULE, paragraph, expected, whole=whole, can_fix=False)]


def _every_price(lines):
    """Find each "$1.20 per share" in the agreement, except par value, dividends and exercise prices."""
    mentions = []
    for paragraph, section, text in lines:
        for money in MONEY.finditer(text):
            before = text[:money.start()]
            if PER_SHARE.match(text, money.end()) and not PAR_VALUE.search(before) and not OTHER_AMOUNT.search(before):
                value, _ = amount(money)
                sentence = sentence_at(text, money.start())
                if EXAMPLE.search(sentence):
                    continue
                mentions.append((value, _display("price_per_share", value), sentence, section, paragraph))
    return mentions


def _every_share_count(lines):
    """Find how many shares are sold: where "Shares" is defined, and where shares are priced, bought or issued."""
    # Common stock is only what is being sold if the agreement has no preferred stock.
    has_preferred = any("preferred" in text.lower() for _, _, text in lines)
    mentions = []
    for paragraph, section, text in lines:
        for sentence in sentences(text):
            if EXAMPLE.search(sentence):
                continue
            for position, match in enumerate(SHARES.finditer(sentence)):
                defined = position == 0 and SHARES_MEANS.search(sentence[:match.start()])
                # A capital marks the shares in this deal: "10,000,000 Shares at $1.20".
                priced = match.group().endswith("Shares") and AT_PRICE.match(sentence, match.end())
                before, after = sentence[:match.start()], sentence[match.end():]
                bought = (
                    BUYING.search(before)
                    and not OTHER_SHARES.search(before)
                    and not OTHER_SHARES.search(after[:60])
                    and not (has_preferred and COMMON_STOCK.match(after))
                )
                if defined or priced or bought or MOST_SOLD.search(before):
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


def _gap(name, stated, expected):
    """Report a term that the agreement leaves blank, or a closing that depends on conditions."""
    label, correct = LABELS[name][1], _display(name, expected.value)
    if stated.gap == BLANK_TERM:
        kind, message = "blank_term", f"The {label} is not filled in. The term sheet says {correct}"
    else:
        kind = "unconfirmed_term"
        message = f"The closing depends on conditions and has no fixed date here. The term sheet says {correct}"
    return Finding(
        type=kind, section=stated.section, sentence=stated.sentence, found=stated.words,
        message=message.removesuffix(".") + ".", paragraph=stated.paragraph,
        sources=[
            Source("Agreement", stated.sentence, stated.words),
            Source("Term sheet", expected.sentence, correct),
        ],
        term=name,
    )


def _not_found(name):
    where = "It may be in another one, such as a voting agreement." if name == "board_seats" else "Please check it yourself."
    return _note("unconfirmed_term", f"The {LABELS[name][1]} was not found in this agreement. {where}", name)


def _unconfirmed(name, document, term):
    return _note("unconfirmed_term", f"Please check the {LABELS[name][1]} in the {document} yourself. {term.problem}", name)


def _note(kind, message, term=""):
    """Return a Finding that has no place in the agreement."""
    return Finding(type=kind, section="", sentence="", found="", message=message, paragraph=None, term=term)
