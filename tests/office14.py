"""Verify worksheet indexing and Office text structure with independent OOXML writers."""

import csv
import json
import os
import subprocess
from pathlib import Path

import docx
import openpyxl
import pptx
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from pptx.util import Inches

from office import rewrite


def invoke(exe, *args, code=0):
    proc = subprocess.run(
        [exe, *args],
        capture_output=True,
        timeout=30,
        env={**os.environ, "PATH": "/nonexistent"},
    )
    assert proc.returncode == code, (args, proc.returncode, proc.stdout, proc.stderr)
    return json.loads(proc.stdout)


def worksheets(exe):
    source = "choice.xlsx"
    book = openpyxl.Workbook()
    book.active.title = "Summary"
    book.active["A1"] = "=5*3"  # No cached value. Other sheets must still export.
    chosen = book.create_sheet("Data & 測試")
    chosen.sheet_state = "hidden"
    chosen.append(["Name", "Remark"])
    chosen.append(["São Paulo", "a,b\nc"])
    book.create_sheet("Notes").append(["other"])
    book.save(source)
    read = openpyxl.load_workbook(source, read_only=True)
    expected = [list(row) for row in read.worksheets[1].values]
    read.close()
    preview = invoke(exe, "plan", source, "--to", "csv", "--sheet", "2")
    assert preview["status"] == "planned" and not Path("choice.csv").exists()
    invoke(exe, source, "--to", "csv", "--sheet", "2")
    invoke(exe, source, "selected.tsv", "--sheet", "2")
    for path, sep in [("choice.csv", ","), ("selected.tsv", "\t")]:
        with open(path, newline="") as f:
            assert list(csv.reader(f, delimiter=sep)) == expected
    invoke(exe, source, "selected.json", "--sheet", "2")
    assert json.loads(Path("selected.json").read_text()) == {
        "sheets": [{"name": chosen.title, "rows": expected}]
    }
    invoke(exe, source, "selected.jsonl", "--sheet", "2")
    assert json.loads(Path("selected.jsonl").read_text()) == dict(zip(*expected))
    invoke(exe, source, "last.csv", "--sheet", "3")
    assert Path("last.csv").read_bytes() == b"other\n"
    for value, code, status in (
        ("1", 5, "uncached_formula"),
        ("4", 5, "selection_out_of_range"),
        ("0", 2, "usage"),
        ("4096", 2, "usage"),
        ("NaN", 2, "usage"),
    ):
        error = invoke(exe, source, "unwritten.csv", "--sheet", value, code=code)
        assert error["status"] == status, error
        assert not Path("unwritten.csv").exists()
    invoke(exe, "choice.csv", "unwritten.xlsx", "--sheet", "1", code=2)
    assert not Path("unwritten.xlsx").exists()


def word(exe):
    document = docx.Document()
    style = document.styles.add_style("Chapter", WD_STYLE_TYPE.PARAGRAPH)
    style.base_style = document.styles["Heading 3"]
    document.add_paragraph("Chapter one", style=style)
    direct = document.add_paragraph("Section")
    outline = OxmlElement("w:outlineLvl")
    outline.set(qn("w:val"), "3")
    direct._element.get_or_add_pPr().append(outline)
    line = document.add_paragraph("Marks ")
    for font, glyph in [("Wingdings", "F0FC"), ("Symbol", "0061"), ("Unknown", "F0FC")]:
        mark = OxmlElement("w:sym")
        mark.set(qn("w:font"), font)
        mark.set(qn("w:char"), glyph)
        line.add_run()._r.append(mark)
    grid = document.add_table(rows=3, cols=3)
    grid.cell(0, 0).text = "Label"
    grid.cell(0, 1).text = "Units"
    grid.cell(0, 2).text = "Notes"
    grid.cell(1, 0).text = "A|B"
    grid.cell(1, 2).text = "line 1\nline 2"
    grid.cell(1, 2).add_paragraph("<end>")
    grid.cell(2, 0).merge(grid.cell(2, 1)).text = "merged"
    grid.cell(2, 2).text = "17"
    document.add_paragraph("After")
    document.save("layout.docx")
    invoke(exe, "layout.docx", "word14.txt")
    assert Path("word14.txt").read_text() == (
        "Chapter one\nSection\nMarks ✔α�\nLabel\tUnits\tNotes\n"
        "A|B\t\tline 1 line 2 <end>\nmerged\t\t17\nAfter\n"
    )
    invoke(exe, "layout.docx", "word14.md")
    md = Path("word14.md").read_text()
    assert md == (
        "### Chapter one\n\n#### Section\n\nMarks ✔α�\n\n"
        "| Label | Units | Notes |\n| --- | --- | --- |\n"
        "| A\\|B |  | line 1<br>line 2<br>\\<end\\> |\n"
        "| merged |  | 17 |\n\nAfter\n\n"
    ), md
    rewrite(
        "layout.docx",
        "bad-span.docx",
        "word/document.xml",
        lambda raw: raw.replace(
            b'w:gridSpan w:val="2"', b'w:gridSpan w:val="99999999"'
        ),
    )
    invoke(exe, "bad-span.docx", "invalid-table.md", code=5)
    assert not Path("invalid-table.md").exists()


def nested(exe):
    document = docx.Document()
    style = document.styles.add_style("Cycle", WD_STYLE_TYPE.PARAGRAPH)
    style.base_style = style
    document.add_paragraph("Outside", style=style)
    outer = document.add_table(rows=2, cols=2)
    outer.cell(0, 0).text = "Product"
    outer.cell(0, 1).text = "Details"
    outer.cell(1, 0).text = "Adapter"
    cell = outer.cell(1, 1)
    cell.text = "Available"
    inner = cell.add_table(rows=1, cols=2)
    inner.cell(0, 0).text = "short"
    inner.cell(0, 1).text = "long"
    cell.add_paragraph("limited stock")
    document.save("nested.docx")
    invoke(exe, "nested.docx", "nested14.md")
    assert Path("nested14.md").read_text() == (
        "Outside\n\n| Product | Details |\n| --- | --- |\n"
        "| Adapter | Available<br>short<br>long<br>limited stock |\n\n"
    )


def slides(exe):
    presentation = pptx.Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    table = slide.shapes.add_table(
        2, 2, Inches(1), Inches(1), Inches(5), Inches(2)
    ).table
    table.cell(0, 0).text = "Key"
    table.cell(0, 1).text = "Value"
    table.cell(1, 1).text = "A\nB"
    presentation.save("table-deck.pptx")
    invoke(exe, "table-deck.pptx", "slides14.txt")
    assert Path("slides14.txt").read_text() == "Slide 1\nKey\tValue\n\tA B\n\n"
    invoke(exe, "table-deck.pptx", "slides14.md")
    assert Path("slides14.md").read_text() == (
        "## Slide 1\n\n| Key | Value |\n| --- | --- |\n|  | A<br>B |\n\n"
    )


def run(exe):
    worksheets(exe)
    word(exe)
    nested(exe)
    slides(exe)
    print(
        "Worksheet selection, Office tables, heading inheritance and symbol mapping OK"
    )
