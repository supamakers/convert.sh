"""BIFF8 workbook output, Unicode continuation boundaries and sheet selection."""

import csv
import io
import json
import os
import struct
import tempfile
from pathlib import Path

import openpyxl
import xlsxwriter

from office14 import invoke
from docs16 import package as ods_package


def assert_book(filename, expected, exercise):
    data = Path(filename).read_bytes()
    assert data.startswith(bytes.fromhex("d0cf11e0a1b11ae1"))
    assert len(data) % 512 == 0 and 5632 <= len(data) <= 8388608
    # Independently walk the contiguous Workbook stream in our CFB v3 writer.
    assert data[640:656].decode("utf-16le") == "Workbook"
    position = 1024
    records = []
    ends = 0
    while ends < 2:
        kind, size = struct.unpack_from("<HH", data, position)
        assert size <= 8224 and position + 4 + size <= len(data)
        records.append(kind)
        assert kind not in (6, 47)  # FORMULA, FILEPASS
        if kind == 133:
            target = struct.unpack_from("<I", data, position + 4)[0]
            assert data[1024 + target : 1024 + target + 2] == b"\x09\x08"
        ends += kind == 10
        position += size + 4
    assert records.count(253) == sum(map(len, expected))
    assert records.count(252) == 1
    if len(data) > 65536:
        assert 60 in records  # CONTINUE
    actual = json.loads(exercise(filename, filename + ".json"))
    assert actual == {"sheets": [{"name": "Sheet1", "rows": expected}]}
    try:
        import xlrd
    except ImportError:
        return
    book = xlrd.open_workbook(filename, formatting_info=True)
    assert book.biff_version == 80 and book.sheet_names() == ["Sheet1"]
    sheet = book.sheet_by_index(0)
    assert sheet.nrows == len(expected) and sheet.ncols == len(expected[0])
    for i, row in enumerate(expected):
        assert sheet.row_values(i) == row, i
        assert all(cell.ctype == xlrd.XL_CELL_TEXT for cell in sheet.row(i))


def output(exe, exercise, convert):
    rows = [
        ["ID", "Note", "Literal", "Empty"],
        ["0007", 'café, 東京\n"quote"\t🌟', "=3+3", ""],
        ["0007", "a" * 32767, "+123", "  "],
        ["A", "日" * 4093 + "🧭" * 4000 + "é" * 11990, "@sum", ""],
    ]
    for ext, sep in [("csv", ","), ("tsv", "\t")]:
        buf = io.StringIO(newline="")
        csv.writer(buf, delimiter=sep).writerows(rows)
        Path("table." + ext).write_bytes(buf.getvalue().encode("utf-8-sig"))
        target = ext + ".xls"
        exercise("table." + ext, target)
        assert_book(target, rows, exercise)
    assert Path("csv.xls").read_bytes() == Path("tsv.xls").read_bytes()

    Path("small.csv").write_text("code,value\n007,=PAYLOAD()\n")
    exercise("small.csv", "small.ods")
    exercise("small.ods", "small.xls")
    assert_book("small.xls", [["code", "value"], ["007", "=PAYLOAD()"]], exercise)

    with xlsxwriter.Workbook("source.xlsx") as book:
        page = book.add_worksheet("Budget")
        page.write_row(0, 0, ["Code", "Total"])
        page.write_string(1, 0, "00042")
        page.write_formula(1, 1, "=21*2", None, 42)
    exercise("source.xlsx", "cached.xls")
    assert_book("cached.xls", [["Code", "Total"], ["00042", "42"]], exercise)

    book = openpyxl.Workbook()
    book.active["A1"] = "=1+1"
    hidden = book.create_sheet("Hidden")
    hidden.sheet_state = "hidden"
    hidden.append(["A", "B"])
    hidden.append(["北", "南"])
    book.save("multi.xlsx")
    assert convert("multi.xlsx", "no.xls", 5)["status"] == "multiple_sheets"
    for index, reason in [("1", "uncached_formula"), ("3", "selection_out_of_range")]:
        error = invoke(exe, "multi.xlsx", "no.xls", "--sheet", index, code=5)
        assert error["status"] == reason
    invoke(exe, "multi.xlsx", "hidden.xls", "--sheet", "2")
    assert_book("hidden.xls", [["A", "B"], ["北", "南"]], exercise)
    ods_package(
        "multi.ods",
        "".join(
            f'<table:table table:name="{name}"><table:table-row><table:table-cell office:value-type="string"><text:p>{name}</text:p></table:table-cell></table:table-row></table:table>'
            for name in ["Intro", "Details"]
        ),
    )
    assert convert("multi.ods", "no.xls", 5)["status"] == "multiple_sheets"
    invoke(exe, "multi.ods", "details.xls", "--sheet", "2")
    assert_book("details.xls", [["Details"]], exercise)
    for data in [b"", b"a,b\nc\n", b"\xff", b"bad\x00cell", b'"unclosed']:
        Path("bad.csv").write_bytes(data)
        convert("bad.csv", "no.xls", 5)
    for data in [
        "a" * 32768,
        "😀" * 16384,
        "1," * 256 + "1",
        "1\n" * 65537,
        ("a," * 255 + "z\n") * 1954,
    ]:
        Path("large.csv").write_text(data)
        assert convert("large.csv", "no.xls", 5)["status"] == "office_limit"
    # Exercise an additional DIFAT sector with a compact CSV that expands
    # into UTF-16 strings. The next input fits the input cap but the generated
    # BIFF stream exceeds the workbook output cap.
    values = [[f"{i:03d}北" + "x" * 15500] for i in range(240)]
    Path("chained.csv").write_text("".join(row[0] + "\n" for row in values))
    raw = exercise("chained.csv", "chained.xls")
    assert struct.unpack_from("<I", raw, 44)[0] > 109
    assert struct.unpack_from("<I", raw, 72)[0] == 1
    assert_book("chained.xls", values, exercise)
    Path("oversize.csv").write_text(
        "".join(f"{i}北" + "x" * 18100 + "\n" for i in range(240))
    )
    assert convert("oversize.csv", "no.xls", 5)["status"] == "office_limit"
    assert not Path("no.xls").exists()


def check(exe, exercise, convert):
    old = Path.cwd()
    with tempfile.TemporaryDirectory() as root:
        try:
            os.chdir(root)
            output(exe, exercise, convert)
        finally:
            os.chdir(old)
    print("BIFF8 shared strings, UTF-16 continuation, cached values and limits OK")
