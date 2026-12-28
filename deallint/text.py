"""Text helpers shared by the checks."""
import re

from docx.table import Table

from deallint.numbering import main_end, read_numbers
from deallint.revisions import accepted_text, is_removed_row

# A sentence ends at . ? or ! before a capital letter, but not after these abbreviations.
SENTENCE_END = re.compile(r"(?<!\bInc)(?<!\bL\.P)(?<!\bCorp)(?<!\bLtd)(?<!\bNo)[.?!]\s+(?=[A-Z\u201c\"])")


def paragraphs_with_sections(document):
    """Yield (paragraph index, section it belongs to, text) for each paragraph up to the exhibits."""
    end = main_end(document)
    numbered = {p.index: p.reference for p in read_numbers(document)}
    section = "Introduction"  # until the first numbered paragraph
    for index, paragraph in enumerate(document.paragraphs[:end]):
        section = numbered.get(index, section)
        yield index, section, accepted_text(paragraph)


def document_lines(document):
    """Yield (paragraph index, section, text) for each paragraph and table row up to the exhibits, in order."""
    paragraphs = paragraphs_with_sections(document)
    section = "Introduction"
    for block in document.iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                if not is_removed_row(row):
                    yield None, section, ": ".join(_cell_text(cell) for cell in row.cells)
        else:
            index, section, text = next(paragraphs, (None, "", None))
            if text is None:
                return
            if text.strip():
                yield index, section, text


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
