"""Exercise standalone HTML, explicit pagination, slide geometry and PDF glyph overrides."""

import json
from pathlib import Path
from xml.etree import ElementTree as ET

import docx
import pptx
from docx.enum.text import WD_BREAK
from pptx.util import Inches

from office import rewrite
from pdf14 import stream


def word(exercise, convert):
    doc = docx.Document()
    doc.add_heading("A&B", 2)
    para = doc.add_paragraph("before")
    para.add_run().add_break(WD_BREAK.PAGE)
    para.add_run("<script>test</script>")
    doc.add_paragraph("new").paragraph_format.page_break_before = True
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).merge(table.cell(0, 1)).text = "Merged"
    table.cell(1, 1).add_table(rows=1, cols=1).cell(0, 0).text = "inside"
    doc.save("manual.docx")
    root = ET.fromstring(exercise("manual.docx", "manual.html"))
    pages = root.findall("body/section")
    assert [p.get("data-page") for p in pages] == ["1", "2", "3"]
    assert pages[0].findtext("h2") == "A&B"
    assert pages[0].findtext("p") == "before"
    assert not root.findall(".//script")
    assert pages[1].findtext("p") == "<script>test</script>"
    assert pages[2].findtext("p") == "new"
    assert pages[2].find("table/tr/td").get("colspan") == "2"
    assert pages[2].findtext("table/tr/td/table/tr/td/p") == "inside"
    assert exercise("manual.docx", "manual.txt").count(b"\f") == 2
    assert exercise("manual.docx", "manual.md").count(b"---\n\n") == 2
    rewrite(
        "manual.docx",
        "span15.docx",
        "word/document.xml",
        lambda raw: raw.replace(b'w:gridSpan w:val="2"', b'w:gridSpan w:val="50000"'),
    )
    convert("span15.docx", "span15.html", 5)
    assert not Path("span15.html").exists()


def slides(exercise, convert):
    deck = pptx.Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    slide.shapes.add_textbox(Inches(2), Inches(1), Inches(3), Inches(1)).text = (
        "Hello & hi"
    )
    slide.shapes.add_table(1, 1, Inches(1), Inches(3), Inches(3), Inches(2)).table.cell(
        0, 0
    ).text = "Cell"
    slide = deck.slides.add_slide(deck.slide_layouts[0])
    slide.shapes.title.text = "Title"
    slide.notes_slide.notes_text_frame.text = "Private"
    deck.save("shape15.pptx")
    root = ET.fromstring(exercise("shape15.pptx", "shape15.html"))
    first, second = root.findall("body/section")
    assert first.get("data-slide") == "1"
    assert first.find("div").get("class") == "stage layout"
    assert "--x:calc(100% * 1828800 / 9144000)" in first.find("div/div").get("style")
    assert first.findtext("div/div/p") == "Hello & hi"
    assert first.findtext(".//td/p") == "Cell"
    assert second.find("div").get("class") == "stage"
    assert second.findtext(".//h2") == "Title"
    assert "Private" not in "".join(root.itertext())
    empty = pptx.Presentation()
    empty.slides.add_slide(empty.slide_layouts[6])
    empty.save("empty15.pptx")
    convert("empty15.pptx", "empty15.html", 6)
    assert not Path("empty15.html").exists()


def glyph_pdf(path, differences):
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Resources << /Font << /F 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding << /BaseEncoding /WinAnsiEncoding /Differences 6 0 R >> >>",
        stream(b"BT /F 12 Tf 25 100 Td (ABC <img>) Tj ET"),
        differences,
    ]
    raw = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objs, 1):
        offsets.append(len(raw))
        raw.extend(b"%d 0 obj\n" % i + obj + b"\nendobj\n")
    start = len(raw)
    raw.extend(b"xref\n0 7\n0000000000 65535 f \n")
    for off in offsets:
        raw.extend(b"%010d 00000 n \n" % off)
    raw.extend(b"trailer\n<< /Root 1 0 R /Size 7 >>\nstartxref\n%d\n%%%%EOF\n" % start)
    Path(path).write_bytes(raw)


def check(exercise, convert):
    word(exercise, convert)
    slides(exercise, convert)
    src = "glyph15.pdf"
    glyph_pdf(src, b"[65 /Euro /uni03B1 /u1F680]")
    expected = "€α🚀 <img>\n"
    root = ET.fromstring(exercise(src, "glyph15.html"))
    assert root.findtext("body/section/pre") == expected
    assert not root.findall(".//img")
    assert json.loads(exercise(src, "glyph15.json")) == [{"page": 1, "text": expected}]
    for bad in [
        b"[65 /unknown]",
        b"[65 /uniD800]",
        b"[255 /A /B]",
        b"[/Euro]",
        b"[65 /A 65 /B]",
    ]:
        glyph_pdf("invalid15.pdf", bad)
        convert("invalid15.pdf", "invalid15.html", 5)
        assert not Path("invalid15.html").exists()
    print(
        "Document HTML, Word forced pages, slide coordinates and custom PDF glyphs OK"
    )
