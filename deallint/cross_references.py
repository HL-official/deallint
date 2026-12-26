"""Find references to sections that do not exist in the document."""
import re

from deallint.findings import Finding
from deallint.numbering import read_numbers

NUMBER = r"\d+(?:\.\d+)*(?:\([a-z]+\)|\(\d+\))*"  # 4, 4.7, 7.1(c)
REFERENCE = re.compile(
    rf"\bSections\s+{NUMBER}(?:(?:,\s*(?:and\s+|or\s+)?|\s+(?:and|or|through|to)\s+){NUMBER})*"  # Sections 3, 4 and 5
    rf"|\bSection\s+{NUMBER}",
    re.IGNORECASE,
)
# "Section 4(a)(2) of the Securities Act" is a section of a law, not of this document.
OTHER_DOCUMENT = re.compile(r"\s+(?:of|under)\s+the\s+(?!Agreement\b)")

# A sentence ends at . ? or ! before a capital letter, but not after these abbreviations.
SENTENCE_END = re.compile(r"(?<!\bInc)(?<!\bL\.P)(?<!\bCorp)(?<!\bLtd)(?<!\bNo)[.?!]\s+(?=[A-Z\u201c\"])")


def check_cross_references(document):
    """Return a Finding for each reference to a section that does not exist."""
    numbered = {p.index: p.reference for p in read_numbers(document)}
    existing = set(numbered.values())
    section = "Introduction"  # until the first numbered paragraph
    findings = []

    for index, paragraph in enumerate(document.paragraphs):
        section = numbered.get(index, section)
        for number, position in find_references(paragraph.text):
            if not existing:
                raise ValueError("No automatic section numbers found, so references cannot be checked.")
            if number not in existing:
                findings.append(Finding(
                    type="broken_cross_reference",
                    section=section,
                    sentence=sentence_at(paragraph.text, position),
                    found=f"Section {number}",
                    message=f"This refers to Section {number}, but the document has no Section {number}.",
                    paragraph=index,
                ))
    return findings


def find_references(text):
    """Return (section number, position) for each reference to this document."""
    references = []
    for match in REFERENCE.finditer(text):
        if OTHER_DOCUMENT.match(text, match.end()):
            continue
        for number in re.finditer(NUMBER, match.group()):
            references.append((number.group(), match.start() + number.start()))
    return references


def sentence_at(text, position):
    """Return the sentence that contains this position."""
    start = 0
    for end in SENTENCE_END.finditer(text):
        if end.end() > position:
            return text[start:end.start() + 1].strip()
        start = end.end()
    return text[start:].strip()
