"""Independent package readers, PDF structure checks and negative cases."""

import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import docx
import openpyxl
import pptx
from PIL import Image

from odf15 import package
from pdf14 import stream


def pdf_structure(data, pages):
    assert data.startswith(b"%PDF-1.4\n")
    start = int(data.rsplit(b"startxref\n", 1)[1].splitlines()[0])
    table = data[start:].splitlines()
    assert table[0] == b"xref"
    objects = int(table[1].split()[1])
    assert objects >= 4 + 2 * pages
    for n in range(1, objects):
        offset = int(table[2 + n].split()[0])
        assert data[offset:].startswith(f"{n} 0 obj\n".encode())
    for match in re.finditer(rb"/Length (\d+) >>\nstream\n", data):
        end = match.end() + int(match.group(1))
        assert data[end:].startswith(b"\nendstream\nendobj")
    assert data.count(b"/Type /Page ") == pages


def selected(exe, src, dst, option, n, code=0):
    result = subprocess.run(
        [exe, src, dst, option, str(n)],
        env={**os.environ, "PATH": "/nonexistent"},
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == code, (src, dst, result)
    if code == 5:
        assert not Path(dst).exists()
        assert json.loads(result.stdout)["status"] == "selection_out_of_range"


def publishing(exe, exercise, convert):
    label = r"Café <&> (\) €"
    Path("book18.txt").write_text(label + "\nBody\n\f\fLast")
    pdf_structure(exercise("book18.txt", "book18.pdf"), 3)
    text = exercise("book18.pdf", "read18.txt").decode()
    assert [p.strip() for p in text.split("\f")] == [label + "\nBody", "", "Last", ""]
    if shutil.which("pdftotext"):
        external = subprocess.check_output(["pdftotext", "book18.pdf", "-"]).decode()
        assert label in external and "Last" in external
    for dst in ("docx", "odt"):
        exercise("book18.pdf", f"frompdf18.{dst}")
        txt = exercise(f"frompdf18.{dst}", f"from{dst}18.txt").decode()
        assert txt.count("\f") == 2 and label in txt and "Last" in txt
    assert docx.Document("frompdf18.docx").paragraphs[0].text == label
    Path("notes18.md").write_text("# Opening\nBody\n# Closing\nLast")
    word = docx.Document()
    word.add_heading("Opening", 1)
    word.add_page_break()
    word.add_paragraph("Closing")
    word.save("notes18.docx")
    package("notes18.odt", "<text:p>Opening</text:p><text:p>Closing</text:p>")
    for src, pages in [("md", 2), ("docx", 2), ("odt", 1)]:
        pdf_structure(exercise("notes18." + src, f"{src}18.pdf"), pages)
        assert b"Closing" in exercise(f"{src}18.pdf", f"{src}18.txt")
    Path("wrap18.txt").write_text("A" * 4201)
    pdf_structure(exercise("wrap18.txt", "wrap18.pdf"), 2)
    assert exercise("wrap18.pdf", "wrapped18.txt").count(b"A") == 4201
    Path("unicode18.txt").write_text("日本語 & <X>\n" + "été " * 320)
    convert("unicode18.txt", "unknown18.pdf", 5)
    assert not Path("unknown18.pdf").exists()
    Path("empty18.txt").write_text("")
    convert("empty18.txt", "blank18.pdf", 6)
    Path("control18.txt").write_bytes(b"invalid\0text")
    for dst in ("pdf", "odp", "pptx"):
        convert("control18.txt", f"control18.{dst}", 5)
        assert not Path(f"control18.{dst}").exists()
    for ext, sep in [("csv", ","), ("tsv", "\t")]:
        Path("rows18." + ext).write_text("ID" + sep + "Name\n1" + sep + "James\n")
        pdf_structure(exercise("rows18." + ext, f"rows{ext}18.pdf"), 1)
        assert b"James" in exercise(f"rows{ext}18.pdf", f"rows{ext}18.txt")
    exercise("rows18.csv", "rows18.ods")
    pdf_structure(exercise("rows18.ods", "ods18.pdf"), 1)
    assert b"James" in exercise("ods18.pdf", "ods18.txt")
    wb = openpyxl.Workbook()
    wb.active["A1"] = "First"
    wb.create_sheet("Hidden")["B1"] = "Secret"
    wb["Hidden"].sheet_state = "hidden"
    wb.save("rows18.xlsx")
    pdf_structure(exercise("rows18.xlsx", "xlsx18.pdf"), 2)
    plain = exercise("xlsx18.pdf", "xlsx18.txt")
    assert b"First" in plain and b"Secret" in plain
    selected(exe, "rows18.xlsx", "single18.pdf", "--sheet", 2)
    plain = exercise("single18.pdf", "single18.txt")
    assert b"First" not in plain and b"Secret" in plain
    selected(exe, "rows18.ods", "missing18.pdf", "--sheet", 2, 5)


def slides(exercise):
    for dst in ("pptx", "odp"):
        for src in ("txt", "md", "docx", "odt", "pdf"):
            stem = "book18" if src in ("txt", "pdf") else "notes18"
            exercise(f"{stem}.{src}", f"from-{src}18.{dst}")
        exercise("unicode18.txt", f"utf18.{dst}")
        txt = exercise(f"utf18.{dst}", f"utf-{dst}18.txt").decode()
        assert "日本語 & <X>" in txt and txt.count("été") == 320
    ppt = pptx.Presentation("from-txt18.pptx")
    assert len(ppt.slides) == 3 and len(ppt.slide_layouts) == 1
    assert ppt.slides[0].shapes.title.text.startswith("Café <&>")
    assert ppt.slides[0].shapes[1].text == "Body"
    assert ppt.slides[2].shapes.title.text == "Last"
    assert ppt.slide_width * 9 == ppt.slide_height * 16
    with zipfile.ZipFile("from-txt18.odp") as book:
        first = book.infolist()[0]
        assert (
            first.filename == "mimetype"
            and first.compress_type == 0
            and not first.extra
        )
        assert book.read(first) == b"application/vnd.oasis.opendocument.presentation"
        tree = ET.fromstring(book.read("content.xml"))
        assert len(tree.findall(".//{*}page")) == 3
        ET.fromstring(book.read("styles.xml"))
    try:
        from odf.opendocument import load
        from odf.draw import Page
    except ImportError:
        pass
    else:
        assert len(load("from-txt18.odp").getElementsByType(Page)) == 3
    for src, dst in (("pptx", "odp"), ("odp", "pptx")):
        exercise("from-md18." + src, "cross18." + dst)
        pdf_structure(exercise("cross18." + dst, "cross18-" + dst + ".pdf"), 2)
        txt = exercise("cross18-" + dst + ".pdf", "cross18-" + dst + ".txt")
        assert b"Opening" in txt and b"Closing" in txt and b"Slide" not in txt


def partial_image(exercise):
    # 2×1 Flate image, scaled to 10×4 points at (3, 1) in PDF coordinates.
    bitmap = stream(bytes([255, 0, 0, 0, 0, 255])).replace(
        b"<< /Length",
        b"<< /Type /XObject /Subtype /Image /Width 2 /Height 1 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Length",
    )
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 1 /Kids [3 0 R] /MediaBox [0 0 20 10] >>",
        b"<< /Type /Page /Parent 2 0 R /Resources << /XObject << /Im 5 0 R >> >> /Contents 4 0 R >>",
        stream(b"q 10 0 0 4 3 1 cm /Im Do Q"),
        bitmap,
    ]
    raw = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(raw))
        raw.extend(b"%d 0 obj\n" % i + obj + b"\nendobj\n")
    pos = len(raw)
    raw.extend(b"xref\n0 6\n0000000000 65535 f \n")
    for start in offsets:
        raw.extend(b"%010d 00000 n \n" % start)
    raw.extend(b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % pos)
    Path("inset18.pdf").write_bytes(raw)
    exercise("inset18.pdf", "inset18.png")
    result = Image.open("inset18.png").convert("RGB")
    assert result.size == (20, 10)
    assert result.getpixel((3, 5)) == (255, 0, 0)
    assert result.getpixel((12, 8)) == (0, 0, 255)
    assert result.getpixel((2, 5)) == result.getpixel((5, 9)) == (255, 255, 255)


