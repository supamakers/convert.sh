"""Check native standalone MOBI 6 output, including PalmDB record boundaries."""

from pathlib import Path
import shutil
import struct
import subprocess
from xml.etree import ElementTree as ET
import zipfile

import docx
import pptx

from kindle18 import header, palm
from legacy18 import word, slidefile
from odf15 import package


def parse_book(raw):
    assert raw[60:68] == b"BOOKMOBI"
    count = struct.unpack_from(">H", raw, 76)[0]
    pairs = [struct.unpack_from(">II", raw, 78 + 8 * i) for i in range(count)]
    offsets = [x[0] for x in pairs] + [len(raw)]
    assert offsets[0] == 80 + 8 * count and offsets == sorted(set(offsets))
    assert len(set(x[1] for x in pairs)) == count
    records = [raw[a:b] for a, b in zip(offsets, offsets[1:])]
    h = records[0]
    compression, unused, length, n, block, encryption = struct.unpack_from(">HHIHHH", h)
    assert n + 4 == count and (compression, unused, block, encryption) == (
        1,
        0,
        4096,
        0,
    )
    assert struct.unpack_from(">4sIII", h, 16) == (b"MOBI", 232, 2, 65001)
    assert struct.unpack_from(">I", h, 36) == (6,)
    assert struct.unpack_from(">I", h, 80) == (n + 1,)
    offset, size = struct.unpack_from(">II", h, 84)
    title = h[offset : offset + size].decode()
    assert size and len(h) >= offset + size + 2
    assert struct.unpack_from(">I", h, 128)[0] & 64
    assert struct.unpack_from(">HHIIII", h, 192) == (1, n, 1, n + 2, 1, n + 1)
    assert struct.unpack_from(">4sIIII", h, 248) == (
        b"EXTH",
        offset - 248,
        1,
        503,
        size + 8,
    )
    assert h[268 : 268 + size].decode() == title
    assert records[-3][:4] == b"FLIS" and len(records[-3]) == 36
    assert records[-2][:4] == b"FCIS" and len(records[-2]) == 52
    assert struct.unpack_from(">I", records[-2], 20)[0] == length
    assert records[-1] == bytes.fromhex("e98e0d0a")
    parts = records[1 : 1 + n]
    assert all(0 < len(p) <= block for p in parts)
    assert sum(len(p) for p in parts) == length
    html = "".join(p.decode("utf-8") for p in parts)
    tree = ET.fromstring(html)
    assert tree.findtext("head/title") == title
    return title, tree, parts


def check(exercise, convert):
    title = "Seaside & tide 🌕"
    Path("outbook.html").write_text(
        f"<h1>Seaside &amp; tide 🌕</h1><p>One <b>bold</b> and <i>italic</i>.<br/>日本語"
        '<img src="https://example.invalid/OMIT" alt="Photo"></p><script>OMIT</script>'
    )
    Path("outbook.md").write_text("# Seaside\n\nChapter text **here**.\n")
    Path("outbook.rtf").write_bytes(rb"{\rtf1\ansi Seaside \u233?\par}")
    Path("outbook.doc").write_bytes(word())
    Path("outbook.ppt").write_bytes(slidefile())
    doc = docx.Document()
    doc.add_heading("Seaside", 1)
    doc.save("outbook.docx")
    deck = pptx.Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    slide.shapes.add_textbox(1, 1, 20000, 20000).text = "Seaside"
    deck.save("outbook.pptx")
    package("outbook.odt", "<text:p>Seaside</text:p>")
    package(
        "outbook.odp",
        "<draw:page><draw:frame><draw:text-box><text:p>Seaside</text:p></draw:text-box></draw:frame></draw:page>",
        "presentation",
    )
    exercise("outbook.md", "outbook.epub")
    exercise("outbook.md", "outbook.fb2")
    kf = b"<html><body><h1>Seaside</h1></body></html>"
    Path("outbook.azw3").write_bytes(palm([header(8, len(kf), False, 65001), kf]))
    content = "Seaside\n" + "A🌊東京é" * 2200 + "\n<plain & literal>\n"
    Path("outbook.txt").write_text(content)
    for src in (
        "txt",
        "md",
        "html",
        "rtf",
        "epub",
        "fb2",
        "azw3",
        "doc",
        "docx",
        "ppt",
        "pptx",
        "odt",
        "odp",
    ):
        source = f"outbook.{src}"
        path = f"prepared-{src}.mobi"
        data = exercise(source, path)
        label, tree, parts = parse_book(data)
        text = "".join(tree.find("body").itertext())
        assert "Seaside" in text and "OMIT" not in text
        roundtrip = exercise(path, f"return-{src}.txt").decode()
        assert "Seaside" in roundtrip and "OMIT" not in roundtrip
        if src == "txt":
            assert roundtrip == content and len(parts) > 4
            assert any(len(p) < 4096 for p in parts[:-1])
            assert data == exercise(source, "repeat-outbook.mobi")
        if src == "html":
            assert label == title
            assert tree.findtext(".//strong") == "bold"
            assert tree.findtext(".//em") == "italic"
            assert tree.find(".//br") is not None
            assert "Photo" in text
    # A scalar spanning the title metadata limit must stay intact in body text.
    long = "a" * 254 + "🌕"
    Path("long-mobi.md").write_text("# " + long + "\n\nText")
    label, tree, _ = parse_book(exercise("long-mobi.md", "long-mobi.mobi"))
    assert label == "a" * 254 and tree.findtext(".//h1") == long
    # Check libmobi reconstruction independently when available.
    if shutil.which("mobitool"):
        subprocess.run(
            ["mobitool", "-d", "prepared-txt.mobi"],
            capture_output=True,
            check=True,
            timeout=20,
        )
        independent = ET.parse("prepared-txt.rawml")
        assert "".join(independent.find("body").itertext()) == content
        subprocess.run(
            ["mobitool", "-e", "prepared-html.mobi"],
            capture_output=True,
            check=True,
            timeout=20,
        )
        with zipfile.ZipFile("prepared-html.epub") as book:
            pages = b"".join(
                book.read(n) for n in book.namelist() if n.endswith((".html", ".xhtml"))
            )
            assert b"Seaside" in pages and b"bold" in pages and b"OMIT" not in pages
    Path("bad-mobi.txt").write_bytes(b"bad\x00text")
    convert("bad-mobi.txt", "bad-mobi.mobi", 5)
    Path("bad-mobi.html").write_text("<style>none</style>")
    convert("bad-mobi.html", "bad-mobi.mobi", 6)
    Path("bad-mobi.txt").write_bytes(b"&" * 1700000)
    assert convert("bad-mobi.txt", "bad-mobi.mobi", 5)["status"] == "office_limit"
    assert not Path("bad-mobi.mobi").exists()
    print(
        "13 native MOBI exports, Unicode record boundaries, metadata and text round trips OK"
    )
