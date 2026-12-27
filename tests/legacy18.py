"""Reproducible CFB fixtures and optional interoperability checks."""

import csv
import io
import json
import os
import shutil
import struct
import subprocess
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


END = 0xFFFFFFFE
EMPTY = 0xFFFFFFFF


def pack(fmt, *values):
    return struct.pack("<" + fmt, *values)


def put(buf, offset, fmt, *values):
    struct.pack_into("<" + fmt, buf, offset, *values)


def cfb(streams):
    # One FAT sector followed by the directory, mini-FAT, mini-stream,
    # then regular streams. Sector zero is the physical sector after the header.
    header = bytearray(512)
    header[:8] = bytes.fromhex("d0cf11e0a1b11ae1")
    put(header, 24, "HHHHH", 62, 3, 0xFFFE, 9, 6)
    put(header, 44, "IIIIIIII", 1, 1, 0, 4096, 2, 1, END, 0)
    put(header, 76, "109I", 0, *([EMPTY] * 108))
    directory = bytearray(512)
    small = bytearray()
    mini = []
    fat = [0xFFFFFFFD, END, END]
    blocks = []

    def entry(i, name, kind, sector, size):
        raw = (name + "\0").encode("utf-16le")
        p = i * 128
        directory[p : p + len(raw)] = raw
        put(
            directory,
            p + 64,
            "HBBIII",
            len(raw),
            kind,
            1,
            EMPTY,
            i + 1 if 0 < i < len(streams) else EMPTY,
            1 if i == 0 else EMPTY,
        )
        put(directory, p + 116, "IQ", sector, size)

    def allocate(table, count):
        pos = len(table)
        table.extend(range(pos + 1, pos + count))
        table.append(END)
        return pos

    for i, (name, content) in enumerate(streams, 1):
        if len(content) < 4096:
            count = (len(content) + 63) // 64
            entry(i, name, 2, allocate(mini, count), len(content))
            small.extend(content.ljust(count * 64, b"\0"))
        else:
            blocks.append((i, name, content))
    if not small:
        small.extend(bytes(64))
    count = (len(small) + 511) // 512
    entry(0, "Root Entry", 5, allocate(fat, count), len(small))
    raw = small.ljust(count * 512, b"\0")
    for i, name, content in blocks:
        count = (len(content) + 511) // 512
        entry(i, name, 2, allocate(fat, count), len(content))
        raw += content.ljust(count * 512, b"\0")

    def array(v):
        return pack("128I", *(v + [EMPTY] * (128 - len(v))))

    return bytes(header + array(fat) + directory + array(mini) + raw)


def word(encrypted=False, invalid=False):
    # Store pieces backwards to ensure the reader respects the CLX mapping.
    w = bytearray(4096)
    narrow = b"Seaside \x13 HYPERLINK OMIT\x14home\x15\r"
    wide = "Café 🌊\r".encode("utf-16le")
    text = len(narrow) + len(wide) // 2
    w[1024 : 1024 + len(wide)] = wide
    w[2048 : 2048 + len(narrow)] = narrow
    w[2530:2534] = b"OMIT"
    put(w, 0, "HH", 0xA5EC, 193)
    put(w, 10, "H", 0x300 if encrypted else 0x200)
    put(w, 24, "IIH", 1024, 2540, 14)
    put(w, 62, "H", 22)
    put(w, 76, "I", text)
    put(w, 152, "H", 93)
    pieces = pack("III", 0, len(narrow), text) + pack(
        "HIHHIH", 0, 0x40001000, 0, 0, 99999 if invalid else 1024, 0
    )
    clx = pack("BI", 2, len(pieces)) + pieces
    put(w, 418, "II", 0, len(clx))
    return cfb([("1Table", clx), ("WordDocument", w)])