def picture_pages(exe, exercise, convert):
    formats = "png jpeg webp bmp qoi gif ppm ff ico tga tiff pgm pbm pam".split()
    color = (190, 15, 70)
    source = Image.new("RGB", (32, 24), color)
    source.save("base18.png")
    source.save(
        "base18.apng",
        format="PNG",
        save_all=True,
        append_images=[Image.new("RGB", source.size, "green")],
    )
    source.save("pillow18.pdf", format="PDF", resolution=72)
    Path("base18.svg").write_text(
        '<svg width="32" height="24"><rect width="32" height="24" fill="red"/></svg>'
    )
    for ext in formats[1:]:
        exercise("base18.png", "base18." + ext)
    for ext in formats + ["apng", "svg"]:
        pdf_structure(exercise("base18." + ext, f"img18-{ext}.pdf"), 1)
    for ext in formats:
        exercise("img18-png.pdf", "restore18." + ext)
    assert Image.open("restore18.png").convert("RGB").tobytes() == source.tobytes()
    # Pillow 11 writes an impossible generation 65536 for the free object.
    # Correct the reserved xref entry without changing any object offsets.
    dct = Path("pillow18.pdf")
    dct.write_bytes(
        dct.read_bytes().replace(b"0000000000 65536 f", b"0000000000 65535 f")
    )
    exercise("pillow18.pdf", "dct18.png")
    assert Image.open("dct18.png").size == source.size
    Image.new("RGBA", (2, 2), (255, 0, 0, 128)).save("matte18.png")
    exercise("matte18.png", "matte18.pdf")
    exercise("matte18.pdf", "flat18.png")
    assert Image.open("flat18.png").convert("RGB").getpixel((0, 0)) == (255, 127, 127)
    selected(exe, "book18.pdf", "render18.png", "--page", 3)
    image = Image.open("render18.png")
    assert image.size == (612, 792)
    assert image.convert("L").crop((48, 40, 75, 55)).getextrema() == (0, 255)
    selected(exe, "book18.pdf", "missing18.png", "--page", 4, 5)
    raw = Path("img18-png.pdf").read_bytes()
    Path("cropped18.pdf").write_bytes(raw.replace(b"q 32 0 0 24", b"q 32 1 0 24"))
    convert("cropped18.pdf", "incomplete18.png", 5)
    assert not Path("incomplete18.png").exists()


