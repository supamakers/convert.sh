"""Cross-reader checks for FictionBook conversions and inline EPUB artwork."""

import base64
import io
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from docx import Document
from PIL import Image


def check(exercise, convert):
    plain = "Nín hǎo & <script>text</script>\n\n日本語\n"
    Path("story16.txt").write_text(plain)
    generated = ET.fromstring(exercise("story16.txt", "generated16.fb2"))
    assert generated.find(".//{*}script") is None
    assert generated.find(".//{*}empty-line") is not None
    assert exercise("generated16.fb2", "round16.txt").decode() == plain
    exercise("generated16.fb2", "round16.docx")
    assert [p.text for p in Document("round16.docx").paragraphs] == plain.splitlines()

    img = Image.new("RGBA", (39, 17), (0, 88, 127, 103))
    picture = io.BytesIO()
    img.save(picture, format="PNG")
    with zipfile.ZipFile("art16.epub", "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr(
            "META-INF/container.xml",
            '<container><rootfiles><rootfile full-path="O/content.opf"/></rootfiles></container>',
        )
        z.writestr(
            "O/content.opf",
            """<package xmlns:dc="http://purl.org/dc/elements/1.1/">
          <metadata><dc:title>Paper &amp; ink</dc:title><dc:language>en</dc:language>
          <dc:creator>A. Example</dc:creator></metadata>
          <manifest><item id="one" media-type="application/xhtml+xml" href="Text/first.xhtml"/>
          <item id="two" media-type="application/xhtml+xml" href="Text/last.xhtml"/>
          <item id="image" media-type="image/png" href="Images/art%20work.png"/>
          <item id="bad" media-type="image/png" href="Images/bad.png"/>
          </manifest><spine><itemref idref="one"/><itemref idref="two"/></spine></package>""",
        )
        z.writestr(
            "O/Text/first.xhtml",
            """<html><body><h1>Introduction</h1>
          <p>Read &amp; enjoy.</p>
          <img src="../Images/art%20work.png" onload="omit" alt="a &quot;quote&quot; &amp; text"/>
          <img src="../Images/undeclared.png"/>
          <img src="../Images/bad.png"/><img src="https://example.invalid/omit"/>
          <img src="../../../O/Images/art%20work.png"/>
          <img src="data:image/png;base64,omit"/>
          </body></html>""",
        )
        z.writestr(
            "O/Text/last.xhtml",
            '<html><body><h1>Second</h1><p>Finish.</p><img src="../Images/art%20work.png"/></body></html>',
        )
        z.writestr("O/Images/art work.png", picture.getvalue())
        z.writestr("O/Images/undeclared.png", picture.getvalue())
        z.writestr("O/Images/bad.png", '<svg onload="omit"/>')
    markup = exercise("art16.epub", "art16.html")
    assert b"omit" not in markup
    html = ET.fromstring(markup)
    images = html.findall(".//img")
    assert len(images) == 2
    assert images[0].attrib["alt"] == 'a "quote" & text'
    for node in images:
        start, data = node.attrib["src"].split(",", 1)
        assert start == "data:image/png;base64"
        decoded = Image.open(io.BytesIO(base64.b64decode(data, validate=True)))
        assert decoded.format == "PNG" and decoded.size == img.size
        assert decoded.convert("RGBA").tobytes() == img.tobytes()

    fb = ET.fromstring(exercise("art16.epub", "round16.fb2"))
    assert fb.find(".//{*}book-title").text == "Paper & ink"
    assert fb.find(".//{*}nickname").text == "A. Example"
    assert fb.find(".//{*}lang").text == "en"
    assert len(fb.findall(".//{*}section")) == 2
    expected = "Introduction\nRead & enjoy.\nSecond\nFinish.\n"
    assert exercise("round16.fb2", "round16-back.txt").decode() == expected
    exercise("round16.fb2", "back16.epub")
    assert exercise("back16.epub", "back16.txt").decode() == expected

    Path("source16.fb2").write_text(
        """<FictionBook><body>
    <section><title><p>Part one</p></title><p>First.</p></section>
    <section><title><p>Part two</p></title><p>Second.</p></section>
    </body></FictionBook>"""
    )
    exercise("source16.fb2", "two16.epub")
    with zipfile.ZipFile("two16.epub") as book:
        assert book.testzip() is None
        spine = ET.fromstring(book.read("EPUB/book.opf"))
        assert len(spine.findall(".//{*}itemref")) == 2
    Path("bad16.txt").write_bytes(b"bad\0input")
    convert("bad16.txt", "bad16.fb2", 5)
    assert not Path("bad16.fb2").exists()
    print("EPUB raster assets, FB2 chapter and metadata interchange, TXT and DOCX OK")
    payload = base64.encodebytes(picture.getvalue()).decode("ascii")
    art = f"""<FictionBook xmlns:l="http://www.w3.org/1999/xlink">
      <body><section><image l:href="#art" alt="My cover"/>
      <image l:href="https://example.invalid"/>
      <image l:href="#bad"/><image l:href="#unsupported"/>
      </section></body>
      <binary id="art" content-type="image/png">{payload}</binary>
      <binary id="bad" content-type="image/png">%%%%</binary>
      <binary id="unsupported" content-type="image/svg+xml">{payload}</binary>
      </FictionBook>"""
    Path("art16.fb2").write_text(art)
    artpage = ET.fromstring(exercise("art16.fb2", "story-art16.html"))
    inline = artpage.findall(".//img")
    assert len(inline) == 1 and inline[0].attrib["alt"] == "My cover"
    data = inline[0].attrib["src"].split(",")[1]
    assert (
        Image.open(io.BytesIO(base64.b64decode(data))).convert("RGBA").tobytes()
        == img.tobytes()
    )
    Path("duplicates16.fb2").write_text(art.replace('id="bad"', 'id="art"'))
    convert("duplicates16.fb2", "duplicates16.html", 5)
    assert not Path("duplicates16.html").exists()
    print("FB2 embedded PNG body artwork and duplicate ID checks OK")
