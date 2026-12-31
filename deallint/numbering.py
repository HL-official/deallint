"""Work out the section numbers that Word generates automatically.

Word does not store "4.2" in a paragraph. It stores which list the paragraph
belongs to and its level. The list's settings hold a pattern for each level,
such as "%1.%2". We count the paragraphs and fill in the pattern.

Some agreements have their numbers typed as ordinary text instead. Those are read
from the start of each paragraph.
"""
import re
from dataclasses import dataclass

from docx.oxml.ns import qn

from deallint.revisions import accepted_text, is_removed


# "4.2 Title", "Section 4.2. Title" or "4. Title" at the start of a paragraph. "100 Example Way" and "1.2 million" are not.
# A title can start with a section of a law: "2.22 83(b) Elections" or "2.23 409A Plans".
TYPED_NUMBER = re.compile(r"\s*(?:(?:Section|SECTION)\s+)?(\d{1,2}(?:\.\d{1,2})+\.?|\d{1,2}\.)(?=\s*$|\s*[\[(\u201c\"]*[A-Z]|\s+\d+(?:\([a-z]\)|[A-Z]\b))")
# "SECTION 4" on a line of its own, or "Section 4 Title". A whole number without a dot needs the word "Section".
TYPED_SECTION = re.compile(r"\s*(?:Section|SECTION)\s+(\d{1,2})(?=\s*$|\s*[:\u2013\u2014-]?\s*[\[(\u201c\"]*[A-Z])")
TYPED_LETTER = re.compile(r"\s*\(([a-z]{1,5}|[A-Z]{1,2}|\d{1,2})\)(?=\s|[A-Z\u201c])")

BARE_NUMBER = re.compile(r"\s*\d{1,3}\.\s*$")  # "2." on a line of its own
TITLED_NUMBER = re.compile(r"\s*\d{1,2}\.\s*[A-Z]")  # "2. Closing"
SIGNING = re.compile(r"\bIN\s+WITNESS\s+WHEREOF\b", re.IGNORECASE)

PURCHASERS = re.compile(r"SCHEDULE\s+OF\s+(?:PURCHASER|INVESTOR)", re.IGNORECASE)
EXHIBIT = re.compile(r"(?:EXHIBIT|SCHEDULE|ANNEX|APPENDIX)\s+(?:[A-Z]|\d|OF\b).{0,60}$", re.IGNORECASE)  # a short line


@dataclass
class NumberedParagraph:
    index: int      # position in document.paragraphs
    label: str      # what Word displays, such as "4.2" or "(c)"
    reference: str  # how other sections refer to it, such as "4.2" or "7.1(c)"
    text: str


@dataclass
class Level:
    start: int
    number_format: str
    pattern: str
    all_decimal: bool = False  # "Section 4.2" under "ARTICLE IV"


def main_end(document):
    """Return the position where the exhibits start, or the end of the document if there are none.

    Exhibits are separate documents, such as a voting agreement, with their own sections and definitions.
    They come after the signature page, so a list of exhibits in the table of contents doesn't count.
    """
    signed = False
    for index, paragraph in enumerate(document.paragraphs):
        text = accepted_text(paragraph).strip()
        if SIGNING.search(text):
            signed = True
        elif signed and EXHIBIT.match(text):
            return index
    return len(document.paragraphs)


