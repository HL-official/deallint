"""Add a Word comment to the document for each finding."""
import re
from copy import deepcopy

from docx.oxml.ns import qn
from docx.text.run import Run

AUTHOR = "DealLint"
INITIALS = "DL"

# A run that holds only these can be split without losing anything the reader sees.
SPLITTABLE = {qn(tag) for tag in ("w:rPr", "w:t", "w:tab", "w:lastRenderedPageBreak")}


def add_comments(document, findings):
    """Attach each finding's message to the words it is about."""
    for finding in findings:
        if finding.paragraph is None:
            _comment_on_document(document, finding)
            continue
        paragraph = document.paragraphs[finding.paragraph]
        start, end = find_words(_runs_text(paragraph), finding)
        runs = runs_covering(paragraph, start, end)
        if runs:
            document.add_comment(runs, text=finding.message, author=AUTHOR, initials=INITIALS)
        else:  # for example, all the text is inside a link
            _comment_on_document(document, finding)


def find_words(text, finding):
    """Return the start and end of the exact words, or else of the sentence, or else of the paragraph."""
    sentence_start = text.find(finding.sentence) if finding.sentence else -1
    if sentence_start == -1:
        return 0, len(text)
    if finding.found:
        # "2" must not match inside "25%", and "$1.2" must not match inside "$1.25".
        words = re.compile(rf"(?<![\w.,]){re.escape(finding.found)}(?![\w]|[.,]\d)")
        match = words.search(finding.sentence)
        if match:
            return sentence_start + match.start(), sentence_start + match.end()
    return sentence_start, sentence_start + len(finding.sentence)


def runs_covering(paragraph, start, end):
    """Return the runs that hold text[start:end], splitting the first and last if needed."""
    _split_at(paragraph, start)
    _split_at(paragraph, end)
    covering, position = [], 0
    for run in paragraph.runs:
        run_end = position + len(run.text)
        if run.text and position < end and run_end > start:
            covering.append(run)
        position = run_end
    return covering


def _split_at(paragraph, position):
    """Make sure a run starts at this position in the paragraph's text."""
    for run in paragraph.runs:
        length = len(run.text)
        if 0 < position < length:
            if all(child.tag in SPLITTABLE for child in run._r):
                text = run.text
                second = Run(deepcopy(run._r), paragraph)  # the copy keeps the formatting
                run._r.addnext(second._r)
                run.text, second.text = text[:position], text[position:]
            return
        position -= length
        if position <= 0:
            return


def _runs_text(paragraph):
    return "".join(run.text for run in paragraph.runs)


def _comment_on_document(document, finding):
    """Put a finding that has no place of its own on the first text in the document."""
    message = finding.message
    if finding.sentence:
        message += f" It is about this text: \u201c{finding.sentence}\u201d"
    for paragraph in document.paragraphs:
        runs = [run for run in paragraph.runs if run.text.strip()]
        if runs:
            document.add_comment(runs, text=message, author=AUTHOR, initials=INITIALS)
            return
    raise ValueError("The document has no text to attach a comment to.")
