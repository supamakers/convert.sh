"""Measure end-to-end CLI conversions on deterministic inputs. Never time validation."""
import argparse
import hashlib
import json
import os
import platform
from pathlib import Path
from statistics import median
import subprocess
import tempfile
from time import perf_counter_ns

from PIL import Image, ImageChops
import docx
import pymupdf


def fixtures():
    with open("orders.csv", "w", encoding="utf8", newline="") as f:
        f.write("id,item,qty\n")
        for i in range(10000):
            f.write(f'{i:06d},"Pencils, blue",{i % 7}\n')
    pdf = pymupdf.open()
    for i in range(50):
        page = pdf.new_page()
        page.insert_text((60, 60), f"Dispatch report {i:03d}\n" + "Pencils, blue. Check quantities.\n" * 30)
    pdf.save("report.pdf", deflate=True, no_new_id=True)
    pdf.close()
    Path("notes.md").write_text("# Project notes\n\n" + "".join(
        f"## Section {i}\n\nRead the **weekly** dispatch report.\n\n" for i in range(100)))
    data = bytearray()
    for y in range(1080):
        for x in range(1920):
            data.extend((x % 256, y % 256, (x * y // 64) % 256))
    Image.frombytes("RGB", (1920, 1080), bytes(data)).save("chart.png")


def check(output):
    if output.suffix == ".json":
        rows = json.loads(output.read_bytes())
        assert len(rows) == 10000 and rows[0]["id"] == "000000" and rows[-1]["id"] == "009999"
    if output.suffix == ".txt":
        text = output.read_text()
        assert text.count("Pencils, blue.") == 1500 and "Dispatch report 049" in text
    if output.suffix == ".docx":
        text = "\n".join(p.text for p in docx.Document(output).paragraphs)
        assert "Section 99" in text and text.count("dispatch report") == 100
    if output.suffix == ".webp":
        with Image.open("chart.png") as original, Image.open(output) as result:
            assert result.size == original.size
            assert ImageChops.difference(original, result.convert("RGB")).getbbox() is None


def benchmark(exe, repeats):
    fixtures()
    report = dict(platform=platform.platform(), binary_bytes=exe.stat().st_size,
                  binary_sha256=hashlib.sha256(exe.read_bytes()).hexdigest(), runs=repeats,
                  doctor=json.loads(subprocess.check_output([exe, "doctor"])), measurements=[])
    for name, target in [("orders.csv", "json"), ("report.pdf", "txt"), ("notes.md", "docx"), ("chart.png", "webp")]:
        durations = []
        for i in range(repeats + 1):
            output = Path(f"converted-{i}.{target}")
            args = [exe, name, output]
            start = perf_counter_ns()
            raw = subprocess.check_output(args, env={"PATH": "/nonexistent"}, timeout=90)
            elapsed = (perf_counter_ns() - start) / 1e6
            info = json.loads(raw)
            assert info["status"] == "ok" and info["tier"] == "core" and info["bytes"] == output.stat().st_size
            check(output)
            if i:
                durations.append(round(elapsed, 3))
        report["measurements"].append(dict(source=name, target=target, input_bytes=Path(name).stat().st_size,
                                           output_bytes=info["bytes"], median_ms=median(durations), ms=durations))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=Path(__file__).resolve().parents[1] / "dist/convert.sh")
    parser.add_argument("--runs", type=int, default=7)
    opts = parser.parse_args()
    if opts.runs < 1:
        parser.error("choose at least one timed run")
    path = opts.exe.resolve()
    with tempfile.TemporaryDirectory() as folder:
        previous = Path.cwd()
        try:
            os.chdir(folder)
            print(json.dumps(benchmark(path, opts.runs), indent=2))
        finally:
            os.chdir(previous)
