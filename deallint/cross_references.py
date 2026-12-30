"""Find references to sections that do not exist in the document."""
import re

from deallint.findings import Finding
from deallint.numbering import read_numbers
from deallint.text import paragraphs_with_sections, sentence_at

NUMBER = r"\d+(?:\.\d+)*(?:\([a-z]+\)|\(\d+\))*"  # 4, 4.7, 7.1(c)
REFERENCE = re.compile(
    rf"\b(?:Sub)?sections\s+{NUMBER}(?:(?:,\s*(?:and\s+|or\s+)?|\s+(?:and|or|through|to)\s+){NUMBER})*"  # Sections 3, 4 and 5
    rf"|\b(?:Sub)?section\s+{NUMBER}",
    re.IGNORECASE,
)
# Sections of a law, not of this document: "Section 4(a)(2) of the Securities Act", "Code Section 1202",
# "Section 409A" and "Section 1320a-7".
LAW_AFTER = re.compile(r"(?:\([A-Za-z0-9]+\))*(?:[A-Za-z0-9]|-\d|\s+of\s+(?!this\b|the\s+Agreement\b)|\s+under\s+the\s+(?!Agreement\b)|(?:\s+or\s+[\d()a-z]+)?\s+thereof\b)")
LAW_BEFORE = re.compile(r"(?:\b(?:Code|Act|Regulations?|Rules?|Law|Title)|U\.?S\.?C\.?|C\.?F\.?R\.?)\s*[\[(]?$")
# "Section 2.8 of the Disclosure Schedule": these schedules use the section numbers of the agreement.
OWN_SCHEDULE = re.compile(r"(?:\([A-Za-z0-9]+\))*\s+(?:of|to|in)\s+the\s+(?:Company\s+)?(?:Disclosure\s+Schedules?|Schedule\s+of\s+Exceptions)\b")
SINGULAR = re.compile(r"(?:Sub)?section\s+$", re.IGNORECASE)
FAR_BEYOND = 10  # "Section 1202" cannot mean a contract with 6 sections


def check_cross_references(document):
    """Return a Finding for each reference to a section that does not exist."""
    numbered = read_numbers(document)
    existing = {p.reference: p.text for p in numbered}
    last = max((int(n.group()) for n in (re.match(r"\d+", p.reference) for p in numbered) if n), default=0)
    findings = []

    for index, section, text in paragraphs_with_sections(document):
        for number, position in find_references(text):
            if not existing:
                raise ValueError("No section numbers found, so references to sections cannot be checked.")
            if int(re.match(r"\d+", number).group()) > last + FAR_BEYOND:
                continue
            if number not in existing and not _is_inside(number, existing):
                word = SINGULAR.search(text[:position])  # "Subsection ", as it is written, so that Word can find it
                name = (word.group() if word else "Section ") + number
                findings.append(Finding(
                    type="broken_cross_reference",
                    section=section,
                    sentence=sentence_at(text, position),
                    found=name,
                    message=f"This refers to {name}, but the document has no {name}.",
                    paragraph=index,
                ))
    return findings


def _is_inside(number, existing):
    """True for "2.4(a)(ii)" if the text of 2.4(a) has "(ii)" in the middle of a sentence."""
    marks = re.findall(r"\([a-z0-9]+\)", number)
    for count in range(1, len(marks) + 1):
        inside = marks[-count:]
        parent = number.removesuffix("".join(inside))
        if parent in existing:
            return all(mark in existing[parent] for mark in inside)
    return False


def find_references(text):
    """Return (section number, position) for each reference to this document."""
    references = []
    for match in REFERENCE.finditer(text):
        own_schedule = OWN_SCHEDULE.match(text, match.end())
        if (LAW_AFTER.match(text, match.end()) and not own_schedule) or LAW_BEFORE.search(text[:match.start()]):
            continue
        for number in re.finditer(NUMBER, match.group()):
            # A schedule can have paragraphs of its own under 2.8, such as (c), so only 2.8 has to exist.
            name = number.group().split("(")[0] if own_schedule else number.group()
            references.append((name, match.start() + number.start()))
    return references
