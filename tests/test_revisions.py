"""Check that tracked changes are read as if they were accepted."""
import io
import unittest
from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from deallint.checks import check_rules
from deallint.comments import add_comments, runs_covering
from deallint.numbering import read_numbers
from deallint.revisions import accepted_text
from deallint.text import document_lines, paragraphs_with_sections

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def wrap(element, tag):
    """Put an element inside a tracked change, as Word does."""
    change = OxmlElement(tag)
    element.addprevious(change)
    change.append(element)
    if tag == "w:del":
        for text in list(change.iter(qn("w:t"))):
            text.tag = qn("w:delText")
    return change


def track_replace(paragraph, old, new):
    """Replace words the way Word does with Track Changes on."""
    start = accepted_text(paragraph).index(old)
    runs = runs_covering(paragraph, start, start + len(old))
    added = deepcopy(runs[0]._r)
    added.text = new
    runs[-1]._r.addnext(added)
    wrap(added, "w:ins")
    for run in runs:
        wrap(run._r, "w:del")


def track_removal(paragraph):
    """Delete a whole paragraph, including its number."""
    for run in paragraph.runs:
        wrap(run._r, "w:del")
    mark = OxmlElement("w:rPr")
    mark.append(OxmlElement("w:del"))
    paragraph._p.get_or_add_pPr().append(mark)


class RevisionsTest(unittest.TestCase):
    def test_reads_the_new_words_and_not_the_old_ones(self):
        paragraph = Document().add_paragraph("The price is $1.25 per Share.")
        track_replace(paragraph, "$1.25", "$1.20")
        self.assertEqual(paragraph.text, "The price is  per Share.")  # why python-docx alone is not enough
        self.assertEqual(accepted_text(paragraph), "The price is $1.20 per Share.")

    def test_moved_text_counts_once_at_its_new_place(self):
        document = Document()
        old, new = document.add_paragraph("Moved."), document.add_paragraph("Moved.")
        wrap(old.runs[0]._r, "w:moveFrom")
        wrap(new.runs[0]._r, "w:moveTo")
        self.assertEqual([accepted_text(old), accepted_text(new)], ["", "Moved."])

    def test_text_added_and_then_deleted_is_gone(self):
        paragraph = Document().add_paragraph("Kept.")
        run = paragraph.add_run(" Gone.")
        wrap(wrap(run._r, "w:del"), "w:ins")
        self.assertEqual(accepted_text(paragraph), "Kept.")

    def test_same_text_as_before_without_tracked_changes(self):
        for path in SAMPLES.glob("[!~]*.docx"):  # Word keeps a "~$" file next to an open document
            with self.subTest(path.name):
                document = Document(path)
                texts = [text for _, _, text in paragraphs_with_sections(document)]
                self.assertEqual(texts, [paragraph.text for paragraph in document.paragraphs])

    def test_removed_section_no_longer_counts(self):
        document = Document(SAMPLES / "spa_1.docx")
        before = {n.reference: n.index for n in read_numbers(document)}
        track_removal(document.paragraphs[before["4.2"]])
        after = {n.reference: n.index for n in read_numbers(document)}
        self.assertEqual(after["4.1"], before["4.1"])
        self.assertEqual(after["4.2"], before["4.3"])

    def test_table_rows(self):
        document = Document()
        table = document.add_table(rows=2, cols=2)
        for row, words in zip(table.rows, (("Price", "$1.25"), ("Old term", "Gone"))):
            for cell, text in zip(row.cells, words):
                cell.text = text
        track_replace(table.cell(0, 1).paragraphs[0], "$1.25", "$1.20")
        table.rows[1]._tr.get_or_add_trPr().append(OxmlElement("w:del"))
        self.assertEqual([text for _, _, text in document_lines(document)], ["Price: $1.20"])

    def test_second_check_after_making_every_fix(self):
        document = Document(SAMPLES / "spa_1.docx")
        findings = check_rules(document)
        fixable = [f for f in findings if f.fix]
        self.assertTrue(fixable)
        for f in fixable:
            track_replace(document.paragraphs[f.paragraph], f.found, f.fix)
        left = [(f.type, f.section, f.found) for f in check_rules(document)]
        self.assertEqual(left, [(f.type, f.section, f.found) for f in findings if not f.fix])

    def test_commented_copy_keeps_the_tracked_changes(self):
        document = Document(SAMPLES / "spa_1.docx")
        first = next(f for f in check_rules(document) if f.fix)
        track_replace(document.paragraphs[first.paragraph], first.found, first.fix)
        findings = check_rules(document)
        add_comments(document, findings)
        file = io.BytesIO()
        document.save(file)
        body = Document(file).element.body
        self.assertEqual("".join(t.text for t in body.iter(qn("w:delText"))), first.found)
        self.assertEqual(len(list(body.iter(qn("w:ins")))), 1)
        self.assertEqual(len(list(Document(file).comments)), len(findings))


if __name__ == "__main__":
    unittest.main()
