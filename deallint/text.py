"""Text helpers shared by the checks."""
import re

from deallint.numbering import read_numbers

# A sentence ends at . ? or ! before a capital letter, but not after these abbreviations.
SENTENCE_END = re.compile(r"(?<!\bInc)(?<!\bL\.P)(?<!\bCorp)(?<!\bLtd)(?<!\bNo)[.?!]\s+(?=[A-Z\u201c\"])")


def paragraphs_with_sections(document):
    """Yield (paragraph index, section it belongs to, text) for the whole document."""
    numbered = {p.index: p.reference for p in read_numbers(document)}
    section = "Introduction"  # until the first numbered paragraph
    for index, paragraph in enumerate(document.paragraphs):
        section = numbered.get(index, section)
        yield index, section, paragraph.text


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
