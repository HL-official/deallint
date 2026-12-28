"""Read the schedule of purchasers, the exhibit that lists who buys how many shares."""
import re
from dataclasses import dataclass
from decimal import Decimal

from deallint.share_math import MONEY, NUMBER, amount
from deallint.text import SCHEDULE

SHARE_CELL = re.compile(rf"({NUMBER})(?:\s+(thousand|million|billion))?(?:\s+shares\b.*)?", re.IGNORECASE)
DOLLAR_CELL = re.compile(r"\d[\d,]*\.\d\d")  # the dollar sign can be in a cell of its own
TOTAL_CELL = re.compile(r"(?:grand\s+)?totals?:?", re.IGNORECASE)
NAME_ENDING = re.compile(r"\b(?:Inc|LLC|L\.L\.C|LLP|LP|L\.P|Corp|Corporation|Limited|Ltd|Trust|Fund)\b", re.IGNORECASE)
# "the investors listed on Exhibit A" or (the "Purchasers"), where the agreement names its parties
SEVERAL = re.compile(
    r"\b(?:investors|purchasers|persons|entities)\b[^.]{0,60}\b(?:listed|named|identified|set\s+forth)\b"
    r"|[\u201c\"]\s*(?:Purchasers|Investors|Buyers)\s*[\u201d\"]"
)
MAX_ROW = 12  # when each cell is a paragraph of its own, how far one investor's row can reach


@dataclass
class Row:
    """One investor's part of the schedule."""
    cells: list
    shares: Decimal | None = None  # None if the number could not be worked out
    place: tuple = (None, "")      # paragraph index and text of the cell to show


def has_several_investors(lines):
    """True if the introduction says that the agreement has a list of investors."""
    return any(section == "Introduction" and SEVERAL.search(text) for _, section, text in lines)


def schedule_cells(lines):
    """Return every cell in the schedule as (paragraph index, text)."""
    return [
        (paragraph, cell.strip())
        for paragraph, section, text in lines if section == SCHEDULE
        for cell in text.split(": ") if cell.strip()
    ]


def total_shares(cells, price):
    """Return how many shares these cells add up to, or None if that can't be confirmed.

    A sum is only used if, at the price per share, it comes to the dollar amount in the same cells.
    """
    counts = _share_counts(cells)
    if not counts:
        return None
    if len(counts) == 1:
        return counts[0]
    paid = [amount(money)[0] for cell in cells for money in MONEY.finditer(cell)]
    paid += [Decimal(cell.replace(",", "")) for cell in cells if DOLLAR_CELL.fullmatch(cell)]
    if not price or not paid:
        return None

    largest, rest = max(counts), sum(counts) - max(counts)
    has_total_row = any(TOTAL_CELL.fullmatch(cell) for cell in cells) or (largest == rest and len(counts) > 2)
    if has_total_row:
        return largest if largest == rest and largest * price == max(paid) else None
    total = sum(counts)
    return total if total * price in (max(paid), sum(paid)) else None


def find_row(name, lines, price):
    """Return the Row of the investor with this name, or None if the schedule doesn't list it."""
    entries = [(paragraph, text) for paragraph, section, text in lines if section == SCHEDULE]
    for position, (paragraph, text) in enumerate(entries):
        if plain_name(name) not in plain_name(text):
            continue
        row = [(paragraph, cell.strip()) for cell in text.split(": ")]
        if paragraph is not None:  # not a table, so the rest of the row is in the next paragraphs
            for following in entries[position + 1:position + MAX_ROW]:
                if following[0] is None or NAME_ENDING.search(following[1]) or TOTAL_CELL.fullmatch(following[1].strip()):
                    break
                row.append((following[0], following[1].strip()))
        cells = [cell for _, cell in row]
        shares = total_shares(cells, price)
        place = next((entry for entry in row if _share_counts([entry[1]])), row[0])
        return Row(cells, shares, place)
    return None


def plain_name(name):
    """Ignore capitals, spaces, commas and dots in names."""
    return re.sub(r"[\s,.]+", "", name).lower()


def _share_counts(cells):
    """Return the numbers of shares in these cells, without zip codes, prices and other numbers."""
    matches = [match for cell in cells if not DOLLAR_CELL.fullmatch(cell) and (match := SHARE_CELL.fullmatch(cell))]
    clear = [match for match in matches if re.search(r",|shares|[a-z]", match.group(), re.IGNORECASE)]
    return [amount(match)[0] for match in clear or matches if "." not in match.group(1) or match.group(2)]