def slidefile():
    def atom(k, data, instance=0, container=False):
        return pack("HHI", instance * 16 + 15 * container, k, len(data)) + data

    def title(data):
        return atom(3999, pack("I", 0)) + atom(4008, data)

    listing = atom(1011, pack("I", 2) + bytes(16)) + title(b"Seaside")
    doc = atom(
        1000,
        atom(4080, listing, container=True) + atom(4080, title(b"OMIT"), 2, True),
        container=True,
    )
    box = atom(61453, atom(4000, "Café 🌊".encode("utf-16le")))
    slide = atom(
        1006,
        atom(
            1036,
            atom(61442, atom(61444, box, container=True), container=True),
            container=True,
        ),
        container=True,
    )
    content = doc + slide + atom(4008, b"OMIT")
    directory = atom(6002, pack("III", (2 << 20) + 1, 0, len(doc)))
    edit = atom(4085, bytes(12) + pack("II", len(content), 1) + bytes(8))
    user = atom(4086, pack("III", 20, 0xE391C05F, len(content + directory)) + bytes(12))
    return cfb(
        [("Current User", user), ("PowerPoint Document", content + directory + edit)]
    )


def workbook(encrypted=False, multiple=False, uncached=False):
    def record(kind, data=b""):
        return pack("HH", kind, len(data)) + data

    def bof(kind):
        return record(2057, pack("HH", 1536, kind) + bytes(12))

    def bound(start, name):
        return record(133, pack("IHBB", start, 0, len(name), 0) + name)

    def sheet(label):
        raw = bof(16)
        for col in range(3):
            raw += record(253, pack("HHHI", 0, col, 0, col))
        raw += record(253, pack("HHHI", 1, 0, 0, label))
        raw += record(
            189,
            pack(
                "HHHIHIH", 1, 1, 0, ((-17 << 2) | 2) & 0xFFFFFFFF, 0, (225 << 2) | 3, 2
            ),
        )
        raw += record(517, pack("HHHBB", 2, 0, 0, 1, 0))
        raw += record(515, pack("HHHd", 2, 1, 0, 1.125))
        val = pack("d", 99) if not uncached else bytes.fromhex("030000000000ffff")
        return raw + record(6, pack("HHH", 2, 2, 0) + val + bytes(8)) + record(10)

    prefix = bof(5) + (record(47, b"\0" * 6) if encrypted else b"")
    raw = pack("II", 8, 5)
    for s in [b"Name", b"ID", b"Price", b"Other"]:
        raw += pack("HB", len(s), 0) + s
    # A string switches from single-byte characters to UTF-16 mid-SST.
    raw += pack("HB", 6, 0) + b"Sea"
    tail = (
        record(252, raw) + record(60, b"\x01" + " Ω☀".encode("utf-16le")) + record(10)
    )
    first = sheet(4)
    n = len(prefix + bound(0, b"Data") + tail)
    if multiple:
        n += len(bound(0, b"Next"))
    data = prefix + bound(n, b"Data")
    if multiple:
        data += bound(n + len(first), b"Next")
    return cfb([("Workbook", data + tail + first + (sheet(3) if multiple else b""))])


