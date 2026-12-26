"""PAM tuple semantics, high-depth rounding, book navigation and XML safety."""

import csv
import json
import struct
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from PIL import Image


def pam(convert, ff):
    def raw(depth, kind, top, data):
        header = f"P7\r\n# comment\r\nDEPTH {depth}\nMAXVAL {top}\nHEIGHT 1\nWIDTH\t1\n"
        if kind:
            header += f"TUPLTYPE {kind}\n"
        return (header + "ENDHDR\n").encode() + data

    for i, (d, kind, top, samples, rgba) in enumerate(
        [
            (1, "BLACKANDWHITE", 1, [1], [255, 255, 255, 255]),
            (2, "BLACKANDWHITE_ALPHA", 1, [0, 1], [0, 0, 0, 255]),
            (1, "GRAYSCALE", 255, [35], [35, 35, 35, 255]),
            (2, "GRAYSCALE_ALPHA", 100, [50, 90], [128, 128, 128, 230]),
            (3, "RGB", 65535, [0, 32768, 65535], [0, 128, 255, 255]),
            (4, "RGB_ALPHA", 1023, [1023, 511, 513, 0], [255, 127, 128, 0]),
            (4, "", 255, [10, 13, 32, 127], [10, 13, 32, 127]),
        ]
    ):
        data = struct.pack(">" + ("H" if top > 255 else "B") * d, *samples)
        Path("tuple.pam").write_bytes(raw(d, kind, top, data))
        name = f"tuple{i}.png"
        convert("tuple.pam", name)
        assert list(Image.open(name).convert("RGBA").tobytes()) == rgba
        convert(name, f"tuple{i}.pam")
        decoded = ff("-i", f"tuple{i}.pam", "-f", "rawvideo", "-pix_fmt", "rgba", "-")
        assert decoded == bytes(rgba)

    good = raw(1, "GRAYSCALE", 255, b"#")
    for blob in [
        good[:-1],
        good + b" ",
        good.replace(b"P7", b"P8"),
        good.replace(b"ENDHDR", b"WIDTH 2\nENDHDR"),
        good.replace(b"ENDHDR", b"BAD"),
        good.replace(b"HEIGHT 1", b"HEIGHT 0"),
        good.replace(b"WIDTH\t1", b"WIDTH 16777217"),
        raw(1, "RGB", 255, b"A"),
        raw(1, "GRAYSCALE", 3, b"\x04"),
        raw(1, "BLACKANDWHITE", 255, b"\x00"),
        raw(4, "CMYK", 255, b"abcd"),
        raw(1, "", 65536, b"xx"),
    ]:
        Path("broken.pam").write_bytes(blob)
        convert("broken.pam", "pam-error.png", 5)
        assert not Path("pam-error.png").exists()
    print("PAM tuple types, alpha, 16-bit scaling and malformed headers OK")


def books(exercise, convert):
    text = "Preface\r\n# A & B <1>\n## Details\nA <script>link</script>\n~~~\n# Literal\n~~~\n# 東京\nFin."
    Path("guide.md").write_text(text)
    exercise("guide.md", "guide.epub")
    with zipfile.ZipFile("guide.epub") as z:
        assert z.testzip() is None
        assert z.namelist()[0] == "mimetype" and z.infolist()[0].compress_type == 0
        opf = ET.fromstring(z.read("EPUB/book.opf"))
        assert opf.find(".//{*}title").text == "A & B <1>"
        items = {i.attrib["id"]: i.attrib["href"] for i in opf.findall(".//{*}item")}
        paths = [items[ref.attrib["idref"]] for ref in opf.findall(".//{*}itemref")]
        nav = ET.fromstring(z.read("EPUB/" + items["nav"]))
        links = nav.findall(".//{*}a")
        assert [a.attrib["href"] for a in links] == paths
        assert [a.text for a in links] == ["Introduction", "A & B <1>", "東京"]
        for a in links:
            xhtml = ET.fromstring(z.read("EPUB/" + a.attrib["href"]))
            assert xhtml.find(".//{*}title").text == a.text
            assert xhtml.find(".//{*}script") is None
        middle = ET.fromstring(z.read("EPUB/" + paths[1]))
        assert middle.find(".//{*}h2").text == "Details"
    convert("guide.epub", "chapters14.json")
    rows = json.loads(Path("chapters14.json").read_bytes())
    assert [r["chapter"] for r in rows] == [1, 2, 3]
    assert "# Literal" in rows[1]["text"] and "<script>link</script>" in rows[1]["text"]
    assert rows[2]["text"] == "東京\nFin.\n"
    for bad in [" \n", "# Title\x00", "# " + "a" * 4097, "# title\n" * 513]:
        Path("invalid14.md").write_text(bad)
        convert("invalid14.md", "invalid14.epub", 5)
        assert not Path("invalid14.epub").exists()
    print(
        "EPUB chapter TOC, spine, headings, literal fences, XML escaping and limits OK"
    )


def wide_table(exercise, convert):
    headers = [f"Field {i}" for i in range(1024)]
    values = ["001", "🌊", "مرحبا", "東京", "São Paulo", "नमस्ते", "a,b", "x\ny"] * 128
    with open("wide14.csv", "w", newline="") as f:
        csv.writer(f).writerows([headers, values])
    exercise("wide14.csv", "wide14.xlsx")
    rows = json.loads(exercise("wide14.xlsx", "wide14.json"))
    assert rows["sheets"][0]["rows"] == [headers, values]
    convert("wide14.xlsx", "wide14.tsv")
    with open("wide14.tsv", newline="") as f:
        assert list(csv.reader(f, delimiter="\t")) == [headers, values]
    Path("cut14.xlsx").write_bytes(Path("wide14.xlsx").read_bytes()[:-4])
    convert("cut14.xlsx", "cut14.csv", 5)
    assert not Path("cut14.csv").exists()
    print("1,024-column mixed-script CSV, workbook, TSV and damaged workbook OK")


def check(exercise, convert, ff):
    wide_table(exercise, convert)
    pam(convert, ff)
    books(exercise, convert)
