"""PDF font encoding, page tree order and stream order interoperability tests."""

import json
import shutil
import subprocess
import zlib
from pathlib import Path


def stream(content):
    compressed = zlib.compress(content)
    return (
        b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(compressed)
        + compressed
        + b"\nendstream"
    )


def sample(name, extra=b"", code="Café"):
    # Page 6 precedes page 4, inherits its resources, and draws two text
    # objects in separate streams. Page 4 overrides its inherited encoding.
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 2 /Kids [6 0 R 4 0 R] /MediaBox [0 0 500 500] /Resources 9 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Page /Parent 2 0 R /Resources << /Font << /F 8 0 R >> >> /Contents 5 0 R >>",
        stream(b"BT /F 12 Tf 25 400 Td (Cr\\217me) Tj ET"),
        b"<< /Type /Page /Parent 2 0 R /Contents [7 0 R 10 0 R] >>",
        stream(
            b"BT /F 12 Tf 25 400 Td [<"
            + code.encode("cp1252").hex().encode()
            + b"> -250 (\\20025)] TJ ET"
        ),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /MacRomanEncoding >>",
        b"<< /Font << /F 3 0 R " + extra + b" >> >>",
        stream(b"BT /F 12 Tf 25 380 Td (\\223Quotes\\224 \\227 \\205) Tj ET"),
    ]
    raw = bytearray(b"%PDF-1.5\n")
    offsets = []
    for n, obj in enumerate(objs, 1):
        offsets.append(len(raw))
        raw.extend(b"%d 0 obj\n" % n + obj + b"\nendobj\n")
    start = len(raw)
    raw.extend(b"xref\n0 11\n0000000000 65535 f \n")
    for offset in offsets:
        raw.extend(b"%010d 00000 n \n" % offset)
    raw.extend(b"trailer\n<< /Root 1 0 R /Size 11 >>\nstartxref\n%d\n%%%%EOF\n" % start)
    Path(name).write_bytes(raw)


def check(exercise, convert):
    source = "encoded14.pdf"
    sample(source)
    expected = ["Café €25\n“Quotes” — …\n", "Crème\n"]
    text = exercise(source, "encoded14.txt").decode()
    assert text == "".join(line + "\f" for line in expected), repr(text)
    if shutil.which("pdftotext"):
        independent = subprocess.check_output(
            ["pdftotext", "-raw", source, "-"], timeout=10
        )
        assert independent.decode().replace("\n\f", "\f") == text.replace(
            "\n\f", "\f"
        ), independent
    records = json.loads(exercise(source, "encoded14.json"))
    assert records == [{"page": i + 1, "text": t} for i, t in enumerate(expected)]
    assert [
        json.loads(line) for line in exercise(source, "encoded14.jsonl").splitlines()
    ] == records
    md = exercise(source, "encoded14.md").decode()
    assert md == "## Page 1\n\nCafé €25  \n“Quotes” — …\n\n## Page 2\n\nCrème\n\n"
    sample("mixed14.pdf", extra=b"/G 8 0 R")
    sample("formfeed14.pdf", code="A\fB")
    assert exercise("mixed14.pdf", "mixed14.txt").decode() == text
    assert json.loads(exercise("mixed14.pdf", "mixed14.json")) == records
    for stem in ["formfeed14"]:
        for ext in ["json", "txt"]:
            target = f"{stem}.{ext}"
            convert(stem + ".pdf", target, 5)
            assert not Path(target).exists()
    # An additional real PDF writer is optional on contributor machines.
    try:
        import pymupdf
    except ImportError:
        pass
    else:
        with pymupdf.open() as doc:
            page = doc.new_page()
            page.insert_text((70, 60), "Résumé")
            page.insert_text((70, 90), "München")
            doc.save("real14.pdf", deflate=True)
        with pymupdf.open("real14.pdf") as doc:
            assert (
                exercise("real14.pdf", "real14.txt").decode()
                == doc[0].get_text() + "\f"
            )
    print("PDF WinAnsi and MacRoman mapping, inherited resources and page order OK")
