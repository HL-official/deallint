"""Check that shares x price equals the stated total."""
import re
from decimal import Decimal

from deallint.findings import Finding
from deallint.text import paragraphs_with_sections, sentences

NUMBER = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"  # 10,000,000 or 1.20
SCALES = {"thousand": 1_000, "million": 1_000_000, "billion": 1_000_000_000}

# Not the "1" in "Series A-1 Shares".
SHARES = re.compile(rf"(?<![$\w.,-])({NUMBER})(?:\s+(million|billion))?\s+shares\b", re.IGNORECASE)
MONEY = re.compile(rf"\$\s?({NUMBER})(?:\s+(thousand|million|billion))?", re.IGNORECASE)
PER_SHARE = re.compile(r"\s*(?:per|a|for\s+each|/)\s*share\b", re.IGNORECASE)
# "par value $0.001" and "par value per share of $0.001", but not "no par value, $5.00 per share"
PAR_VALUE = re.compile(r"(?<!\bno\s)(?<!\bwithout\s)\bpar\s+value(?:\s+per\s+share)?,?\s+(?:of\s+)?(?:US\s?)?$", re.IGNORECASE)

# Clues just before an amount "per share" that is not the price of the shares being bought.
OTHER_AMOUNT = re.compile(
    r"\b(?:dividends?|distributions?|exercise\s+price)\b[^.;]{0,60}$|\bconversion\s+(?:price|rate)\b[^.;]{0,120}$", re.IGNORECASE
)
# "By way of illustration, if a holder purchases 300,000 shares ..." has made-up numbers.
EXAMPLE = re.compile(r"\b(?:for\s+(?:example|illustration)|by\s+way\s+of\s+(?:example|illustration)|hypothetical(?:ly)?)\b", re.IGNORECASE)


# Shares that may exist, but not "has authorized the sale and issuance of 20,000,000 shares", which is the deal itself.
AUTHORIZED = r"authorized(?!\s+the\s+(?:sale|issuance)\b)"


def check_share_math(document):
    """Return a Finding for each sentence whose shares x price is not its total."""
    findings = []
    for index, section, text in paragraphs_with_sections(document):
        for sentence in sentences(text):
            problem = check_sentence(sentence)
            if problem:
                found, message, fix = problem
                findings.append(Finding(
                    type="total_math_error",
                    section=section,
                    sentence=sentence,
                    found=found,
                    message=message,
                    paragraph=index,
                    fix=fix,
                ))
    return findings


def check_sentence(sentence):
    """Return (stated total, message, correct total) if the total is wrong, or None."""
    shares = list(SHARES.finditer(sentence))
    prices, totals = [], []
    for money in MONEY.finditer(sentence):
        if PAR_VALUE.search(sentence[:money.start()]):
            continue
        is_price = PER_SHARE.match(sentence, money.end())
        (prices if is_price else totals).append(money)

    # With two of anything, we cannot tell which numbers belong together.
    if not len(shares) == len(prices) == len(totals) == 1:
        return None

    share_count, _ = amount(shares[0])
    price, _ = amount(prices[0])
    total, last_digit = amount(totals[0])
    correct = share_count * price
    if abs(correct - total) < last_digit:  # the same amount, allowing for rounding
        return None

    stated = totals[0].group()
    message = (
        f"{share_count:,f} shares at {prices[0].group()} is {_dollars(correct)}, not {stated}."
    )
    return stated, message, _dollars(correct)


def amount(match):
    """Return the exact amount, and the size of its last written digit."""
    number = Decimal(match.group(1).replace(",", ""))
    scale = SCALES.get((match.group(2) or "").lower(), 1)
    last_digit = Decimal(1).scaleb(number.as_tuple().exponent) * scale
    return number * scale, last_digit


def _dollars(amount):
    amount = amount.quantize(Decimal("0.01"))
    return f"${amount:,.0f}" if amount == amount.to_integral() else f"${amount:,.2f}"
