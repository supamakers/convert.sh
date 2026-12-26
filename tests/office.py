"""Independent Office writers supply realistic packages for the native reader."""

import csv
import io
import json
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import docx
import openpyxl
import pptx
import xlsxwriter
from pptx.util import Inches


def rewrite(source, output, member, transform):
    with zipfile.ZipFile(source) as original, zipfile.ZipFile(output, "w") as new:
        for entry in original.infolist():
            raw = original.read(entry)
            new.writestr(entry, transform(raw) if entry.filename == member else raw)


def documents(exercise, convert):
    doc = docx.Document()
    doc.add_heading("Focus & scope", level=2)
    para = doc.add_paragraph("Hello ")
    para.add_run("世界").bold = True
    para.add_run("\n<test> [link](x)")
    doc.add_table(rows=1, cols=1).cell(0, 0).text = "in table"
    doc.save("report.docx")
    assert (
        exercise("report.docx", "report.txt").decode()
        == "Focus & scope\nHello 世界\n<test> [link](x)\nin table\n"
    )
    md = exercise("report.docx", "report.md").decode()
    assert md.startswith(r"## Focus \& scope") and r"\<test\> \[link\]\(x\)" in md
    docx.Document().save("empty.docx")
    assert convert("empty.docx", "empty.txt", 6)["status"] == "no_usable_text"
    assert not Path("empty.txt").exists()
    rewrite(
        "report.docx",
        "broken.docx",
        "word/document.xml",
        lambda raw: raw.replace(b"</w:body>", b"</w:bad>"),
    )
    convert("broken.docx", "broken.txt", 5)

    deck = pptx.Presentation()
    for title in ["Alpha", "Beta"]:
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        slide.shapes.add_textbox(Inches(1), Inches(1), Inches(3), Inches(1)).text = (
            title
        )
        slide.notes_slide.notes_text_frame.text = "Private notes"
    deck.save("original.pptx")

    def reverse(raw):
        root = ET.fromstring(raw)
        seq = root.find("{*}sldIdLst")
        seq[:] = list(reversed(seq))
        return ET.tostring(root)

    rewrite("original.pptx", "slides.pptx", "ppt/presentation.xml", reverse)
    assert (
        exercise("slides.pptx", "slides.txt") == b"Slide 1\nBeta\n\nSlide 2\nAlpha\n\n"
    )
    assert (
        exercise("slides.pptx", "slides.md")
        == b"## Slide 1\n\nBeta\n\n## Slide 2\n\nAlpha\n\n"
    )
    rewrite(
        "slides.pptx",
        "outside.pptx",
        "ppt/_rels/presentation.xml.rels",
        lambda raw: raw.replace(
            b'Target="slides/',
            b'TargetMode="External" Target="https://invalid.example/',
        ),
    )
    convert("outside.pptx", "outside.txt", 5)
    print("DOCX paragraphs, Markdown escapes, PPTX ordering and malformed parts OK")


def workbook(exercise, convert):
    Path("input.txt").write_text("A & B\n日本語\t<123>\n")
    exercise("input.txt", "written.docx")
    document = docx.Document("written.docx")
    assert [p.text for p in document.paragraphs] == ["A & B", "日本語\t<123>"]
    assert exercise("written.docx", "returned.txt") == Path("input.txt").read_bytes()
    data = [
        ["id", "memo", "more"],
        ["0007", " a,b & <hi>\t", "=1+1"],
        ["九", "two\nlines", ""],
    ]
    for ext, delimiter in [("csv", ","), ("tsv", "\t")]:
        src = "content." + ext
        with open(src, "w", newline="") as f:
            csv.writer(f, delimiter=delimiter).writerows(data)
        name = ext + ".xlsx"
        exercise(src, name)
        with zipfile.ZipFile(name) as z:
            assert z.testzip() is None
        sheet = openpyxl.load_workbook(name).active
        assert list(sheet.values) == list(map(tuple, data)), list(sheet.values)
        assert sheet["C2"].data_type == "s"
        result = exercise(name, "again." + ext)
        assert (
            list(csv.reader(io.StringIO(result.decode()), delimiter=delimiter)) == data
        )
    lines = exercise("csv.xlsx", "rows.jsonl").decode().splitlines()
    assert [json.loads(x) for x in lines] == [
        dict(zip(data[0], row)) for row in data[1:]
    ]
    with xlsxwriter.Workbook("multi.xlsx") as book:
        one = book.add_worksheet("Å & 1")
        one.write_string("A1", "00023")
        one.write_boolean("C1", True)
        one.write_formula("B3", "=10+1", None, 11)
        one.write_rich_string("A4", "Hello ", book.add_format({"bold": True}), "again")
        hidden = book.add_worksheet("other")
        hidden.hide()
        hidden.write("A1", 123.456)
    result = json.loads(exercise("multi.xlsx", "sheets.json"))
    assert result == {
        "sheets": [
            {
                "name": "Å & 1",
                "rows": [
                    ["00023", "", "TRUE"],
                    ["", "", ""],
                    ["", "11", ""],
                    ["Hello again", "", ""],
                ],
            },
            {"name": "other", "rows": [["123.456"]]},
        ]
    }, result
    for ext in ["csv", "tsv", "jsonl"]:
        assert convert("multi.xlsx", "multi." + ext, 5)["status"] == "multiple_sheets"
        assert not Path("multi." + ext).exists()
    empty_row = openpyxl.Workbook()
    empty_row.active["A1"] = "key"
    empty_row.active["A3"] = "tail"
    empty_row.save("empty-row.xlsx")
    assert [
        json.loads(v)
        for v in exercise("empty-row.xlsx", "empty-row.jsonl").splitlines()
    ] == [{"key": ""}, {"key": "tail"}]
    sparse = openpyxl.Workbook()
    sparse.active["B2"] = "123"
    sparse.active["A3"] = "café"
    sparse.save("sparse.xlsx")
    assert exercise("sparse.xlsx", "sparse.csv") == b",\n,123\ncaf\xc3\xa9,\n"
    sparse.active["C3"] = "=1+2"
    sparse.save("formula.xlsx")
    assert convert("formula.xlsx", "formula.json", 5)["status"] == "uncached_formula"
    sparse.active["XFD100000"] = "sparse"
    sparse.active["C3"] = None
    sparse.save("huge.xlsx")
    assert convert("huge.xlsx", "huge.csv", 5)["status"] == "office_limit"
    for value in ["a,b\n1", "a\x01", "a" * 32768]:
        Path("wrong.csv").write_text(value)
        convert("wrong.csv", "bad.xlsx", 5)
        assert not Path("bad.xlsx").exists()
    print(
        "XLSX read/write, sparse cells, shared strings, formulas, hidden sheets and DOCX write OK"
    )
