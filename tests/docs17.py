"""Office document interchange and PDF text operators that switch fonts."""

import json
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import docx
from docx.enum.text import WD_BREAK
import pptx
from pptx.util import Inches

from odf15 import package
from pdf14 import stream


def documents(exercise, convert):
    doc = docx.Document()
    doc.add_heading("Chapter <1>", 2)
    doc.add_paragraph("  日本語   test\tX\nY")
    table = doc.add_table(rows=2, cols=3)
    table.cell(0, 0).merge(table.cell(0, 1)).text = "Price & qty"
    table.cell(1, 2).text = "Last"
    doc.add_paragraph("Before").add_run().add_break(WD_BREAK.PAGE)
    doc.add_heading("After", 3)
    doc.save("chapter17.docx")
    exercise("chapter17.docx", "chapter17.odt")
    with zipfile.ZipFile("chapter17.odt") as z:
        assert (
            z.infolist()[0].filename == "mimetype"
            and z.infolist()[0].compress_type == 0
        )
        assert z.read("mimetype") == b"application/vnd.oasis.opendocument.text"
        tree = ET.fromstring(z.read("content.xml"))
        assert len(tree.findall(".//{*}h")) == 2
        assert len(tree.findall(".//{*}table-row")) == 2
    html = ET.fromstring(exercise("chapter17.odt", "chapter17.html"))
    assert html.findtext("body/h2") == "Chapter <1>"
    assert html.findtext("body/p") == "  日本語   test\tX\nY"
    assert [c.findtext("p", "") for c in html.findall(".//td")] == [
        "Price & qty",
        "",
        "",
        "",
        "",
        "Last",
    ]
    assert html.find("body/hr") is not None and html.findtext("body/h3") == "After"
    exercise("chapter17.odt", "word17.docx")
    returned = docx.Document("word17.docx")
    assert returned.paragraphs[0].style.name == "Heading 2"
    assert returned.paragraphs[-1].style.name == "Heading 3"
    assert returned.paragraphs[1].text == "  日本語   test\tX\nY"
    assert returned.tables[0].cell(1, 2).text == "Last"
    assert exercise("word17.docx", "word17.txt").count(b"\f") == 1
    plain = "Résumé  1\n\tSecond line\n"
    Path("plain17.txt").write_text(plain)
    exercise("plain17.txt", "plain17.odt")
    assert exercise("plain17.odt", "seen17.txt").decode() == plain
    Path("control17.txt").write_bytes(b"bad\x01")
    convert("control17.txt", "control17.odt", 5)
    assert not Path("control17.odt").exists()
    try:
        from odf import text, teletype
        from odf.opendocument import load
    except ImportError:
        return
    odt = load("chapter17.odt")
    assert [teletype.extractText(h) for h in odt.getElementsByType(text.H)] == [
        "Chapter <1>",
        "After",
    ]


def decks(exercise, convert):
    deck = pptx.Presentation()
    for label in ["First", "Second"]:
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        slide.shapes.add_textbox(Inches(1), Inches(1), Inches(3), Inches(1)).text = (
            label
        )
        slide.shapes.add_table(
            1, 1, Inches(1), Inches(3), Inches(3), Inches(1)
        ).table.cell(0, 0).text = "Cell"
        slide.notes_slide.notes_text_frame.text = "Private"
    deck.save("deck17.pptx")
    exercise("deck17.pptx", "deck17.docx")
    word = docx.Document("deck17.docx")
    assert [p.text for p in word.paragraphs if p.text.strip()] == [
        "Slide 1",
        "First",
        "Slide 2",
        "Second",
    ]
    assert len(word.tables) == 2 and word.tables[0].cell(0, 0).text == "Cell"
    exercise("deck17.pptx", "deck17.odt")
    txt = exercise("deck17.odt", "deck17.txt").decode()
    assert txt == "Slide 1\nFirst\nCell\n\fSlide 2\nSecond\nCell\n"
    package(
        "slides17.odp",
        '<draw:page><draw:frame presentation:class="title"><draw:text-box><text:p>&lt;script&gt;</text:p></draw:text-box></draw:frame>'
        "<presentation:notes><text:p>private</text:p></presentation:notes></draw:page>"
        "<draw:page><draw:frame><draw:text-box><text:p>End</text:p></draw:text-box></draw:frame></draw:page>",
        "presentation",
    )
    html = ET.fromstring(exercise("slides17.odp", "slides17.html"))
    assert [x.findtext("h1") for x in html.findall("body/section")] == [
        "Slide 1",
        "Slide 2",
    ]
    assert html.findtext(".//h3") == "<script>" and not html.findall(".//script")
    assert "private" not in "".join(html.itertext())
    exercise("slides17.odp", "slides17.docx")
    assert docx.Document("slides17.docx").paragraphs[-1].text == "End"
    package("bad17.odt", "<text:p>Private</text:p>", encrypted=True)
    convert("bad17.odt", "no17.docx", 5)
    assert not Path("no17.docx").exists()


def mixed_pdf(path, content):
    cmap = b"""begincmap
1 begincodespacerange <00> <ff> endcodespacerange
1 beginbfchar <41> <03B1> endbfchar
endcmap"""
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Resources << /Font << /W 4 0 R /M 5 0 R /C 6 0 R /D 7 0 R >> >> /Contents 8 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /MacRomanEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /ToUnicode 9 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding << /BaseEncoding /WinAnsiEncoding /Differences [65 /Euro] >> >>",
        stream(content),
        stream(cmap),
    ]
    raw = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(raw))
        raw.extend(b"%d 0 obj\n" % i + obj + b"\nendobj\n")
    start = len(raw)
    raw.extend(b"xref\n0 10\n0000000000 65535 f \n")
    for off in offsets:
        raw.extend(b"%010d 00000 n \n" % off)
    raw.extend(b"trailer\n<< /Root 1 0 R /Size 10 >>\nstartxref\n%d\n%%%%EOF\n" % start)
    Path(path).write_bytes(raw)


def fonts(exercise, convert):
    content = rb"BT 10 90 Td /W 12 Tf (A\200) Tj /M 12 Tf <80> Tj /C 10 Tf [<41>] TJ /D 12 Tf (A) Tj /W 12 Tf (A) Tj ET"
    mixed_pdf("fonts17.pdf", content)
    expected = "A€Äα€A\n"
    assert exercise("fonts17.pdf", "fonts17.txt").decode() == expected + "\f"
    assert json.loads(exercise("fonts17.pdf", "fonts17.json")) == [
        {"page": 1, "text": expected}
    ]
    mixed_pdf("badfonts17.pdf", content.replace(b"/D 12", b"/Unknown 12"))
    convert("badfonts17.pdf", "fail17.txt", 5)
    assert not Path("fail17.txt").exists()


def check(exercise, convert):
    documents(exercise, convert)
    decks(exercise, convert)
    fonts(exercise, convert)
    print(
        "ODT and DOCX paragraphs, table grids, slide sections, page breaks and PDF font switches OK"
    )
