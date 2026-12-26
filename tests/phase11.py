"""Independent readers for GIF composition, TIFF strips and native audio."""

from array import array
import io
import json
import os
from pathlib import Path
import random
import subprocess
import zipfile

from PIL import Image, ImageDraw, ImageSequence
from mpeg import correlation


def check(exe, exercise, convert, ff):
    def run(*args, code=0):
        res = subprocess.run(
            [exe, *args],
            capture_output=True,
            timeout=30,
            env={**os.environ, "PATH": "/nonexistent"},
        )
        assert res.returncode == code, (args, res.stdout, res.stderr)
        return json.loads(res.stdout)

    frames = []
    for k in range(5):
        img = Image.new("RGBA", (72, 49), (0, 0, 0, 0))
        ImageDraw.Draw(img).rectangle(
            (3 + k * 9, 8, 20 + k * 9, 26), fill=(k * 42, 80, 255, 255)
        )
        frames.append(img)
    durations = [30, 40, 90, 130, 50]
    frames[0].save(
        "anim11.gif",
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=2,
        disposal=[1, 2, 3, 1, 2],
        optimize=True,
    )
    assert (
        run("plan", "anim11.gif", "--to", "png", "--frame", "3", "--json")["status"]
        == "planned"
    )
    assert not Path("anim11.png").exists()
    run("anim11.gif", "--to", "png", "--frame", "3")
    exercise("anim11.gif", "animation.zip")
    with zipfile.ZipFile("animation.zip") as archive, Image.open("anim11.gif") as gif:
        meta = json.loads(archive.read("manifest.json"))
        assert (meta["width"], meta["height"], meta["loop_count"]) == (72, 49, 2)
        assert [f["delay_ms"] for f in meta["frames"]] == durations
        assert len(archive.namelist()) == 6
        for i, frame in enumerate(ImageSequence.Iterator(gif)):
            name = meta["frames"][i]["file"]
            assert name == f"frame-{i+1:04d}.png"
            png = Image.open(io.BytesIO(archive.read(name)))
            expected = frame.convert("RGBA").tobytes()
            assert png.convert("RGBA").tobytes() == expected
            if i == 2:
                assert Image.open("anim11.png").convert("RGBA").tobytes() == expected
    for n in ["0", "-1", "4096", "2x", "6"]:
        run("anim11.gif", "missing11.png", "--frame", n, code=5 if n == "6" else 2)
        assert not Path("missing11.png").exists()
    run("anim11.gif", "single11.zip", "--frame", "1", code=2)
    run("quiet11.jpg", "invalid11.webp", "--frame", "1", code=2)
    Path("short11.gif").write_bytes(Path("anim11.gif").read_bytes()[:-9])
    convert("short11.gif", "short11.zip", 5)
    assert not Path("short11.zip").exists()
    print(
        "Composited GIF frames, delay and loop manifest, disposal and invalid selectors OK"
    )

    w, h = 271, 191
    sample = random.Random(42).randbytes(w * h * 4)
    base = Image.frombytes("RGBA", (w, h), sample)
    for mode in ["L", "1", "P", "RGB", "RGBA", "LA", "I;16", "I;16B"]:
        img = (
            base.convert(mode)
            if not mode.startswith("I")
            else Image.frombytes(mode, (w, h), sample)
        )
        for codec in ["raw", "tiff_lzw", "packbits", "tiff_adobe_deflate"]:
            p = mode + codec + ".tiff"
            img.save(p, compression=codec)
            exercise(p, p + ".png")
            expected = Image.open(p)
            if mode.startswith("I"):
                expected = Image.frombytes(
                    "L", (w, h), bytes((v + 128) // 257 for v in expected.getdata())
                )
            assert (
                expected.convert("RGBA").tobytes()
                == Image.open(p + ".png").convert("RGBA").tobytes()
            ), p
    for angle in range(1, 9):
        p = f"oriented{angle}.tif"
        base.save(p, compression="tiff_lzw", tiffinfo={274: angle, 317: 2})
        convert(p, p + ".png")
        with Image.open(p) as ref, Image.open(p + ".png") as got:
            ref.load()
            assert (
                ref.size == got.size and ref.tobytes() == got.convert("RGBA").tobytes()
            ), angle
    base.save("pages11.tiff", save_all=True, append_images=[frames[0]])
    exercise("pages11.tiff", "page11.png")
    assert Image.open("page11.png").convert("RGBA").tobytes() == base.tobytes()
    base.convert("RGB").convert("CMYK").save("cmyk11.tiff")
    convert("cmyk11.tiff", "bad11.png", 5)
    packed = Path("RGBtiff_lzw.tiff").read_bytes()
    with Image.open("RGBtiff_lzw.tiff") as ref:
        offset = ref.tag_v2[273][0]
    for data in [
        packed[:12],
        packed[:4] + b"\xff" * 4 + packed[8:],
        packed[:offset] + b"\xff\xff" + packed[offset + 2 :],
    ]:
        Path("bad11.tiff").write_bytes(data)
        convert("bad11.tiff", "bad11.png", 5)
        assert not Path("bad11.png").exists()
    print(
        "Classic TIFF compression, byte order, orientation, predictor, first page and invalid data OK"
    )

    for ext in ["wav", "au", "aiff"]:
        p = "rate11." + ext
        channels = 1 if ext == "au" else 2
        ff(
            "-f",
            "lavfi",
            "-i",
            "anoisesrc=d=0.423:r=44100:seed=21:a=0.1:c=pink",
            "-f",
            "lavfi",
            "-i",
            "anoisesrc=d=0.423:r=44100:seed=967:a=0.1:c=pink",
            "-filter_complex",
            "[0:a][1:a]amerge=inputs=2",
            "-ac",
            str(channels),
            p,
        )
        exercise(p, p + ".opus")
        exercise(p + ".opus", p + ".wav")
        original = array("h", ff("-i", p, "-ar", "48000", "-f", "s16le", "-"))
        actual = array("h", ff("-i", p + ".opus", "-f", "s16le", "-"))
        native = array("h", ff("-i", p + ".wav", "-f", "s16le", "-"))
        assert len(original) == len(actual) == len(native) == 20304 * channels
        for ch in range(channels):
            assert correlation(original[ch::channels], actual[ch::channels]) > 0.97
        assert max(abs(x - y) for x, y in zip(actual, native)) <= 2
    ff("-i", "rate11.wav", "-c:a", "aac", "audio11.mkv")
    exercise("audio11.mkv", "audio11.m4a")
    assert ff("-i", "audio11.mkv", "-c", "copy", "-f", "adts", "-") == ff(
        "-i", "audio11.m4a", "-c", "copy", "-f", "adts", "-"
    )
    convert("audio11.mkv", "novideo11.mp4", 5)
    assert not Path("novideo11.mp4").exists()
    print(
        "44.1 kHz PCM to Opus, channel fidelity, timing and audio-only MKV extraction OK"
    )
