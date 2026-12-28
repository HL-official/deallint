"""Work out the section numbers that Word generates automatically.

Word does not store "4.2" in a paragraph. It stores which list the paragraph
belongs to and its level. The list's settings hold a pattern for each level,
such as "%1.%2". We count the paragraphs and fill in the pattern.
"""
import re
from dataclasses import dataclass

from docx.oxml.ns import qn

from deallint.revisions import accepted_text, is_removed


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


def read_numbers(document):
    """Return every automatically numbered paragraph, in document order."""
    lists = _read_lists(document)
    counters = {}    # list id -> {level: current count}
    references = {}  # list id -> {level: latest reference}
    result = []

    for index, paragraph in enumerate(document.paragraphs):
        if is_removed(paragraph):  # the sections after it move up
            continue
        num_id, level = _list_and_level(paragraph)
        if num_id not in lists:
            continue
        list_id, levels = lists[num_id]
        if level not in levels:
            continue

        counts = counters.setdefault(list_id, {})
        _count(counts, level, levels)
        label = _fill_pattern(levels[level].pattern, counts, levels)

        parents = references.setdefault(list_id, {})
        parents[level] = _full_reference(label, level, levels, parents)
        result.append(NumberedParagraph(index, label, parents[level], accepted_text(paragraph)))
    return result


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
    """Return {num_id: (list_id, {level: Level})} from the numbering settings."""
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
            )
            for level in abstract.findall(qn("w:lvl"))
        }

    lists = {}
    for num in numbering.findall(qn("w:num")):
        list_id = _value(num, "w:abstractNumId", None)
        if list_id in patterns:
            lists[int(num.get(qn("w:numId")))] = (list_id, patterns[list_id])
    return lists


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


def _fill_pattern(pattern, counts, levels):
    """Turn "%1.%2" into "4.2". In the pattern, %1 means level 0."""
    def number(match):
        level = int(match.group(1)) - 1
        if level not in counts:
            return ""
        return format_number(counts[level], levels[level].number_format)

    return re.sub(r"%(\d)", number, pattern)


def _full_reference(label, level, levels, parents):
    """Return "7.1(c)" for "(c)" under 7.1. "4.2" is already complete."""
    label = label.strip().rstrip(".")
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
