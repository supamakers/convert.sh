"""External interoperability tests only. The app runs with an empty process search path."""

import base64
import csv
import gzip
import io
import json
import os
import random
import struct
import subprocess
import tempfile
import wave
import zlib
from itertools import permutations
from pathlib import Path

exe = Path(__file__).resolve().parents[1] / "dist" / "convert.sh"


def convert(src, dst, code=0):
    r = subprocess.run(
        [exe, src, dst],
        capture_output=True,
        timeout=30,
        env={**os.environ, "PATH": "/nonexistent"},
    )
    assert r.returncode == code, (src, dst, r.returncode, r.stdout, r.stderr)
    result = json.loads(r.stdout)
    if code == 0:
        assert (
            result["status"] == "ok" and Path(dst).stat().st_size == result["bytes"] > 0
        )
    return result


def ff(*args):
    return subprocess.check_output(
        ["ffmpeg", "-v", "error", "-nostdin", *args], timeout=30
    )


def pixels(src):
    return ff("-i", src, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgba", "-")


def pcm(src):
    return ff("-i", src, "-f", "s16le", "-")


def pdf_file(path, messages):
    kids = " ".join(f"{4+i*2} 0 R" for i in range(len(messages)))
    obj = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(messages)} >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for i, message in enumerate(messages):
        stream = f"BT /F1 12 Tf 20 100 Td ({message}) Tj ET\n" if message else "q Q\n"
        obj += [
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Resources << /Font << /F1 3 0 R >> >> /Contents {5+i*2} 0 R >>",
            f"<< /Length {len(stream)} >>\nstream\n{stream}endstream",
        ]
    data = "%PDF-1.4\n"
    offsets = []
    for i, x in enumerate(obj, 1):
        offsets.append(len(data))
        data += f"{i} 0 obj\n{x}\nendobj\n"
    start = len(data)
    data += (
        f"xref\n0 {len(obj)+1}\n0000000000 65535 f \n"
        + "".join(f"{o:010d} 00000 n \n" for o in offsets)
        + f"trailer\n<< /Size {len(obj)+1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n"
    )
    Path(path).write_bytes(data.encode("ascii"))


def document():
    pdf_file("simple.pdf", ["Hello convert.sh"])
    convert("simple.pdf", "simple.txt")
    assert Path("simple.txt").read_text().strip() == "Hello convert.sh"
    pdf_file("pages.pdf", ["Hello <world>", "", "Last page"])
    pages = json.loads(exercise("pages.pdf", "pages.json"))
    lines = [
        json.loads(line) for line in exercise("pages.pdf", "pages.jsonl").splitlines()
    ]
    assert pages == lines
    assert [(r["page"], r["text"].strip()) for r in pages] == [
        (1, "Hello <world>"),
        (2, ""),
        (3, "Last page"),
    ]
    md = exercise("pages.pdf", "pages.md").decode()
    assert "## Page 2\n\n## Page 3" in md and r"Hello \<world\>" in md
    pdf_file("blank.pdf", ["", ""])
    for suffix in ("txt", "json", "jsonl", "md"):
        target = "blank." + suffix
        assert convert("blank.pdf", target, 6)["status"] == "no_usable_text"
        assert not Path(target).exists()
    print("PDF text, page references, blank pages and Markdown OK")


def audio():
    for ch, rate in [(1, 8000), (2, 44100), (2, 48000)]:
        key = f"{ch}-{rate}"
        rng = random.Random(rate)
        data = bytes(rng.randrange(256) for _ in range(10003 * ch * 2))
        with wave.open(key + ".wav", "wb") as f:
            f.setparams((ch, 2, rate, 0, "NONE", "NONE"))
            f.writeframes(data)
        convert(key + ".wav", key + ".flac")
        assert pcm(key + ".flac") == data
        convert(key + ".flac", key + "-out.wav")
        ff("-i", key + ".wav", key + "-external.flac")
        convert(key + "-external.flac", key + "-external.wav")
        for suffix in ["-out.wav", "-external.wav"]:
            with wave.open(key + suffix, "rb") as f:
                assert f.getparams()[:3] == (ch, 2, rate)
                assert f.readframes(10004) == data
    print("PCM16 audio OK")


