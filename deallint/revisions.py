"""Read a document as if every tracked change in it had been accepted.

Word keeps both versions of a tracked change in the file: new text inside
<w:ins> and old text inside <w:del>. python-docx skips both, so a changed price
would simply be missing. Nothing here alters the document.
"""
from docx.oxml.ns import qn

RUN = qn("w:r")
# Elements whose text is part of the accepted version. Moved text counts at its new place.
KEPT = {qn(tag) for tag in ("w:ins", "w:moveTo", "w:hyperlink")}


def accepted_text(paragraph):
    """Return the paragraph's text with insertions included and deletions left out."""
    return _text(paragraph._p)


def _text(element):
    parts = []
    for child in element:
        if child.tag == RUN:
            parts.append(child.text)
        elif child.tag in KEPT:  # these can sit inside each other, such as a change in a link
            parts.append(_text(child))
    return "".join(parts)


def is_removed(paragraph):
    """True if a tracked change deletes or moves away the paragraph itself, and so its number."""
    return bool(paragraph._p.xpath("./w:pPr/w:rPr/w:del | ./w:pPr/w:rPr/w:moveFrom"))


def is_removed_row(row):
    """True if a tracked change deletes this table row."""
    return bool(row._tr.xpath("./w:trPr/w:del"))
