"""Read both ebook containers independently and verify safe artwork interchange."""

import base64
import io
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from PIL import Image


def check(exercise, convert):
    def interchange(src, dst):
        payload = exercise(src, dst)
        info = convert(src, "copy-" + dst)
        assert "body images" in info["note"]
        return payload

    source = Image.new("RGBA", (19, 23), (1, 42, 211, 123))
    buf = io.BytesIO()
    source.save(buf, format="PNG")
    png = base64.encodebytes(buf.getvalue()).decode()
    xml = f"""<FictionBook xmlns:l="http://www.w3.org/1999/xlink">
      <description><title-info><author><first-name>A.</first-name><last-name>Writer</last-name></author>
      <book-title>Stories &amp; pictures</book-title><lang>en-GB</lang></title-info>
      <document-info><author><nickname>omit</nickname></author></document-info></description>
      <body><section><title><p>Book &amp; pen</p></title>
      <p>One &lt; two <image l:href="#art" alt="a &quot;quote&quot;"/> then <strong>three</strong>.</p>
      <image l:href="https://example.invalid/omit"/>
      <image l:href="#bad"/>
      <image l:href="#art" hidden="yes"/>
      </section>
      <section><title><p>Again</p></title><image l:href="#art" alt="second"/></section>
      </body>
      <binary id="art" content-type="image/png">{png}</binary>
      <binary id="unused" content-type="image/png">{png}</binary>
      <binary id="bad" content-type="image/png">%%%%</binary>
      </FictionBook>"""
    Path("art17.fb2").write_text(xml)
    interchange("art17.fb2", "art17.epub")
    with zipfile.ZipFile("art17.epub") as z:
        assert z.testzip() is None
        opf = ET.fromstring(z.read("EPUB/book.opf"))
        assert opf.find(".//{*}title").text == "Stories & pictures"
        assert opf.find(".//{*}creator").text == "A. Writer"
        assert opf.find(".//{*}language").text == "en-GB"
        assert len(opf.findall(".//{*}itemref")) == 2
        images = opf.findall('.//{*}item[@media-type="image/png"]')
        assert len(images) == 1
        href = images[0].attrib["href"]
        assert [n for n in z.namelist() if n.endswith(".png")] == ["EPUB/" + href]
        pixels = Image.open(io.BytesIO(z.read("EPUB/" + href)))
        assert pixels.convert("RGBA").tobytes() == source.tobytes()
        for chapter, alt in [("text.xhtml", 'a "quote"'), ("text2.xhtml", "second")]:
            body = ET.fromstring(z.read("EPUB/" + chapter))
            refs = body.findall(".//{*}img")
            assert len(refs) == 1
            assert refs[0].attrib == {"src": href, "alt": alt}
            if chapter == "text.xhtml":
                assert body.find(".//{*}strong").text == "three"
                assert refs[0].tail == " then "
    raw = interchange("art17.epub", "again17.fb2")
    fb = ET.fromstring(raw)
    assert b"omit" not in raw
    assert fb.find(".//{*}book-title").text == "Stories & pictures"
    assert fb.find(".//{*}nickname").text == "A. Writer"
    assert fb.find(".//{*}lang").text == "en-GB"
    images = fb.findall(".//{*}image")
    binary = fb.findall("./{*}binary")
    assert len(images) == 2 and len(binary) == 1
    assert images[0].attrib["alt"] == 'a "quote"'
    assert images[0].tail == " then three."
    for image in images:
        assert (
            image.attrib["{http://www.w3.org/1999/xlink}href"]
            == "#" + binary[0].attrib["id"]
        )
    pixels = Image.open(io.BytesIO(base64.b64decode(binary[0].text, validate=True)))
    assert pixels.convert("RGBA").tobytes() == source.tobytes()
    assert (
        exercise("again17.fb2", "round17.txt").decode()
        == "Book & pen\nOne < two  then three.\nAgain\n"
    )
    # A ZIP member alone does not authorize embedding. Require an OPF
    # declaration, a local path, and a visible image in the spine.
    with zipfile.ZipFile("art17.epub") as src, zipfile.ZipFile(
        "hidden17.epub", "w"
    ) as dst:
        for entry in src.namelist():
            data = src.read(entry)
            if entry == "EPUB/text.xhtml":
                unsafe = f"""<div aria-hidden="true"><img src="{href}" alt="omit"/></div>
                    <object><img src="{href}" alt="omit"/></object>
                    <img src="undeclared.png" alt="omit"/>
                    <img src="https://example.invalid/{href}" alt="omit"/>
                    <img src="../../EPUB/{href}" alt="omit"/>"""
                data = data.replace(b"</body>", unsafe.encode() + b"</body>")
            dst.writestr(entry, data)
        dst.writestr("EPUB/undeclared.png", buf.getvalue())
    safe = exercise("hidden17.epub", "hidden17.fb2")
    assert b"omit" not in safe
    assert len(ET.fromstring(safe).findall(".//{*}image")) == 2
    Path("duplicate17.fb2").write_text(xml.replace('id="bad"', 'id="art"'))
    convert("duplicate17.fb2", "duplicate17.epub", 5)
    assert not Path("duplicate17.epub").exists()
    print(
        "EPUB ↔ FB2 artwork, references, alt text, inline positions and deduplication OK"
    )