def read_numbers(document):
    """Return every numbered paragraph up to the exhibits, in document order."""
    end = main_end(document)
    lists = _read_lists(document)
    counters = {}    # list id -> {level: current count}
    references = {}  # list id -> {level: latest reference}
    result = []
    restarted = set()
    typed = _TypedNumbers()
    # If the sections have their titles on the same line, a number alone is a page number or a table of contents.
    titled = sum(bool(TITLED_NUMBER.match(accepted_text(p))) for p in document.paragraphs[:end]) >= 2

    for index, paragraph in enumerate(document.paragraphs):
        if index >= end:
            break
        if is_removed(paragraph):  # the sections after it move up
            continue
        num_id, level = _list_and_level(paragraph)
        if num_id not in lists or level not in lists[num_id][1]:
            text = accepted_text(paragraph)
            if titled and BARE_NUMBER.match(text):
                continue
            reference = typed.read(text)
            if reference:
                result.append(NumberedParagraph(index, reference, reference, text))
            continue
        list_id, levels, restarts = lists[num_id]

        counts = counters.setdefault(list_id, {})
        if level in restarts and (num_id, level) not in restarted:  # a list that starts again partway
            restarted.add((num_id, level))
            counts[level] = restarts[level] - 1
        _count(counts, level, levels)
        label = _fill_pattern(levels[level], counts, levels)

        parents = references.setdefault(list_id, {})
        parents[level] = _full_reference(label, level, levels, parents)
        result.append(NumberedParagraph(index, label, parents[level], accepted_text(paragraph)))
        typed.start_after(parents[level])
    return result


class _TypedNumbers:
    """Follow section numbers that are typed as text, one paragraph at a time."""

    def __init__(self):
        self.section = ""  # such as "4.2"
        self.letters = []  # what is open under it, such as [("letter", 3), ("roman", 2)] for (c)(ii)

    def start_after(self, reference):
        """Typed letters can follow a section that Word numbers itself."""
        self.section, self.letters = reference, []

    def read(self, text):
        """Return the full reference if the paragraph starts with a number, or None."""
        match = TYPED_NUMBER.match(text) or TYPED_SECTION.match(text)
        if match:
            number = match.group(1).rstrip(".")
            if self._is_next(number):
                self.section, self.letters = number, []
                return number
        match = TYPED_LETTER.match(text)
        if match and self.section:
            self._open(match.group(1))
            return self.section + "".join(f"({format_number(n, STYLES[style])})" for style, n in self.letters)
        return None

    def _is_next(self, number):
        """Sections count up, so "30. " in the middle of Section 2 is not a section.

        They can start again at 1, after a table of contents or in an exhibit.
        """
        if re.fullmatch(r"1(?:\.0?1)?", number):
            return True
        first, last = int(number.split(".")[0]), re.match(r"\d+", self.section)
        return first <= 2 if not last else 0 <= first - int(last.group()) <= 2

    def _open(self, mark):
        """Place "(i)" at the right level: it follows "(h)", or starts a new level under "(a)"."""
        values = _read_mark(mark)
        for depth in range(len(self.letters) - 1, -1, -1):
            style, latest = self.letters[depth]
            if values.get(style) == latest + 1:
                self.letters[depth:] = [(style, latest + 1)]
                return
        for style in ("roman", "letter", "upper", "decimal"):  # "(i)" is a first roman number, not a ninth letter
            if values.get(style) == 1:
                self.letters.append((style, 1))
                return
        for depth, (style, latest) in enumerate(self.letters):  # a letter was left out
            if values.get(style, 0) > latest:
                self.letters[depth:] = [(style, values[style])]
                return
        self.letters = [next(iter(values.items()))] if values else []


STYLES = {"letter": "lowerLetter", "roman": "lowerRoman", "upper": "upperLetter", "decimal": "decimal"}


def _read_mark(mark):
    """Return every way to read a mark: "i" is letter 9 and roman 1."""
    if mark.isdigit():
        return {"decimal": int(mark)}
    if mark.isupper():
        return {"upper": _letter_value(mark)} if len(set(mark)) == 1 else {}
    values = {"letter": _letter_value(mark)} if len(set(mark)) == 1 else {}
    values.update({"roman": n for n in range(1, 40) if _roman(n) == mark})
    return values


def _letter_value(mark):
    return (len(mark) - 1) * 26 + ord(mark[0].lower()) - ord("a") + 1