def typography(exercise):
    Path("style18.html").write_text(
        "<h1>Heading</h1><p>Normal <b>heavy</b> <i>italic</i> <b><i>both</i></b></p><script>private</script>"
    )
    Path("style18.rtf").write_text(
        r"{\rtf1\ansi Normal {\b heavy} {\i italic} {\b\i both}}"
    )
    Path("style18.md").write_text("# Heading\n\nNormal **heavy** *italic* ***both***")
    for ext in ("html", "rtf", "md"):
        data = exercise(f"style18.{ext}", f"style-{ext}18.pdf")
        pdf_structure(data, 1)
        assert b"/F2 " in data and b"/F3 10 Tf" in data and b"/F4 10 Tf" in data
        text = exercise(f"style-{ext}18.pdf", f"style-{ext}18.txt")
        assert b"Normal heavy italic both" in text and b"private" not in text, text
    value = "Привет κόσμε"
    Path("greek18.txt").write_text(value)
    data = exercise("greek18.txt", "greek18.pdf")
    pdf_structure(data, 1)
    assert b"/Subtype /Type3" in data and b"/ToUnicode" in data
    assert exercise("greek18.pdf", "utf-read18.txt").decode().strip() == value
    if shutil.which("pdftotext"):
        assert (
            subprocess.check_output(["pdftotext", "greek18.pdf", "-"]).decode().strip()
            == value
        )
    if shutil.which("pdftoppm"):
        subprocess.run(
            ["pdftoppm", "-r", "72", "-png", "-singlefile", "greek18.pdf", "greek18"],
            check=True,
            timeout=10,
        )
        assert (
            Image.open("greek18.png")
            .convert("L")
            .crop((48, 42, 120, 54))
            .getextrema()[0]
            < 128
        )


def check(exe, exercise, convert):
    original = Path.cwd()
    with tempfile.TemporaryDirectory() as root:
        try:
            os.chdir(root)
            typography(exercise)
            publishing(exe, exercise, convert)
            slides(exercise)
            picture_pages(exe, exercise, convert)
            partial_image(exercise)
        finally:
            os.chdir(original)
    print("PDF output, page previews and editable PPTX/ODP packages OK")