def images():
    formats = ["png", "webp", "bmp", "qoi", "jpg"]
    ff("-f", "lavfi", "-i", "testsrc=size=97x65", "-frames:v", "1", "src.png")
    for ext in formats[1:]:
        convert("src.png", "src." + ext)
    count = 0
    for ext in formats:
        src = "src." + ext
        expected = pixels(src)
        for other in formats:
            if other == ext:
                continue
            dst = "from " + ext + "." + other
            convert(src, dst)
            out = pixels(dst)
            assert len(out) == 97 * 65 * 4
            if "jpg" not in (ext, other):
                assert out == expected, (src, dst)
            else:
                assert sum(abs(a - b) for a, b in zip(out, expected)) / len(out) < 14, (
                    src,
                    dst,
                )
            count += 1
    print(count, "image pairs OK")
    ff(
        "-f",
        "lavfi",
        "-i",
        "color=red@0.5:s=32x32,format=rgba",
        "-frames:v",
        "1",
        "alpha.png",
    )
    convert("alpha.png", "alpha.webp")
    assert pixels("alpha.png") == pixels("alpha.webp")
    convert("alpha.png", "alpha.jpg", 5)
    assert not Path("alpha.jpg").exists()
    print("alpha preservation and JPEG rejection OK")


def errors():
    Path("broken.wav").write_bytes(b"RIFF")
    for a, b, code in [
        ("broken.wav", "bad.flac", 5),
        ("simple.pdf", "bad.mp3", 2),
        ("missing.wav", "bad.flac", 3),
    ]:
        convert(a, b, code)
        assert not Path(b).exists()
    Path("protected.webp").write_bytes(b"keep")
    convert("src.png", "protected.webp", 4)
    assert Path("protected.webp").read_bytes() == b"keep"
    print("error handling OK")


visited = set()


def exercise(src, dst):
    convert(src, dst)
    visited.add((src.split(".")[-1], dst.split(".")[-1]))
    return Path(dst).read_bytes()


