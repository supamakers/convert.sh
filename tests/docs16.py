"""Native OpenDocument worksheets, tabular interoperability and HTML safety."""

import csv
import io
import json
import random
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import openpyxl

from office14 import invoke


MIME = "application/vnd.oasis.opendocument.spreadsheet"
OFFICE = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
TABLE = "urn:oasis:names:tc:opendocument:xmlns:table:1.0"
TEXT = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"


def package(path, tables):
    with zipfile.ZipFile(path, "w") as book:
        book.writestr("mimetype", MIME)
        book.writestr(
            "META-INF/manifest.xml",
            '<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0">'
            f'<manifest:file-entry manifest:full-path="/" manifest:media-type="{MIME}"/>'
            '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>'
            "</manifest:manifest>",
        )
        book.writestr(
            "content.xml",
            f'<office:document-content xmlns:office="{OFFICE}" xmlns:text="{TEXT}" xmlns:table="{TABLE}">'
            "<office:body><office:spreadsheet>"
            + tables
            + "</office:spreadsheet></office:body></office:document-content>",
            zipfile.ZIP_DEFLATED,
        )


def test_write(exercise, convert):
    data = [
        ["key", "memo", "x"],
        ["0001", "  Text  &<a>\n\tX  ", "=1+2"],
        ["B", "東京", ""],
    ]
    for ext, delimiter in [("csv", ","), ("tsv", "\t")]:
        source = f"source16.{ext}"
        with open(source, "w", newline="") as f:
            csv.writer(f, delimiter=delimiter).writerows(data)
        filename = f"from16{ext}.ods"
        exercise(source, filename)
        with zipfile.ZipFile(filename) as z:
            assert z.testzip() is None
            assert z.infolist()[0].filename == "mimetype"
            assert z.infolist()[0].compress_type == zipfile.ZIP_STORED
            assert z.read("mimetype").decode() == MIME
            root = ET.fromstring(z.read("content.xml"))
            cells = root.findall(".//{*}table-cell")
            assert len(cells) == 9
            assert all(c.get(f"{{{OFFICE}}}value-type") == "string" for c in cells)
            assert all(c.get(f"{{{TABLE}}}formula") is None for c in cells)
            assert cells[5].findtext("{*}p") == "=1+2"
        result = exercise(filename, f"round16.{ext}")
        assert (
            list(csv.reader(io.StringIO(result.decode()), delimiter=delimiter)) == data
        )
    rows = [dict(zip(data[0], row)) for row in data[1:]]
    assert [
        json.loads(x) for x in exercise("from16csv.ods", "rows16.jsonl").splitlines()
    ] == rows
    Path("flat16.json").write_text(json.dumps(rows))
    for ext, source in [("json", "flat16.json"), ("jsonl", "rows16.jsonl")]:
        name = f"objects16{ext}.ods"
        exercise(source, name)
        assert (
            json.loads(exercise(name, f"named16{ext}.json"))["sheets"][0]["rows"]
            == data
        )
    exercise("from16csv.ods", "out16.xlsx")
    sheet = openpyxl.load_workbook("out16.xlsx").active
    assert sheet["C2"].value == "=1+2" and sheet["C2"].data_type == "s"
    assert sheet["B2"].value == data[1][1]
    exercise("out16.xlsx", "again16.ods")
    assert (
        json.loads(exercise("again16.ods", "again16.json"))["sheets"][0]["rows"] == data
    )
    for source in ["again16.ods", "out16.xlsx"]:
        html = ET.fromstring(exercise(source, source + ".html"))
        assert not html.findall(".//a")
        assert [x.text or "" for x in html.findall(".//td")] == sum(data, [])
    Path("ragged16.csv").write_text("a,b\n1\n")
    convert("ragged16.csv", "bad16.ods", 5)
    assert not Path("bad16.ods").exists()