def check(exe, exercise, convert):
    Path("past18.doc").write_bytes(word())
    Path("past18.ppt").write_bytes(slidefile())
    for src in ("doc", "ppt"):
        for dst in ("txt", "md", "odt", "docx", "rtf", "html", "epub", "fb2"):
            raw = exercise("past18." + src, f"past18-{src}.{dst}")
            if dst in ("docx", "epub", "odt"):
                with zipfile.ZipFile(io.BytesIO(raw)) as z:
                    assert z.testzip() is None
                    raw = z.read(
                        {
                            "docx": "word/document.xml",
                            "odt": "content.xml",
                            "epub": "EPUB/text.xhtml",
                        }[dst]
                    )
            if dst in ("docx", "epub", "odt", "html", "fb2"):
                ET.fromstring(raw)
            assert b"Seaside" in raw and b"OMIT" not in raw
    assert Path("past18-doc.txt").read_text() == "Seaside home\nCafé 🌊\n"
    assert Path("past18-ppt.txt").read_text() == "Slide 1\nSeaside\nCafé 🌊\n"
    for src in ("doc", "ppt"):
        for dst in ("pptx", "odp"):
            raw = exercise("past18." + src, "slides18-" + src + "." + dst)
            with zipfile.ZipFile(io.BytesIO(raw)) as deck:
                page = deck.read(
                    "content.xml" if dst == "odp" else "ppt/slides/slide1.xml"
                )
                assert "Seaside" in "".join(ET.fromstring(page).itertext())
    for src, raw in [("doc", word()), ("ppt", slidefile()), ("xls", workbook())]:
        clean = raw.replace("🌊".encode("utf-16le"), "XX".encode("utf-16le")).replace(
            "☀".encode("utf-16le"), "Q".encode("utf-16le")
        )
        Path("latin18." + src).write_bytes(clean)
        pdf = exercise("latin18." + src, "latin18-" + src + ".pdf")
        assert pdf.startswith(b"%PDF-") and b"%%EOF" in pdf
    Path("past18.xls").write_bytes(workbook())
    for dst in ("csv", "tsv", "json", "jsonl", "html", "md", "ods", "xlsx"):
        exercise("past18.xls", "past18." + dst)
    rows = [["Name", "ID", "Price"], ["Sea Ω☀", "-17", "2.25"], ["TRUE", "1.125", "99"]]
    assert list(csv.reader(Path("past18.csv").read_text().splitlines())) == rows
    assert json.loads(Path("past18.json").read_text()) == {
        "sheets": [{"name": "Data", "rows": rows}]
    }
    assert json.loads(Path("past18.jsonl").read_text().splitlines()[0]) == dict(
        zip(rows[0], rows[1])
    )
    assert (
        exercise("past18.xlsx", "past18-round.csv") == Path("past18.csv").read_bytes()
    )
    Path("multi18.xls").write_bytes(workbook(multiple=True))
    assert len(json.loads(exercise("multi18.xls", "sheets18.json"))["sheets"]) == 2
    assert convert("multi18.xls", "no-past18.csv", 5)["status"] == "multiple_sheets"
    subprocess.run(
        [exe, "multi18.xls", "picked18.csv", "--sheet", "2"],
        capture_output=True,
        check=True,
        env={**os.environ, "PATH": "/nonexistent"},
        timeout=30,
    )
    assert "Other" in Path("picked18.csv").read_text()
    corrupt = bytearray(word())
    put(corrupt, 512 + 4 * 4, "I", 4)
    for ext, data in [
        ("doc", word(encrypted=True)),
        ("doc", word(invalid=True)),
        ("doc", corrupt),
        ("doc", word()[:-1]),
        ("ppt", word()),
        ("ppt", slidefile()[:-512]),
        ("xls", workbook(encrypted=True)),
        ("xls", workbook(uncached=True)),
    ]:
        Path("bad-office18." + ext).write_bytes(data)
        target = "no-past18." + ("csv" if ext == "xls" else "txt")
        convert("bad-office18." + ext, target, 5)
        assert not Path(target).exists()
    if shutil.which("textutil"):
        Path("writer18.txt").write_text("Apple test Ω 🌊\n")
        subprocess.run(
            ["textutil", "-convert", "doc", "writer18.txt"], check=True, timeout=20
        )
        assert (
            exercise("writer18.doc", "seen18.txt").decode().strip() == "Apple test Ω 🌊"
        )
    try:
        import xlwt
    except ImportError:
        xlwt = None
    if xlwt:
        book = xlwt.Workbook()
        sheet = book.add_sheet("Values")
        for r in range(1000):
            sheet.write(r, 0, "Wide test 東京 lorem ipsum " + str(r))
            sheet.write(r, 1, r)
        book.save("writer18.xls")
        values = list(
            csv.reader(exercise("writer18.xls", "writer18.csv").decode().splitlines())
        )
        assert values == [
            ["Wide test 東京 lorem ipsum " + str(r), str(r)] for r in range(1000)
        ]
    print(
        "31 binary Office routes, Word pieces, active slide text, BIFF8 and damaged files OK"
    )
