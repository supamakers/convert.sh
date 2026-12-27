"""Check direct agent operations, interchange edge cases and HEIF interoperability."""

import io
import json
import os
from pathlib import Path
import shutil
import subprocess
from PIL import Image, features


def batch(exe):
    def invoke(*args, code=0):
        p = subprocess.run([exe, *args], env={**os.environ, "PATH": "/nonexistent"},
                           check=False, capture_output=True, timeout=20)
        assert p.returncode == code, (p.stdout, p.stderr)
        return [json.loads(x) for x in p.stdout.splitlines()]

    files = ["plan 18 α.txt", "second18.txt"]
    outputs = [Path(f).with_suffix(".odt") for f in files]
    for f in files:
        Path(f).write_text(f)
    args = ("batch", *files, "--to", "odt")
    assert [r["status"] for r in invoke("plan", *args)] == ["planned"] * 2
    assert not any(o.exists() for o in outputs)
    assert invoke("batch", files[0], files[0], "--to", "odt", code=2)[0]["status"] == "duplicate_output"
    assert not outputs[0].exists()
    outputs[0].write_bytes(b"original")
    records = invoke(*args, code=4)
    assert [r["status"] for r in records] == ["output_exists", "ok"]
    assert [r["output"] for r in records] == list(map(str, outputs))
    assert outputs[0].read_bytes() == b"original" and outputs[1].read_bytes().startswith(b"PK")
    print("Batch plan, duplicate preflight, JSONL order, no overwrites and partial success OK")


def data(exercise, convert):
    text = "Agent notes"
    Path("note18.txt").write_text(text)
    for ext in ("epub", "fb2", "html", "rtf"):
        convert("note18.txt", "note18." + ext)
        assert exercise("note18." + ext, "note18-" + ext + ".pdf").startswith(b"%PDF-")
    for src, targets in (("html", ("pptx","odp")), ("rtf", ("pptx","odp")), ("html.pdf", ("epub","fb2","rtf"))):
        for target in targets:
            path = "reflow18-" + src + "." + target
            exercise(("note18-" if src.endswith("pdf") else "note18.") + src, path)
            convert(path, path + ".txt")
            assert text in Path(path + ".txt").read_text()
    rows = [{"label": "007", "n": 2, "keep": True}, {"label": "false", "n": 3, "keep": False}]
    Path("setup18.yaml").write_text('- label: "007"\n  n: 2\n  keep: true\n- label: "false"\n  n: 3\n  keep: false\n')
    assert json.loads(exercise("setup18.yaml", "rows18.json")) == rows
    assert [json.loads(line) for line in exercise("setup18.yaml", "rows18.jsonl").splitlines()] == rows
    for ext in ("csv", "tsv", "ods", "xlsx"):
        data = exercise("setup18.yaml", "rows18." + ext)
        if ext in ("ods", "xlsx"):
            convert("rows18." + ext, ext + "-rows18.csv")
            assert "007" in Path(ext + "-rows18.csv").read_text()
        else:
            assert b"007" in data
    for ext in ("csv", "tsv", "json", "jsonl"):
        exercise("rows18." + ext, ext + "-rows18.yaml")
        convert(ext + "-rows18.yaml", ext + "-rows18.json")
        values = json.loads(Path(ext + "-rows18.json").read_text())
        assert values[0]["label"] == "007" and values[1]["label"] == "false", values
        if ext in ("json", "jsonl"):
            assert values == rows
    Path("in18.toml").write_text('ratio = 1.25\n[server]\nname = "Αθήνα"\n')
    exercise("in18.toml", "fromtoml18.yaml")
    convert("fromtoml18.yaml", "fromtoml18.json")
    assert json.loads(Path("fromtoml18.json").read_text()) == {"ratio": 1.25, "server": {"name": "Αθήνα"}}
    Path("in18.xml").write_text('<r k="one &amp; two">α<b/>xyz<b>7</b><![CDATA[<]]></r>')
    assert exercise("in18.xml", "xml18.txt").decode() == "αxyz7<"
    tree = json.loads(exercise("in18.xml", "xml18.json"))
    assert tree["attributes"]["k"] == "one & two" and tree["children"][3]["children"] == ["7"]
    exercise("in18.xml", "xml18.yaml")
    convert("xml18.yaml", "xmlback18.json")
    assert json.loads(Path("xmlback18.json").read_text()) == tree
    for ext, bad in (("yaml","x: 2\nx: 3"), ("yaml","x: &x 1\ny: *x"),
                     ("xml", "<a></b>"), ("xml", "<!DOCTYPE data><data/>")):
        Path("bad-struct18." + ext).write_text(bad)
        convert("bad-struct18." + ext, "unused18.json", 5)
        assert not Path("unused18.json").exists()
    print("YAML scalar types, JSON, TOML, tables, XML mixed content and invalid inputs OK")


def stills(exercise, convert):
    rgb = (175, 98, 36)
    im = Image.new("RGB", (96, 64), rgb)
    im.save("raw18.png")
    Path("raw18.svg").write_text('<svg width="96" height="64"><rect width="96" height="64" fill="#af6224"/></svg>')
    im.save("raw18.apng", format="PNG", save_all=True, append_images=[Image.new("RGB", im.size, "red")])
    raster = "png jpeg webp bmp qoi gif ppm ff ico tga tiff pgm pbm pam".split()
    for ext in raster[1:]:
        convert("raw18.png", "raw18." + ext)
    for kind, other in [("heic", "avif"), ("avif", "heic")]:
        for src in raster + ["svg","apng"]:
            path = "raw18-" + src + "." + kind
            data = exercise("raw18." + src, path)
            assert data[4:12] == b"ftyp" + kind.encode()
        f = "raw18-png." + kind
        for dst in raster + ["pdf",other]:
            data = exercise(f, "still18-" + kind + "." + dst)
            if dst == "png":
                pixel = Image.open(io.BytesIO(data)).getpixel((40,32))
                assert max(abs(x-y) for x,y in zip(pixel, rgb)) < 9, pixel
        if kind == "heic" and shutil.which("heif-convert"):
            subprocess.run(["heif-convert", f, "heif-ref18.png"],check=True, capture_output=True,timeout=20)
            assert Image.open("heif-ref18.png").size == im.size
        Path("bad18." + kind).write_bytes(Path(f).read_bytes()[:-3])
        convert("bad18." + kind, "truncated-heif18.png", 5)
    if features.check("avif"):
        assert Image.open("raw18-png.avif").convert("RGB").size == im.size
        im.save("pillow18.avif", subsampling="4:2:0")
        convert("pillow18.avif","ref18.png")
        assert Image.open("ref18.png").size == im.size
    print("64 HEIF/AVIF routes, independent readers and truncated extent rejection OK")