def test_read(exe, exercise, convert):
    one = (
        '<table:table table:name="Sales &amp; costs"><table:table-row>'
        '<table:table-cell office:value-type="float" office:value="12.50" table:formula="of:=10+2.5">'
        "<text:p>$12.50</text:p></table:table-cell>"
        '<table:table-cell office:value-type="boolean" office:boolean-value="true"/>'
        '<table:table-cell office:value-type="date" office:date-value="2026-01-01"/>'
        '<table:table-cell table:number-columns-repeated="16381"/>'
        "</table:table-row><table:table-row/>"
        '<table:table-row table:number-rows-repeated="2"><table:covered-table-cell/>'
        '<table:table-cell table:number-columns-repeated="2" office:value-type="string">'
        '<text:p>line<text:s text:c="2"/>1</text:p><text:p>two<text:tab/>ok</text:p>'
        "<office:annotation><text:p>private</text:p></office:annotation>"
        "</table:table-cell></table:table-row>"
        '<table:table-row table:number-rows-repeated="1048572"/>'
        "</table:table>"
    )
    two = (
        '<table:table table:name="Other" table:display="false"><table:table-row>'
        '<table:table-cell office:value-type="string" office:string-value="hello"/>'
        "</table:table-row></table:table>"
    )
    package("two16.ods", one + two)
    value = "line  1\ntwo\tok"
    rows = [
        ["12.50", "TRUE", "2026-01-01"],
        ["", "", ""],
        ["", value, value],
        ["", value, value],
    ]
    assert json.loads(exercise("two16.ods", "two16.json")) == {
        "sheets": [
            {"name": "Sales & costs", "rows": rows},
            {"name": "Other", "rows": [["hello"]]},
        ]
    }
    assert [
        s.text
        for s in ET.fromstring(exercise("two16.ods", "two16.html")).findall(".//h1")
    ] == ["Sales & costs", "Other"]
    for ext in ["csv", "tsv", "xlsx", "jsonl"]:
        assert convert("two16.ods", f"not16.{ext}", 5)["status"] == "multiple_sheets"
        assert not Path(f"not16.{ext}").exists()
    invoke(exe, "two16.ods", "--to", "csv", "--sheet", "2")
    assert Path("two16.csv").read_bytes() == b"hello\n"
    assert (
        invoke(exe, "two16.ods", "over16.json", "--sheet", "3", code=5)["status"]
        == "selection_out_of_range"
    )
    package("uncached16.ods", one.replace('office:value="12.50"', "") + two)
    assert convert("uncached16.ods", "bad16.json", 5)["status"] == "uncached_formula"
    invoke(exe, "uncached16.ods", "other16.xlsx", "--sheet", "2")
    assert openpyxl.load_workbook("other16.xlsx").active["A1"].value == "hello"
    for sample in [
        two.replace(
            "<table:table-row>", '<table:table-row table:number-rows-repeated="100001">'
        ),
        two.replace(
            "<table:table-cell ", '<table:table-cell table:number-columns-repeated="0" '
        ),
        two + two,
    ]:
        package("broken16.ods", sample)
        convert("broken16.ods", "bad16.json", 5)
        assert not Path("bad16.json").exists()


def external(exercise):
    try:
        from odf import table, text
        from odf.opendocument import OpenDocumentSpreadsheet, load
    except ImportError:
        return
    book = OpenDocumentSpreadsheet()
    sheet = table.Table(name="Live")
    row = table.TableRow()
    cell = table.TableCell(valuetype="float", value=12.5)
    cell.addElement(text.P(text="$12.50"))
    row.addElement(cell)
    row.addElement(table.TableCell(valuetype="boolean", booleanvalue=True))
    sheet.addElement(row)
    book.spreadsheet.addElement(sheet)
    book.save("odfpy16.ods")
    assert exercise("odfpy16.ods", "odfpy16.csv") == b"12.5,TRUE\n"
    independent = load("from16csv.ods")
    cells = independent.getElementsByType(table.TableCell)
    assert len(cells) == 9 and cells[5].getAttribute("formula") is None


def mapped_pdf(path, cmap, content):
    from pdf14 import stream

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /ToUnicode 6 0 R >>",
        stream(content),
        stream(cmap),
    ]
    raw = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(raw))
        raw.extend(b"%d 0 obj\n" % i + obj + b"\nendobj\n")
    start = len(raw)
    raw.extend(b"xref\n0 7\n0000000000 65535 f \n")
    for off in offsets:
        raw.extend(b"%010d 00000 n \n" % off)
    raw.extend(b"trailer\n<< /Root 1 0 R /Size 7 >>\nstartxref\n%d\n%%%%EOF\n" % start)
    Path(path).write_bytes(raw)


