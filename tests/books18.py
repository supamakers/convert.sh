"""Exercise rich document exports with independent readers and hostile input."""

import io
from pathlib import Path
import shutil
import subprocess
from xml.etree import ElementTree as ET
import zipfile

import docx
import pptx
from odf15 import package
from kindle18 import check_kindle


def check(exercise, convert):
    Path("source18.html").write_text(
        """<!DOCTYPE HTML>
    <HTML><head><title>OMIT</title><style>OMIT</style></head>
    <body><H1 title="1 > 0">First &amp; &#x1f31f;</H1>
    <p>Seaside <strong>bold</strong> and <i>italic</i>.<br>Caf&eacute; &copy; 2026
    <script>if(a < b) {document.write('OMIT')}</script>
    <p hidden>OMIT</p><div aria-hidden='true'>OMIT</div><span style="display: none">OMIT</span>
    <template><span>OMIT</span></template>
    <h1>Second</h1><ol start=3><li>Third<li>Fourth</ol>
    <p><a href="file:///OMIT">safe</a> <img src='https://example.invalid/OMIT' alt='Sun &amp; sea'>
    <table><tr><td>A</td><td>B</td></tr></table></body></HTML>"""
    )
    Path("source18.rtf").write_bytes(
        rb"{\rtf1\ansi\ansicpg1252\uc1{\fonttbl{\f0 OMIT;}}{\*\unknown OMIT}"
        rb"{\pict\bin5 }{}{\}\outlinelevel0 First\par\pard Seaside {\b bold} and {\i italic}."
        rb"\line Caf\'e9 \u-10180?\u-8417? \uc2\u9731\'3f? \{braces\} \\ "
        rb"{\field{\*\fldinst HYPERLINK OMIT}{\fldrslt safe}}{\v OMIT}\par}"
    )
    Path("source18.md").write_text(
        "# First\n\nSeaside **bold** and *italic*.\n\nliteral &amp; text\n"
    )
    Path("source18.txt").write_text("Seaside 🙂 écrit 日本語\n<foo> {braces} \\tab\n")
    word = docx.Document()
    word.add_heading("Seaside", 1)
    word.save("source18.docx")
    slides = pptx.Presentation()
    slide = slides.slides.add_slide(slides.slide_layouts[6])
    slide.shapes.add_textbox(1, 1, 10000, 10000).text = "Seaside"
    slides.save("source18.pptx")
    package("source18.odt", "<text:p>Seaside</text:p>")
    package(
        "source18.odp",
        "<draw:page><draw:frame><draw:text-box><text:p>Seaside</text:p></draw:text-box></draw:frame></draw:page>",
        "presentation",
    )

    def check_route(src, dst):
        name = f"out18-{src}.{dst}"
        raw = exercise(f"source18.{src}", name)
        if dst in ("docx", "odt", "epub"):
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                assert archive.testzip() is None
                raw = b"".join(
                    archive.read(key)
                    for key in archive.namelist()
                    if key.endswith((".xml", ".xhtml", ".opf"))
                )
                if dst == "epub" and src == "html":
                    assert archive.read("mimetype") == b"application/epub+zip"
                    assert (
                        len(
                            ET.fromstring(archive.read("EPUB/book.opf")).findall(
                                ".//{*}itemref"
                            )
                        )
                        == 2
                    )
                    assert (
                        ET.fromstring(archive.read("EPUB/text.xhtml")).findtext(
                            ".//{*}strong"
                        )
                        == "bold"
                    )
        if dst == "docx":
            paras = docx.Document(name).paragraphs
            assert paras[0].style.name == "Heading 1"
            assert any(
                r.bold and r.text.strip() == "bold" for p in paras for r in p.runs
            )
            assert any(
                r.italic and r.text.strip() == "italic" for p in paras for r in p.runs
            )
        if dst == "fb2":
            assert ET.fromstring(raw).find(".//{*}body") is not None
        if dst == "html":
            assert ET.fromstring(raw).find("body") is not None
        assert b"Seaside" in raw and b"OMIT" not in raw, (src, dst, raw[:240])
        if src == "html" and dst in ("epub", "fb2"):
            Path("source18." + dst).write_bytes(Path(name).read_bytes())

    for src in ("html", "rtf"):
        for dst in ("txt", "md", "html", "docx", "odt", "epub", "fb2", "rtf"):
            if src != dst:
                check_route(src, dst)
    for dst in ("txt", "docx", "odt", "fb2", "rtf"):
        check_route("md", dst)
    for dst in ("html", "rtf"):
        check_route("txt", dst)
    for src in ("docx", "odt", "pptx", "odp"):
        for dst in ("epub", "fb2", "rtf"):
            check_route(src, dst)
    for src in ("epub", "fb2"):
        for dst in ("odt", "rtf"):
            check_route(src, dst)

    text = Path("out18-html.txt").read_text()
    assert text.startswith("First & 🌟\nSeaside bold and italic.\nCafé © 2026"), repr(
        text
    )
    assert "3. Third\n4. Fourth\n" in text and "Sun & sea" in text and "A\tB" in text
    markdown = Path("out18-html.md").read_text()
    assert (
        markdown.startswith("# First")
        and "**bold**" in markdown
        and "*italic*" in markdown
    )
    rtf = Path("out18-rtf.txt").read_text()
    assert "Café 🌟 ☃ {braces} \\ safe" in rtf, repr(rtf)
    expected = Path("source18.txt").read_bytes()
    assert exercise("out18-txt.rtf", "rtf18.txt") == expected
    if shutil.which("textutil"):
        reference = subprocess.check_output(
            ["textutil", "-convert", "txt", "-stdout", "out18-txt.rtf"], timeout=15
        )
        assert reference.strip() == expected.strip(), reference

    bad = [
        rb"{\rtf1 broken",
        rb"{\rtf1 bad}x",
        rb"{\rtf1\bin999 x}",
        rb"{\rtf1\u-8417?}",
        rb"{\rtf1\'xx}",
        rb"{\rtf1\ansicpg932 x}",
        b"{\\rtf1" + b"{" * 140 + b"x" + b"}" * 141,
    ]
    for ext, fixtures in [
        ("rtf", bad),
        ("html", [b"<script>broken", b"<b>invalid\xff", b"<i>" * 140 + b"too deep"]),
    ]:
        for data in fixtures:
            Path("failed18." + ext).write_bytes(data)
            convert("failed18." + ext, "failed18.docx", 5)
            assert not Path("failed18.docx").exists()
    Path("blank18.html").write_text("<script>nothing</script>")
    convert("blank18.html", "blank18.txt", 6)
    assert not Path("blank18.txt").exists()
    print(
        "37 rich document routes, Unicode RTF, HTML visibility, style and malformed cases OK"
    )
    check_kindle(exercise, convert)
