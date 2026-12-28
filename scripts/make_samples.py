"""Build the sample deal documents in samples/. All parties are fictional."""
import json
import re
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

import held_out
import spa_text

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
HELD_OUT = SAMPLES / "held_out"  # contracts for the score, never used to develop a check
HEADER = "Sample, fictional parties"

COMPANY = "Lantern Robotics, Inc."
INVESTOR = "Northfield Ventures Fund I, L.P."

TERMS = [
    ("Company", f"{COMPANY}, a Delaware corporation"),
    ("Investor", f"{INVESTOR}, a Delaware limited partnership"),
    ("Security", "Series A Preferred Stock of the Company"),
    ("Price per share", "$1.20"),
    ("Number of shares", "10,000,000"),
    ("Total investment", "$12,000,000, payable in cash at closing"),
    ("Closing date", "On or before March 31, 2027"),
    ("Board of directors", "The Investor may designate one member of the Company's board of directors."),
    ("Governing law", "State of Delaware"),
    ("Expenses", "Each party pays its own legal fees and expenses."),
]


def new_document():
    """Return a US Letter document with the shared font, margins and header."""
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.left_margin = section.right_margin = Inches(1)
    section.top_margin = section.bottom_margin = Inches(1)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(8)
    normal.paragraph_format.line_spacing = 1.0

    header = section.header.paragraphs[0]
    header.text = HEADER
    header.alignment = WD_ALIGN_PARAGRAPH.CENTER
    return doc


def add_centered(doc, text, size):
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(text)
    run.bold = True
    run.font.size = Pt(size)


def build_term_sheet():
    doc = new_document()
    add_centered(doc, "TERM SHEET", 16)
    add_centered(doc, f"Sale of Series A Preferred Stock of {COMPANY}", 12)
    doc.add_paragraph(
        "This term sheet summarizes the main terms of the proposed investment. "
        "It is not binding. The parties will be bound only by a signed stock purchase agreement."
    )

    table = doc.add_table(rows=0, cols=2, style="Table Grid")
    table.autofit = False
    for label, value in TERMS:
        cells = table.add_row().cells
        for cell, text, width in zip(cells, (label, value), (Inches(1.75), Inches(4.75))):
            cell.width = width
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_before = Pt(4)
            paragraph.paragraph_format.space_after = Pt(4)
            paragraph.add_run(text).bold = text == label
    # Word uses the grid widths, python-docx sets only the cell widths.
    table.columns[0].width, table.columns[1].width = Inches(1.75), Inches(4.75)
    return doc


# Word's numbering levels: (style name, number format, pattern, left indent, hanging indent).
# Indents are in twentieths of a point, so 720 is half an inch.
LEVELS = [
    ("Heading 1", "decimal", "%1.", 720, 720),
    ("SPA Clause", "decimal", "%1.%2", 720, 720),
    ("SPA Subclause", "lowerLetter", "(%3)", 1440, 720),
]


def add_automatic_numbering(doc):
    """Create the SPA styles and link each one to a level of one numbered list."""
    heading = doc.styles["Heading 1"]
    heading.font.name = "Times New Roman"
    heading.element.rPr.rFonts.attrib.clear()  # drop the theme font, which would win
    heading.font.name = "Times New Roman"
    heading.font.size = Pt(11)
    heading.font.color.rgb = RGBColor(0, 0, 0)
    heading.paragraph_format.space_before = Pt(12)
    heading.paragraph_format.space_after = Pt(8)
    for name in ("SPA Clause", "SPA Subclause"):
        doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH).base_style = doc.styles["Normal"]

    numbering = doc.part.numbering_part.element
    list_id = str(1 + max([int(n.get(qn("w:abstractNumId"))) for n in numbering.findall(qn("w:abstractNum"))], default=0))
    levels = "".join(
        f'<w:lvl w:ilvl="{i}"><w:start w:val="1"/><w:numFmt w:val="{fmt}"/>'
        f'<w:pStyle w:val="{doc.styles[style].style_id}"/><w:lvlText w:val="{pattern}"/><w:lvlJc w:val="left"/>'
        f'<w:pPr><w:ind w:left="{left}" w:hanging="{hanging}"/></w:pPr></w:lvl>'
        for i, (style, fmt, pattern, left, hanging) in enumerate(LEVELS)
    )
    abstract = parse_xml(
        f'<w:abstractNum {nsdecls("w")} w:abstractNumId="{list_id}">'
        f'<w:multiLevelType w:val="multilevel"/>{levels}</w:abstractNum>'
    )
    numbering.insert(0, abstract)  # Word requires these before the w:num entries
    num_id = numbering.add_num(int(list_id)).numId

    for level, (style, *_) in enumerate(LEVELS):
        num_pr = doc.styles[style].element.get_or_add_pPr().get_or_add_numPr()
        num_pr.get_or_add_ilvl().val = level
        num_pr.get_or_add_numId().val = num_id