def unicode_maps(exercise, convert):
    cmap = b"""/CIDInit /ProcSet findresource begin
12 dict begin
begincmap
/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def
/CMapName /Map16 def
/CMapType 2 def
1 begincodespacerange
<00> <FF>
endcodespacerange
3 beginbfchar
<20> <0020>
<41> <00660069>
<42> <D83DDE80>
endbfchar
2 beginbfrange
<43> <45> <03B1>
<46> <47> [<003C> <003E>]
endbfrange
endcmap
CMapName currentdict /CMap defineresource pop
end
end"""
    content = rb"BT /F1 12 Tf 10 150 Td [(\101B) -230 <434445>] TJ 0 -20 Td (FG) Tj ET"
    mapped_pdf("unicode16.pdf", cmap, content)
    text = "fi🚀 αβγ\n<>\n"
    assert exercise("unicode16.pdf", "unicode16.txt").decode() == text + "\f"
    assert json.loads(exercise("unicode16.pdf", "unicode16.json")) == [
        {"page": 1, "text": text}
    ]
    assert (
        ET.fromstring(exercise("unicode16.pdf", "unicode16.html")).findtext(".//pre")
        == text
    )
    for invalid in [
        cmap.replace(b"<41>", b"<42>"),
        cmap.replace(b"<42>", b"<49>"),
        cmap.replace(b"<D83DDE80>", b"<D83D>"),
        cmap.replace(b"<45>", b"<42>"),
        cmap.replace(b"<003E>", b""),
        cmap.replace(b"endcmap", b"/Inherited usecmap endcmap"),
        cmap.replace(b"endbfchar", b"endbfrange"),
    ]:
        mapped_pdf("broken16.pdf", invalid, content)
        convert("broken16.pdf", "invalid16.txt", 5)
        assert not Path("invalid16.txt").exists()

    # Exercise Type0 Identity-H text, multiple deflated streams and a full font
    # map from an independent PDF writer, when a local system font is present.
    try:
        import pymupdf
    except ImportError:
        return
    for font in (
        Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ):
        if not font.exists():
            continue
        with pymupdf.open() as doc:
            page = doc.new_page()
            page.insert_text(
                (40, 100),
                "Résumé € Ελληνικά Лист",
                fontname="fixture",
                fontfile=str(font),
            )
            page.insert_text((40, 150), "Second line", fontname="fixture")
            doc.save("font16.pdf", deflate=True)
        with pymupdf.open("font16.pdf") as doc:
            expected = doc[0].get_text()
        assert exercise("font16.pdf", "font16.txt").decode() == expected + "\f"
        break


def mixed_grid(exercise):
    # A deterministic mixed-script grid with punctuation, whitespace and astral symbols.
    rng = random.Random(1837)
    alphabet = ' ◊€3 <>@à\t\n"日本語=01xyz,\u0300\u200eʃ⋆♡🐧'
    rows = [[f"header{i}" for i in range(20)]]
    for _ in range(199):
        rows.append(
            ["".join(rng.choices(alphabet, k=rng.randrange(1, 25))) for _ in range(20)]
        )
    with open("mixed-grid16.csv", "w", newline="") as f:
        csv.writer(f).writerows(rows)
    exercise("mixed-grid16.csv", "mixed-grid16.ods")
    exercise("mixed-grid16.ods", "mixed-grid16.xlsx")
    wb = openpyxl.load_workbook("mixed-grid16.xlsx", read_only=True)
    assert list(wb.active.values) == list(map(tuple, rows))
    wb.close()
    exercise("mixed-grid16.xlsx", "mixed-out16.ods")
    decoded = json.loads(exercise("mixed-out16.ods", "mixed-out16.json"))
    assert decoded["sheets"][0]["rows"] == rows


def check(exe, exercise, convert):
    test_write(exercise, convert)
    for ext in ("json", "jsonl", "csv", "tsv"):
        src = {"json": "flat16.json", "jsonl": "rows16.jsonl"}.get(
            ext, "source16." + ext
        )
        note = invoke(exe, "plan", src, "plan16.ods")["note"]
        assert "--sheet" not in note and "Sheet1" in note
        assert (
            invoke(exe, "plan", src, "plan16.ods", "--sheet", "1", code=2)["status"]
            == "unsupported"
        )
    assert "--sheet" in invoke(exe, "plan", "from16csv.ods", "plan16.xlsx")["note"]
    test_read(exe, exercise, convert)
    external(exercise)
    mixed_grid(exercise)
    unicode_maps(exercise, convert)
    print("OpenDocument, repeated cells, sheet selection, XLSX interchange and HTML OK")
