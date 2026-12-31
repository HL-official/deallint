"""Text helpers shared by the checks."""
import re

from docx.table import Table

from deallint.numbering import EXHIBIT, PURCHASERS, SIGNING, main_end, read_numbers
from deallint.revisions import accepted_text, is_removed_row

# A sentence ends at . ? or ! before a capital letter, but not after these abbreviations.
SENTENCE_END = re.compile(r"(?<!\bInc)(?<!\bL\.P)(?<!\bCorp)(?<!\bLtd)(?<!\bNo)[.?!]\s+(?=[A-Z\u201c\"])")

SCHEDULE = "Schedule of Purchasers"  # the section name for lines in that exhibit
OPENING = re.compile(r"\(\s*this\s+[\u201c\"]\s*Agreement|^\s*THIS\b.{0,100}\bAGREEMENT\b.{0,30}\bis\s+made\b")  # "This Purchase Agreement (this "Agreement") is made ..."


def paragraphs_with_sections(document):
    """Yield (paragraph index, section it belongs to, text) for each paragraph up to the exhibits."""
    end = main_end(document)
    numbered = {p.index: p.reference for p in read_numbers(document)}
    section = "Introduction"  # until the first numbered paragraph
    for index, paragraph in enumerate(document.paragraphs[:end]):
        text = accepted_text(paragraph)
        if OPENING.search(text):
            section = "Introduction"  # and not the last section in the table of contents
        section = numbered.get(index, section)
        yield index, section, text


def before_signatures(paragraphs):
    """Leave out the signature page, which has no terms, only names and lines to fill in."""
    for paragraph in paragraphs:
        if SIGNING.search(paragraph[2]):
            return
        yield paragraph


def document_lines(document):
    """Yield (paragraph index, section, text) for each paragraph and table row, in order.

    Exhibits are left out, except the schedule of purchasers, which often holds the number of shares.
    """
    sections = {index: section for index, section, _ in paragraphs_with_sections(document)}
    end = main_end(document)
    section, position, reading = "Introduction", -1, True
    for block in document.iter_inner_content():
        if isinstance(block, Table):
            if reading:
                for row in block.rows:
                    if not is_removed_row(row):
                        yield None, section, ": ".join(_cell_text(cell) for cell in row.cells)
            continue
        position += 1
        text = accepted_text(block)
        if position >= end:
            if PURCHASERS.match(text.strip()):
                reading, section = True, SCHEDULE
            elif position == end or EXHIBIT.match(text.strip()) or text.strip().upper().startswith("FORM OF"):
                reading = False
        else:
            section = sections[position]
        if reading and text.strip():
            yield position, section, text


def _cell_text(cell):
    return "\n".join(accepted_text(paragraph) for paragraph in cell.paragraphs).strip()


def sentence_at(text, position):
    """Return the sentence that contains this position."""
    start = 0
    for end in SENTENCE_END.finditer(text):
        if end.end() > position:
            return text[start:end.start() + 1].strip()
        start = end.end()
    return text[start:].strip()


def sentences(text):
    """Split a paragraph into its sentences."""
    start = 0
    for end in SENTENCE_END.finditer(text):
        yield text[start:end.start() + 1].strip()
        start = end.end()
    if text[start:].strip():
        yield text[start:].strip()