def all_images():
    # Odd width catches row padding bugs. Use a small monochrome palette
    # for exact GIF encoding, alongside the separate colorful tests above.
    w, h = 97, 65
    gray = bytes(
        255 if (x // 16 + y // 16) % 2 else 0 for y in range(h) for x in range(w)
    )
    Path("grid.ppm").write_bytes(
        b"P6\n97 65\n255\n" + bytes(v for v in gray for _ in range(3))
    )
    group = ["png", "jpeg", "webp", "gif", "bmp", "qoi", "ico", "tga", "ff", "ppm"]
    for f in group[:-1]:
        convert("grid.ppm", "grid." + f)
    Path("grid.svg").write_text(
        '<svg width="97" height="65" xmlns="http://www.w3.org/2000/svg"><rect width="97" height="65" fill="black"/><rect width="48" height="65" fill="white"/></svg>'
    )
    ff("-i", "grid.ppm", "-compression_algo", "lzw", "grid.tiff")
    for ext in ["pgm", "pbm", "pam"]:
        convert("grid.ppm", "grid." + ext)
    for src in group + ["svg", "tiff", "pgm", "pbm", "pam"]:
        if src == "svg":
            expected = (bytes([255]) * 4 * 48 + bytes([0, 0, 0, 255]) * 49) * 65
        elif src == "ff":
            expected = pixels("grid.ppm")
        else:
            expected = pixels("grid." + src)
        for dst in group + ["pbm", "pgm", "pam", "tiff"]:
            if src == dst:
                continue
            output = "grid-" + src + "." + dst
            data = exercise("grid." + src, output)
            if dst == "ff":
                assert data == b"farbfeld" + struct.pack(">II", w, h) + bytes(
                    v for v in expected for _ in range(2)
                )
                continue
            decoded = pixels(output)
            assert len(decoded) == len(expected) == w * h * 4, (
                src,
                dst,
                len(decoded),
                len(expected),
            )
            diff = max(abs(a - b) for a, b in zip(decoded, expected))
            assert diff <= (6 if "jpeg" in (src, dst) or dst == "pbm" else 0), (
                src,
                dst,
                diff,
            )
    Path("vector.svg").write_text(
        """<svg viewBox="0 0 256 32" xmlns="http://www.w3.org/2000/svg">
        <defs><linearGradient id="g"><stop offset="0" stop-color="red"/><stop offset="1" stop-color="blue"/></linearGradient></defs>
        <g transform="translate(8,8)"><path d="M0 0H240V16H0Z" fill="url(#g)"/></g></svg>"""
    )
    convert("vector.svg", "vector.png")
    rgba = pixels("vector.png")
    assert len(rgba) == 256 * 32 * 4 and rgba[3] == 0
    left = (256 * 12 + 10) * 4
    right = (256 * 12 + 245) * 4
    assert rgba[left] > 240 and rgba[right + 2] > 240
    for ext in ["tga", "ff", "ico"]:
        convert("vector.png", "vector." + ext)
        convert("vector." + ext, "back-" + ext + ".png")
        assert pixels("back-" + ext + ".png") == rgba
        Path("bad." + ext).write_bytes(Path("vector." + ext).read_bytes()[:-1])
        convert("bad." + ext, "reject.png", 5)
        assert not Path("reject.png").exists()
    for doc in [
        "<svg><text><textPath>Hello</textPath></text></svg>",
        "<svg><g></svg>",
        '<svg><image href="https://example.org/x"/></svg>',
        '<svg width="8192" height="8192"/>',
    ]:
        Path("bad.svg").write_text(doc)
        convert("bad.svg", "reject.png", 5)
        assert not Path("reject.png").exists()
    Path("bottom.tga").write_bytes(
        struct.pack("<BBB9xHHBB", 0, 0, 2, 1, 2, 24, 0) + bytes([255, 0, 0, 0, 0, 255])
    )
    convert("bottom.tga", "top.png")
    assert pixels("top.png") == bytes([255, 0, 0, 255, 0, 0, 255, 255])
    Path("wide.svg").write_text('<svg width="257" height="1"/>')
    convert("wide.svg", "wide.ico", 5)
    print(
        "196 still image routes, gradients, transparency, dimensions and unsupported SVG elements OK"
    )


def byte_pairs():
    raw = bytes(range(256)) * 51 + b"\xff\x00"

    def zstd(data, *flags):
        return subprocess.check_output(["zstd", "-qc", *flags], input=data)

    packed = {
        "bin": raw,
        "gz": gzip.compress(raw),
        "zlib": zlib.compress(raw),
        "deflate": zlib.compress(raw)[2:-4],
        "zst": zstd(raw),
        "base64": base64.b64encode(raw),
        "hex": raw.hex().encode(),
    }
    unpackers = {
        "bin": lambda b: b,
        "gz": gzip.decompress,
        "zlib": zlib.decompress,
        "deflate": lambda b: zlib.decompress(b, -15),
        "zst": lambda b: zstd(b, "-d"),
        "base64": lambda b: base64.b64decode(b, validate=True),
        "hex": lambda b: bytes.fromhex(b.decode()),
    }
    for ext, data in packed.items():
        Path("sample." + ext).write_bytes(data)
    for a, b in permutations(packed, 2):
        data = exercise("sample." + a, "transcoded-" + a + "." + b)
        assert unpackers[b](data) == raw, (a, b)
    print("All 42 byte stream routes OK")


def data_files():
    expected = [{"id": "0004", "title": 'a,b\n\t"🍐"'}, {"id": "006", "title": ""}]
    for a, b in [("csv", "tsv"), ("tsv", "csv")]:
        with open("sample." + a, "w", newline="", encoding="utf8") as f:
            wr = csv.DictWriter(
                f, fieldnames=["id", "title"], delimiter="," if a == "csv" else "\t"
            )
            wr.writeheader()
            wr.writerows(expected)
        data = exercise("sample." + a, "out." + b)
        assert (
            list(
                csv.DictReader(
                    io.StringIO(data.decode()), delimiter="," if b == "csv" else "\t"
                )
            )
            == expected
        )
        assert json.loads(exercise("sample." + a, a + ".json")) == expected
        assert [
            json.loads(s) for s in exercise("sample." + a, a + ".jsonl").splitlines()
        ] == expected
    obj = [True, None, {"data": "\n🐢", "n": 9007199254740993}, [1e-7, 0.5]]
    Path("array.json").write_text(json.dumps(obj, indent=4))
    assert [
        json.loads(s) for s in exercise("array.json", "array.jsonl").splitlines()
    ] == obj
    assert json.loads(exercise("array.jsonl", "roundtrip.json")) == obj
    Path("demo.toml").write_text('title = "one"\n[app]\nids=[1, 2]\n')
    assert json.loads(exercise("demo.toml", "demo.json")) == {
        "title": "one",
        "app": {"ids": [1, 2]},
    }
    Path("demo.md").write_text("# Title\n\n**Hi**\n\n<script>bad()</script>")
    html = exercise("demo.md", "demo.html")
    assert b"<h1" in html and b"<strong>Hi</strong>" in html and b"<script>" not in html
    cue = "1\n00:00:00,050 --> 00:00:01,900\nLine 1.\nLine 2, yes.\n\n2\n01:00:00,000 --> 01:00:03,777\nHello!"
    Path("a.srt").write_text(cue)
    assert exercise("a.srt", "a.vtt").startswith(
        b"WEBVTT\n\n00:00:00.050 --> 00:00:01.900"
    )
    assert exercise("a.vtt", "b.srt").decode().strip() == cue
    print("Tables, JSON, TOML, Markdown and captions OK")


def negative_cases():
    for ext, dst, content in [
        ("json", "jsonl", b"{}"),
        ("jsonl", "json", b"42\nbad\n"),
        ("tsv", "json", b"x\tx\na\tb"),
        ("csv", "json", b"a,b\n1"),
        ("srt", "vtt", b"1\n00:00:65,000 --> 00:00:00,000\nbad"),
        ("gz", "bin", b"bad"),
        ("pdf", "txt", b"bad"),
        ("png", "jpeg", b"bad"),
    ]:
        Path("invalid." + ext).write_bytes(content)
        convert("invalid." + ext, "invalid-result." + dst, 5)
        assert not Path("invalid-result." + dst).exists()
    Path("sym.png").symlink_to("src.png")
    convert("sym.png", "sym.jpg", 3)
    with open("too-large.bin", "wb") as f:
        f.truncate(8388609)
    convert("too-large.bin", "too-large.gz", 3)
    Path("Mixed.JPG").write_bytes(Path("src.jpg").read_bytes())
    name = 'quote " 🤖.PNG'
    assert (
        json.loads(subprocess.check_output([exe, "plan", "Mixed.JPG", name]))["status"]
        == "planned"
    )
    assert not Path(name).exists()
    assert convert("Mixed.JPG", name)["output"] == name
    print("Plan, mixed case, invalid inputs, size and symlink checks OK")


def agent_flow():
    sandbox = Path.cwd() / "local install"
    env = dict(os.environ, PREFIX=str(sandbox), CODEX_HOME=str(sandbox / "codex"))
    installer = exe.parents[1] / "install.sh"
    subprocess.run([installer, "--codex"], env=env, check=True)
    link = sandbox / "codex/skills/convert-sh/bin/convert.sh"
    assert link.resolve() == sandbox / "bin/convert.sh"

    def call(*args):
        return json.loads(
            subprocess.check_output(
                [link, *args, "--json"], env=dict(env, PATH="/nonexistent")
            )
        )

    assert call("doctor")["native"]
    assert call("plan", "compound.tar.gz", "--to", "tar")["output"] == "compound.tar"
    assert call("plan", "bundle.tar", "--to", "tar.gz")["output"] == "bundle.tar.gz"
    assert "webp" in call("formats", "--from", "JPG")["routes"][0]["targets"]
    dest = Path("sample.jsonl")
    assert (
        call("plan", "sample.csv", "--to", "jsonl")["status"] == "planned"
        and not dest.exists()
    )
    assert call("sample.csv", "--to", "jsonl")["output"] == str(dest)
    assert json.loads(dest.read_bytes().splitlines()[0])["id"] == "0004"
    again = subprocess.run([installer, "--codex"], env=env, capture_output=True)
    assert again.returncode != 0 and link.read_bytes() == exe.read_bytes()
    assert call("plan", "multi.xlsx", "--to", "json")["status"] == "planned"
    assert call("multi.xlsx", "--to", "json")["status"] == "ok"
    assert json.loads(Path("multi.json").read_text())["sheets"][1]["name"] == "other"
    print("Isolated skill installation, CLI discovery and --to OK")


with tempfile.TemporaryDirectory() as d:
    os.chdir(d)
    document()
    import office

    office.documents(exercise, convert)
    office.workbook(exercise, convert)
    audio()
    import media

    media.audio(exercise, convert, ff)
    media.video(exercise, convert, ff)
    import mpeg

    mpeg.mpeg(exercise, convert, ff)
    mpeg.remux(exercise, convert, ff)
    visited.update([("pdf", "txt"), ("wav", "flac"), ("flac", "wav")])
    images()
    errors()
    data_files()
    byte_pairs()
    all_images()
    import archives

    archives.archives(exercise, convert)
    negative_cases()
    import phase8

    phase8.modern(exercise, convert, ff)
    phase8.books(exercise, convert)
    import phase9

    phase9.modern(exercise, convert, ff)
    phase9.encoders(exe, exercise, convert, ff)
    import phase10

    phase10.media(exe, exercise, convert, ff)
    import phase11

    phase11.check(exe, exercise, convert, ff)
    import phase12

    phase12.check(exe, exercise, convert, ff)
    import phase13

    phase13.check(exe, exercise, convert, ff)
    import anim14, office14, graphics14, phase14, pdf14

    anim14.check(exe, exercise, convert, ff)
    office14.run(exe)
    pdf14.check(exercise, convert)
    graphics14.check(exe, exercise)
    phase14.check(exercise, convert, ff)
    import anim15, docs15, ebooks15, graphics15, odf15, fb15, phase15

    anim15.check(exe, exercise, convert, ff)
    docs15.check(exercise, convert)
    ebooks15.check(exercise, convert)
    graphics15.check(exe, exercise)
    odf15.check(exercise, convert)
    fb15.check(exercise, convert)
    phase15.check(exe, exercise, convert, ff)
    import data16, phase16, anim16, docs16, ebooks16, graphics16

    data16.check(exercise, convert)
    phase16.inventory(exercise, convert)
    phase16.audio(exercise, convert, ff)
    phase16.video(exe, exercise, convert, ff)
    docs16.check(exe, exercise, convert)
    ebooks16.check(exercise, convert)
    anim16.check(exe, exercise, convert, ff)
    graphics16.check(exe, exercise)
    import anim17, docs17, ebooks17, graphics17, inventory17, phase17, program17, surround17

    anim17.check(exe, exercise, convert, ff)
    docs17.check(exercise, convert)
    ebooks17.check(exercise, convert)
    graphics17.check(exe, exercise)
    inventory17.check(exercise, convert)
    phase17.check(exercise, convert, ff)
    program17.check(exercise, convert, ff)
    surround17.check(exercise, convert, ff)
    import audio18, books18, containers18, docs18, extras18, legacy18, video18
    audio18.check(exercise, convert, ff)
    video18.check(exe, exercise, convert, ff)
    containers18.check(exercise, convert, ff)
    books18.check(exercise, convert)
    docs18.check(exe, exercise, convert)
    legacy18.check(exe, exercise, convert)
    extras18.batch(exe)
    extras18.data(exercise, convert)
    extras18.stills(exercise, convert)
    import mobi_write, publish18, xls_write
    publish18.check(exercise, convert)
    xls_write.check(exe, exercise, convert)
    mobi_write.check(exercise, convert)
    agent_flow()
    catalog = json.loads(subprocess.check_output([exe, "formats"]))
    declared = {
        (row["source"], target)
        for row in catalog["routes"]
        for target in row["targets"]
    }
    assert declared == visited, declared ^ visited
    assert len(visited) == catalog["pairs"]
    print(
        f"{len(visited)} directed pairs tested across {len(catalog['routes'])} formats"
    )
