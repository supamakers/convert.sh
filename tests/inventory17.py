"""Check archive metadata only, with literal path cells in both workbooks."""

import lzma
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from openpyxl import load_workbook


def check(exercise, convert):
    files = {
        "=SUM(1,2)": b"private member payload",
        "+1": b"a",
        "-3": b"",
        "@name": b"b",
        "logs17/": b"",
        "logs17/東京&data.txt": b"test",
    }
    expected = [("path", "bytes", "directory")]
    with zipfile.ZipFile("inventory17.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
            expected.append(
                (name.rstrip("/"), str(len(data)), str(name.endswith("/")).lower())
            )

    for ext in ("tar", "tgz", "tzst"):
        convert("inventory17.zip", "inventory17." + ext)
    Path("inventory17.txz").write_bytes(
        lzma.compress(Path("inventory17.tar").read_bytes())
    )
    for src in ("zip", "tar", "tgz", "tzst", "txz"):
        name = "inventory17." + src
        for dst in ("ods", "xlsx"):
            path = name + "." + dst
            exercise(name, path)
            with zipfile.ZipFile(path) as book:
                assert book.testzip() is None
                for entry in book.namelist():
                    assert b"private member payload" not in book.read(entry)
                if dst == "xlsx":
                    sheet = load_workbook(path).active
                    assert list(sheet.values) == expected
                    assert all(c.data_type == "s" for row in sheet for c in row)
                else:
                    table = ET.fromstring(book.read("content.xml"))
                    rows = []
                    for row in table.findall(".//{*}table-row"):
                        cells = row.findall("./{*}table-cell")
                        for c in cells:
                            attrs = {
                                key.split("}")[-1]: value
                                for key, value in c.attrib.items()
                            }
                            assert attrs == {"value-type": "string"}
                        rows.append(tuple("".join(c.itertext()) for c in cells))
                    assert rows == expected
    assert not any(Path(name).exists() for name in files)
    with zipfile.ZipFile("invalid-inventory17.zip", "w") as z:
        z.writestr("../escape", b"refuse")
    for ext in ("xlsx", "ods"):
        path = "invalid-inventory17." + ext
        convert("invalid-inventory17.zip", path, 5)
        assert not Path(path).exists()
    print(
        "10 archive workbook routes, literal formula-like paths and traversal rejection OK"
    )
