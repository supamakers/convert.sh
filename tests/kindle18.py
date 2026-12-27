"""Create small PalmDB and KF8 containers independently of the reader."""

import io
from pathlib import Path
import struct
import zipfile
from xml.etree import ElementTree as ET


def palm(records):
    pdb = bytearray(78)
    pdb[60:68] = b"BOOKMOBI"
    struct.pack_into(">H", pdb, 76, len(records))
    offset = 80 + len(records) * 8
    for i, r in enumerate(records):
        pdb.extend(struct.pack(">II", offset, i))
        offset += len(r)
    return bytes(pdb) + b"\0\0" + b"".join(records)


def header(version, length, packed, encoding, count=1):
    data = bytearray(280)
    struct.pack_into(
        ">HHIHHHH4sIIIII",
        data,
        0,
        2 if packed else 1,
        0,
        length,
        count,
        4096,
        0,
        0,
        b"MOBI",
        264,
        2,
        encoding,
        123,
        version,
    )
    struct.pack_into(">I", data, 168, 0xFFFFFFFF)
    struct.pack_into(">II", data, 248, 0xFFFFFFFF, 0xFFFFFFFF)
    return data


def index(tags, entries):
    meta = bytearray(192)
    struct.pack_into(">4sI", meta, 0, b"INDX", 192)
    struct.pack_into(">I", meta, 24, 1)
    meta.extend(struct.pack(">4sII", b"TAGX", 12 + len(tags), 1) + tags)
    data = bytearray(192)
    offsets = bytearray(b"IDXT")
    for e in entries:
        offsets.extend(struct.pack(">H", len(data)))
        data.extend(e)
    struct.pack_into(">4sI", data, 0, b"INDX", 192)
    struct.pack_into(">II", data, 20, len(data), len(entries))
    return [bytes(meta), bytes(data + offsets)]


def check_kindle(exercise, convert):
    prefix = b"<html><body><h1>Seaside</h1><p>"
    suffix = b"</p></body></html>"
    # A two-byte reference repeats "abc", C1 means space + A, and a
    # literal run contains one CP1252 byte. Each block has a trailer.
    h = header(6, len(prefix + suffix) + 11, True, 1252, 2)
    struct.pack_into(">I", h, 240, 3)
    old = [h, prefix + b"abc\x80\x18\xc1 B\x01\x80\0X\x82", suffix + b"\0Y\x82"]
    Path("palm18.mobi").write_bytes(palm(old))

    before = b"<html><body><h1>"
    between = b"</h1><p>"
    after = b"</p></body></html>"
    shell = before + between + after
    x = b"Seaside"
    y = "Café 🌊".encode()
    css = b"OMIT"
    data = shell + x + y
    head = header(8, len(data + css), False, 65001)
    struct.pack_into(">II", head, 192, 6, 2)
    struct.pack_into(">II", head, 248, 2, 4)
    flow = struct.pack(
        ">4sIIIIII", b"FDST", 12, 2, 0, len(data), len(data), len(data + css)
    )
    parts = []
    for i, (pos, start, size) in enumerate(
        [(len(before), 0, len(x)), (len(before + between + x), len(x), len(y))]
    ):
        parts.append(
            bytes([10])
            + f"{pos:010}".encode()
            + bytes([15, 128, 128, 128 + i, 128 + start, 128 + size])
        )
    frags = index(bytes.fromhex("02010100 03010200 04010400 06020800 00000001"), parts)
    skeleton = index(
        bytes.fromhex("01010300 06020c00 00000001"),
        [b"\x0eSKEL0000000000\x0a\x82\x82" + bytes([128, 128 + len(shell)]) * 2],
    )
    kf8 = [head, data + css, *frags, *skeleton, flow]
    Path("kindle18.azw3").write_bytes(palm(kf8))
    for source in ("palm18.mobi", "kindle18.azw3"):
        for dst in ("txt", "md", "docx", "odt", "rtf", "html", "fb2", "epub"):
            raw = exercise(source, source + "." + dst)
            if dst in ("docx", "odt", "epub"):
                with zipfile.ZipFile(io.BytesIO(raw)) as book:
                    assert book.testzip() is None
                    key = {
                        "docx": "word/document.xml",
                        "odt": "content.xml",
                        "epub": "EPUB/text.xhtml",
                    }[dst]
                    raw = book.read(key)
                    ET.fromstring(raw)
            assert b"Seaside" in raw and b"OMIT" not in raw
    assert exercise("palm18.mobi", "palm18.pdf").startswith(b"%PDF-")
    safe_data = data.replace("🌊".encode(), b"wave")
    Path("print18.azw3").write_bytes(palm([head, safe_data + css, *frags, *skeleton, flow]))
    assert exercise("print18.azw3", "print18.pdf").startswith(b"%PDF-")
    convert("print18.pdf", "printed18.txt")
    assert "Café wave" in Path("printed18.txt").read_text()
    convert("kindle18.azw3", "unsupported18.pdf", 5)
    assert Path("palm18.mobi.txt").read_text() == "Seaside\nabcabc A B€\n"
    expected = "Seaside\nCafé 🌊\n"
    assert Path("kindle18.azw3.txt").read_text() == expected
    Path("hybrid18.azw3").write_bytes(palm(old + [b"BOUNDARY"] + kf8))
    assert exercise("hybrid18.azw3", "hybrid18.txt").decode() == expected

    for offset, fmt, value in [
        (12, ">H", 2),
        (0, ">H", 17480),
        (8, ">H", 50),
        (4, ">I", 99999999),
        (28, ">I", 932),
    ]:
        bad = h.copy()
        struct.pack_into(fmt, bad, offset, value)
        Path("bad18.mobi").write_bytes(palm([bad] + old[1:]))
        convert("bad18.mobi", "rejected18.txt", 5)
        assert not Path("rejected18.txt").exists()
    for broken in [
        b"\x80\x00\0Y\x82",
        b"\x81\xaa\0Y\x82",
        b"\0Y\xfe",
        b"\x08qq\0Y\x82",
    ]:
        Path("bad18.mobi").write_bytes(palm([h, broken, old[2]]))
        convert("bad18.mobi", "rejected18.txt", 5)
        assert not Path("rejected18.txt").exists()
    for part, offset in [(3, 195), (5, 210), (6, 16)]:
        bad = kf8.copy()
        bad[part] = bad[part][:offset] + b"\xff" + bad[part][offset + 1 :]
        Path("bad18.azw3").write_bytes(palm(bad))
        convert("bad18.azw3", "rejected18.txt", 5)
        assert not Path("rejected18.txt").exists()
    print("16 MOBI/AZW3 routes, PalmDOC, KF8 insertions, hybrid and malformed books OK")