def _list_and_level(paragraph):
    """Find a paragraph's list and level, from the paragraph itself or its styles."""
    num_id = level = None
    sources = [paragraph._p.pPr]
    style = paragraph.style
    while style is not None:  # a style can inherit from another style
        sources.append(style.element.pPr)
        style = style.base_style

    for properties in sources:  # the first setting found wins
        settings = properties.numPr if properties is not None else None
        if settings is None:
            continue
        if num_id is None and settings.numId is not None:
            num_id = settings.numId.val
        if level is None and settings.ilvl is not None:
            level = settings.ilvl.val
    return num_id, level or 0


def _read_lists(document):
    """Return {num_id: (list_id, {level: Level}, {level: number it restarts at})} from the numbering settings."""
    try:
        numbering = document.part.numbering_part.element
    except (KeyError, NotImplementedError):  # the file has no numbering settings
        return {}

    patterns = {}
    for abstract in numbering.findall(qn("w:abstractNum")):
        patterns[abstract.get(qn("w:abstractNumId"))] = {
            int(level.get(qn("w:ilvl"))): Level(
                start=int(_value(level, "w:start", 1)),
                number_format=_value(level, "w:numFmt", "decimal"),
                pattern=_value(level, "w:lvlText", ""),
                all_decimal=_is_on(level, "w:isLgl"),
            )
            for level in abstract.findall(qn("w:lvl"))
        }

    lists = {}
    for num in numbering.findall(qn("w:num")):
        list_id = _value(num, "w:abstractNumId", None)
        if list_id in patterns:
            restarts = {
                int(override.get(qn("w:ilvl"))): int(_value(override, "w:startOverride", 1))
                for override in num.findall(qn("w:lvlOverride"))
                if override.find(qn("w:startOverride")) is not None
            }
            lists[int(num.get(qn("w:numId")))] = (list_id, patterns[list_id], restarts)
    return lists


def _is_on(element, tag):
    """True if a yes-or-no setting is present and not switched off."""
    return element.find(qn(tag)) is not None and _value(element, tag, "1") not in ("0", "false")


def _value(element, tag, default):
    child = element.find(qn(tag))
    return default if child is None else child.get(qn("w:val"), default)


def _count(counts, level, levels):
    """Add one at this level and reset every deeper level."""
    for parent in range(level):  # a skipped parent level counts as its first number
        if parent in levels:
            counts.setdefault(parent, levels[parent].start)
    counts[level] = counts[level] + 1 if level in counts else levels[level].start
    for deeper in [other for other in counts if other > level]:
        del counts[deeper]


def _fill_pattern(this_level, counts, levels):
    """Turn "%1.%2" into "4.2". In the pattern, %1 means level 0."""
    def number(match):
        level = int(match.group(1)) - 1
        if level not in counts:
            return ""
        return format_number(counts[level], "decimal" if this_level.all_decimal else levels[level].number_format)

    return re.sub(r"%(\d)", number, this_level.pattern)


def _full_reference(label, level, levels, parents):
    """Return "7.1(c)" for "(c)" under 7.1. "4.2" is already complete."""
    label = re.sub(r"^(?:Section|Article)\s+", "", label.strip(), flags=re.IGNORECASE).rstrip(".")
    if level == 0 or "%1" in levels[level].pattern:
        return label
    return parents.get(level - 1, "") + label


def format_number(number, number_format):
    """Write a count in one of Word's number formats."""
    if number_format == "decimal":
        return str(number)
    if number_format in ("lowerLetter", "upperLetter"):
        repeats, position = divmod(number - 1, 26)  # after z, Word uses aa, bb, cc
        text = chr(ord("a") + position) * (repeats + 1)
    elif number_format in ("lowerRoman", "upperRoman"):
        text = _roman(number)
    elif number_format in ("bullet", "none"):
        return ""
    else:
        raise ValueError(f"Number format not supported yet: {number_format}")
    return text.upper() if number_format.startswith("upper") else text


def _roman(number):
    values = [(1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"), (50, "l"),
              (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")]
    text = ""
    for value, letters in values:
        while number >= value:
            text += letters
            number -= value
    return text
