"""Check that each comment sits on the right words and nothing else changes."""
import io
import unittest
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn

from deallint.checks import RULE_CHECKS
from deallint.comments import add_comments
from deallint.findings import Finding

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def finding(found, sentence, paragraph=0):
    return Finding("test", "1.1", sentence, found, f"About {found}", paragraph)


def commented_words(document):
    """Return (comment text, the words it is attached to) for each comment, read back from a saved file."""
    file = io.BytesIO()
    document.save(file)
    document = Document(file)
    messages = {comment.comment_id: comment.text for comment in document.comments}
    words, opened = {}, set()
    for element in document.element.body.iter():
        if element.tag == qn("w:commentRangeStart"):
            opened.add(int(element.get(qn("w:id"))))
        elif element.tag == qn("w:commentRangeEnd"):
            opened.remove(int(element.get(qn("w:id"))))
        elif element.tag == qn("w:t"):
            for number in opened:
                words[number] = words.get(number, "") + element.text
    return [(messages[number], words[number]) for number in sorted(words)]


class CommentsTest(unittest.TestCase):
    def test_samples_keep_their_text_and_get_every_comment(self):
        for name in ("spa_1.docx", "spa_2.docx"):
            with self.subTest(name):
                document = Document(SAMPLES / name)
                before = [(p.text, p.style.name) for p in document.paragraphs]
                findings = [f for check in RULE_CHECKS for f in check(document)]
                add_comments(document, findings)
                self.assertEqual([(p.text, p.style.name) for p in document.paragraphs], before)
                self.assertEqual(len(list(document.comments)), len(findings))
                self.assertEqual(commented_words(document), [(f.message, f.found) for f in findings])

    def test_words_split_over_several_runs_keep_their_formatting(self):
        document = Document()
        paragraph = document.add_paragraph("The price is $1")
        paragraph.add_run(".2").bold = True
        paragraph.add_run("5 per share.")
        add_comments(document, [finding("$1.25", paragraph.text)])
        self.assertEqual(commented_words(document), [("About $1.25", "$1.25")])
        self.assertEqual([(r.text, r.bold) for r in paragraph.runs if r.text], [
            ("The price is ", None), ("$1", None), (".2", True), ("5", None), (" per share.", None),
        ])

    def test_two_comments_in_one_sentence(self):
        document = Document()
        text = document.add_paragraph("The Buyer pays the Vendor.").text
        add_comments(document, [finding("Buyer", text), finding("Vendor", text)])
        self.assertEqual(commented_words(document), [("About Buyer", "Buyer"), ("About Vendor", "Vendor")])

    def test_uses_the_whole_sentence_when_the_words_are_not_there(self):
        document = Document()
        document.add_paragraph("First. It elects two directors with 25% of votes. Last.")
        add_comments(document, [finding("2", "It elects two directors with 25% of votes.")])
        self.assertEqual(commented_words(document), [("About 2", "It elects two directors with 25% of votes.")])

    def test_a_finding_with_no_place_goes_on_the_first_text(self):
        document = Document()
        document.add_paragraph("")
        document.add_paragraph("TITLE")
        add_comments(document, [finding("", "", paragraph=None)])
        self.assertEqual(commented_words(document), [("About ", "TITLE")])


if __name__ == "__main__":
    unittest.main()
