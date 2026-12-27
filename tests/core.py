"""Exercise the complete launch contract using independent writers and readers.

Run against the workspace build, or pass the exact path to an installed binary.
The converter and its planning calls have no external tools in PATH.
"""

import csv
import io
import json
import os
from array import array
import subprocess
import sys
import tempfile
from pathlib import Path

import docx
import openpyxl
import pptx
import pymupdf
from PIL import Image, ImageChops, ImageStat

ROOT = Path(__file__).resolve().parents[1]
LAUNCH = {
    "jpeg": "png webp pdf", "png": "jpeg webp pdf", "webp": "jpeg png",
    "pdf": "md txt", "docx": "md txt", "pptx": "md txt",
    "md": "html docx pdf", "html": "md",
    "xlsx": "csv", "csv": "xlsx json", "json": "csv jsonl", "jsonl": "json",
    "mov": "mp4", "mp4": "mp3 gif jpeg", "wav": "mp3", "m4a": "mp3",
}
EXPECTED = {(s, t) for s, targets in LAUNCH.items() for t in targets.split()}


def command(exe, *args, code=0):
    result = subprocess.run(
        [exe, *args], env={**os.environ, "PATH": "/nonexistent"},
        capture_output=True, timeout=60,
    )
    assert result.returncode == code, (args, result.returncode, result.stdout, result.stderr)
    return json.loads(result.stdout)


def ff(*args):
    return subprocess.check_output(
        ["ffmpeg", "-nostdin", "-v", "error", "-xerror", *args], timeout=60
    )


def documents():
    pdf = pymupdf.open()
    doc = docx.Document()
    deck = pptx.Presentation()
    for label in ["Atlas review", "Next steps"]:
        pdf.new_page().insert_text((64, 84), label, fontsize=20)
        doc.add_heading(label, level=1)
        doc.add_paragraph("Weekly notes & tasks")
        page = deck.slides.add_slide(deck.slide_layouts[1])
        page.shapes.title.text = label
        page.placeholders[1].text = "Weekly notes & tasks"
    pdf.save("input.pdf", deflate=True)
    pdf.close()
    deck.save("input.pptx")
    doc.save("input.docx")
    Path("input.md").write_text("# Atlas review\n\nA **quarterly** update.\n\n## Next steps\n\nCafé\n")
    Path("input.html").write_text(
        '<html><body><script>IGNORE</script><h1>Atlas review</h1>'
        '<p hidden>IGNORE</p><p>Next steps</p></body></html>'
    )