def curly(text):
    """Use the curly quotes that Word would type."""
    text = re.sub(r'"([^"]*)"', "\u201c\\1\u201d", text)
    return text.replace("'", "\u2019")


def add_text(paragraph, text):
    """Add text, with each quoted defined term in bold."""
    for part in re.split("(\u201c[^\u201d]*\u201d)", text):
        if part:
            paragraph.add_run(part).bold = part.startswith("\u201c") or None


def build_spa(errors, harmless=()):
    """Build one SPA, with errors and correct but unusual sentences swapped in. Return the document and its text as (section, text) pairs."""
    sentences = {**spa_text.CLEAN, **dict(harmless)}
    for error in errors:
        sentences.update(error["swaps"])

    doc = new_document()
    add_automatic_numbering(doc)
    located = []

    def add(text, section, style=None, caption=None):
        text = curly(text.format(**sentences))
        if not text:
            return  # this sentence was deleted on purpose
        paragraph = doc.add_paragraph(style=style)
        if caption:
            paragraph.add_run(caption).underline = True
            paragraph.add_run(". ")
        add_text(paragraph, text)
        located.append((section, text))

    add_centered(doc, "SERIES A PREFERRED STOCK PURCHASE AGREEMENT", 14)
    for text in spa_text.INTRO:
        add(text, "Introduction")

    for i, (title, clauses) in enumerate(spa_text.SECTIONS, 1):
        doc.add_paragraph(title, style="Heading 1")
        for j, (caption, text, subclauses) in enumerate(clauses, 1):
            add(text, f"{i}.{j}", "SPA Clause", caption)
            for k, subclause in enumerate(subclauses):
                add(subclause, f"{i}.{j}({chr(97 + k)})", "SPA Subclause")
            if (i, j) == (1, 1):
                start = len(doc.paragraphs)
                for definition in spa_text.DEFINITIONS:
                    add(definition, "1.1")
                for paragraph in doc.paragraphs[start:]:
                    paragraph.paragraph_format.left_indent = Inches(0.5)

    add_signatures(doc)
    return doc, located


def add_signatures(doc):
    lines = [spa_text.CLOSING_LINE]
    for role, name in spa_text.SIGNATURES:
        lines += [f"{role}:", name, "By: ______________________________", "Name and title:"]
    for line in lines:
        doc.add_paragraph(line).paragraph_format.keep_with_next = line != lines[-1]


def answer_key(errors, located):
    """List each planted error with the section and sentence where it appears."""
    answers = []
    for number, error in enumerate(errors, 1):
        sentences = {**spa_text.CLEAN, **error["swaps"]}
        locations = []
        for name in error.get("found_in", error["swaps"]):
            sentence = curly(sentences[name])
            sections = [section for section, text in located if sentence in text]
            assert len(sections) == 1, f"{name} should appear once, found {len(sections)}"
            locations.append({"section": sections[0], "sentence": sentence})
        answers.append({
            "id": number,
            "type": error["type"],
            "expected": error["expected"],
            "found": error["found"],
            "locations": locations,
        })
    return answers


def write_spas(folder, spas, harmless=None):
    """Save each SPA in the folder, and one answer key for all of them."""
    answers = {}
    for name, errors in spas.items():
        doc, located = build_spa(errors, (harmless or {}).get(name, {}))
        doc.save(folder / name)
        answers[name] = answer_key(errors, located)
    text = json.dumps(answers, indent=2, ensure_ascii=False) + "\n"
    (folder / "answers.json").write_text(text, encoding="utf-8")
    print(f"Wrote {len(answers)} agreements and answers.json in {folder.name}/")


def main():
    HELD_OUT.mkdir(parents=True, exist_ok=True)
    build_term_sheet().save(SAMPLES / "term_sheet.docx")

    write_spas(SAMPLES, {"spa_1.docx": spa_text.SPA_1_ERRORS, "spa_2.docx": spa_text.SPA_2_ERRORS})
    write_spas(HELD_OUT, held_out.ERRORS, held_out.HARMLESS)


if __name__ == "__main__":
    main()