def fixtures():
    documents()
    photo = Image.new("RGB", (160, 96))
    photo.putdata([(x, 2*y, x//2+y) for y in range(96) for x in range(160)])
    for ext in ("png", "jpeg", "webp"):
        photo.save("input." + ext, quality=94)
    rows = [["id", "description"], ["0004", 'Café, "北"'], ["0012", "two\nlines"], ["0100", "=1+1"]]
    with open("input.csv", "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerows(rows)
    book = openpyxl.Workbook()
    for row in rows:
        book.active.append(row)
    book.active["B4"].data_type = "s"
    book.save("input.xlsx")
    objects = [dict(zip(rows[0], values)) for values in rows[1:]]
    Path("input.json").write_text(json.dumps(objects, ensure_ascii=False))
    Path("input.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in objects))
    ff("-f", "lavfi", "-i", "anoisesrc=d=1:r=48000:seed=41:a=0.12", "-c:a", "pcm_s16le", "input.wav")
    ff("-i", "input.wav", "-c:a", "aac", "input.m4a")
    ff("-f", "lavfi", "-i", "testsrc2=s=160x96:r=10:d=1", "-i", "input.m4a",
       "-c:v", "libx264", "-bf", "2", "-c:a", "copy", "input.mp4")
    ff("-i", "input.mp4", "-c", "copy", "input.mov")
    return rows, objects


def validate(src, dst, output, rows, objects):
    if src in ("jpeg", "png", "webp"):
        original = Image.open("input." + src).convert("RGB")
        if dst == "pdf":
            with pymupdf.open(output) as doc:
                assert len(doc) == 1
                pixels = doc[0].get_pixmap()
                actual = Image.frombytes("RGB", (pixels.width, pixels.height), pixels.samples)
        else:
            actual = Image.open(output).convert("RGB")
        assert actual.size == original.size
        assert max(ImageStat.Stat(ImageChops.difference(actual, original)).mean) < 7
    elif dst in ("md", "txt", "html", "pdf", "docx"):
        if dst == "docx":
            text = " ".join(p.text for p in docx.Document(output).paragraphs)
        elif dst == "pdf":
            with pymupdf.open(output) as doc:
                text = "".join(page.get_text() for page in doc)
        else:
            text = output.read_text()
        assert text.index("Atlas review") < text.index("Next steps") and "IGNORE" not in text
        if src == "md":
            assert "Café" in text and "quarterly" in text
    elif dst == "xlsx":
        page = openpyxl.load_workbook(output).active
        assert [list(r) for r in page.values] == rows
        assert page["B4"].data_type == "s"
    elif dst == "csv":
        assert list(csv.reader(io.StringIO(output.read_text()))) == rows
    elif dst == "json":
        assert json.loads(output.read_bytes()) == objects
    elif dst == "jsonl":
        assert list(map(json.loads, output.read_text().splitlines())) == objects
    elif dst == "mp4":
        for stream, encoding in [("v:0", "rawvideo"), ("a:0", "s16le")]:
            def decode(path):
                return ff("-i", path, "-map", "0:" + stream, "-f", encoding, "-")
            assert decode(output) == decode("input.mov")
    elif dst == "gif":
        with Image.open(output) as animation:
            assert animation.n_frames == 10 and animation.size == (160, 96)
            for i in range(10):
                animation.seek(i)
                assert animation.info["duration"] == 100
    elif dst == "jpeg":
        assert Image.open(output).size == (160, 96)
    elif dst == "mp3":
        raw = ff("-i", output, "-ac", "1", "-ar", "48000", "-f", "s16le", "-")
        assert abs(len(raw) // 2 - 48000) < 2400 and max(array("h", raw)) > 100
    else:
        raise AssertionError((src, dst))


def check(exe):
    def call(*args, **kwargs):
        return command(exe, *args, **kwargs)

    health = call("doctor")
    core = call("formats", "--core")
    assert health["core_pairs"] == core["pairs"] == len(EXPECTED) == 30
    assert {(r["source"], t) for r in core["routes"] for t in r["targets"]} == EXPECTED
    assert call("formats", "--from", "JPG", "--core")["pairs"] == 3
    assert call("formats", "--core", "--from", "txt")["pairs"] == 0
    call("formats", "--core", "--from", "bogus", code=2)
    rows, objects = fixtures()
    for src, dst in sorted(EXPECTED):
        source = Path("input." + src)
        data = source.read_bytes()
        output = Path(f"core {src} β.{dst}")
        plan = call("plan", source, output)
        assert not output.exists() and plan["status"] == "planned"
        result = call(source, output)
        assert plan["tier"] == result["tier"] == "core"
        assert result["status"] == "ok" and result["bytes"] == output.stat().st_size > 0
        assert plan["engine"] == result["engine"] and plan["output"] == str(output)
        original = output.read_bytes()
        assert call(source, output, code=4)["status"] == "output_exists"
        assert original == output.read_bytes() and source.read_bytes() == data
        validate(src, dst, output, rows, objects)
        invalid = Path("invalid." + src)
        invalid.write_bytes(bytes([255, 0, 129, 25]))
        refused = Path("invalid-" + src + "." + dst)
        assert call(invalid, refused, code=5)["bytes"] == 0
        assert not refused.exists()
    assert call("plan", "input.md", "extra.epub")["tier"] == "experimental"
    # Common content-level failures, including an actual scan with no text layer.
    with pymupdf.open() as scan:
        page = scan.new_page(width=160, height=96)
        page.insert_image(page.rect, filename="input.jpeg")
        scan.save("scan.pdf")
    Image.new("RGBA", (32, 32), (20, 30, 40, 70)).save("alpha.png")
    Path("ragged.csv").write_text("id,value\n1\n")
    Path("nested.json").write_text('[{"id": {"key": "a"}}]')
    ff("-i", "input.mp4", "-an", "-c", "copy", "silent.mp4")
    for src, dst, code in [("scan.pdf", "scan.txt", 6), ("alpha.png", "alpha.jpg", 5),
                           ("ragged.csv", "ragged.json", 5), ("nested.json", "nested.csv", 5),
                           ("silent.mp4", "silent.mp3", 5)]:
        assert call(src, dst, code=code)["bytes"] == 0 and not Path(dst).exists()
    print("All 30 core routes passed planning, content, tier, malformed input and no-overwrite checks")


if __name__ == "__main__":
    binary = Path(sys.argv[1]).absolute() if len(sys.argv) > 1 else ROOT / "dist/convert.sh"
    with tempfile.TemporaryDirectory() as temp:
        os.chdir(temp)
        check(binary)
