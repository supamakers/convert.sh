"""Check Netpbm samples, animated PNG and WebP timing and 24-bit PCM."""

import io
import json
import os
import struct
import subprocess
import zipfile
import zlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageSequence


def check(exe, exercise, convert, ff):
    def run(*args, code=0):
        result = subprocess.run(
            [exe, *args],
            capture_output=True,
            timeout=30,
            env={**os.environ, "PATH": "/nonexistent"},
        )
        assert result.returncode == code, (args, result.stdout, result.stderr)
        return json.loads(result.stdout)

    def refuse(src, output, *args, code=5):
        result = run(src, output, *args, code=code)
        assert not Path(output).exists()
        return result

    # Header separators are not part of the P4/P5 payload. Crucially
    # whitespace, '#' and row padding inside that payload are data.
    for i, (kind, body, expected) in enumerate(
        [
            ("pgm", b"P2 # note\n4 1\n1023\n0 1 # gap\n512 1023", [0, 0, 128, 255]),
            ("pgm", b"P5\r\n4 1\r\n255\r\n#\n \xff", [35, 10, 32, 255]),
            ("pgm", b"P5 3 1 65535\n\x00\x00\x80\x00\xff\xff", [0, 128, 255]),
            ("pbm", b"P1\n3 2\n010 # row\n1 0 1\n", [255, 0, 255, 0, 255, 0]),
            ("pbm", b"P4 3 2\n\x9f\x5f", [0, 255, 255, 255, 0, 255]),
        ]
    ):
        src = f"net13-{i}." + kind
        Path(src).write_bytes(body)
        exercise(src, src + ".png")
        assert list(Image.open(src + ".png").convert("L").getdata()) == expected

    for body in [
        b"P1 1 1 2",
        b"P4 9 1\n\xaa",
        b"P2 1 1 0 0",
        b"P2 1 1 8 9",
        b"P5 2 1 10\n\x00\x0b",
        b"P5 1 1 256\n\xff",
        b"P2 999999999999 2 5 0",
        b"P1 1 1 0 1",
    ]:
        src = "bad13.pbm" if body[1:2] in [b"1", b"4"] else "bad13.pgm"
        Path(src).write_bytes(body)
        refuse(src, "bad13.png")
    print("Netpbm plain and raw rasters, 16-bit scaling, padding and invalid data OK")

    frames = []
    for k in range(6):
        img = Image.new("RGBA", (72, 49), (0, 0, 0, 0))
        ImageDraw.Draw(img).rectangle(
            (3 + k * 9, 8, 20 + k * 9, 26), fill=(k * 42, 80, 255, 255)
        )
        frames.append(img)
    delays = [30, 40, 90, 130, 50, 77]
    for poster in [False, True]:
        src = f"anim13-{poster}.apng"
        frames[0].save(
            src,
            save_all=True,
            default_image=poster,
            append_images=frames[1:],
            duration=delays,
            loop=2,
            disposal=[0, 1, 2, 0, 2, 0],
            blend=[0, 1, 0, 1, 1, 0],
        )
        png = src + ".png"
        Path(png).write_bytes(Path(src).read_bytes())
        exercise(src, src + ".zip")
        exercise(png, png + ".zip")
        with zipfile.ZipFile(src + ".zip") as z, Image.open(src) as original:
            meta = json.loads(z.read("manifest.json"))
            assert meta["loop_count"] == 2
            assert [entry["delay_ms"] for entry in meta["frames"]] == delays[
                : 6 - int(poster)
            ]
            for i, entry in enumerate(meta["frames"]):
                original.seek(i + int(poster))
                actual = Image.open(io.BytesIO(z.read(entry["file"]))).convert("RGBA")
                assert actual.tobytes() == original.convert("RGBA").tobytes()
            selected = src + "-third.png"
            assert run("plan", png, selected, "--frame", "3")["status"] == "planned"
            assert not Path(selected).exists()
            run(png, selected, "--frame", "3")
            assert Path(selected).read_bytes() == z.read("frame-0003.png")
        assert Path(png + ".zip").read_bytes() == Path(src + ".zip").read_bytes()
        result = refuse(src, "absent13.png", "--frame", "9")
        assert result["status"] == "selection_out_of_range"
    # Encode an opaque APNG to exercise every still destination, including
    # palette-restricted GIF and the opaque-only Netpbm formats.
    white = Image.new("RGB", (32, 24), "white")
    white.save(
        "opaque13.apng",
        save_all=True,
        append_images=[Image.new("RGB", white.size, "black")],
        duration=80,
        loop=0,
    )
    for dst in [
        "png",
        "jpeg",
        "webp",
        "bmp",
        "qoi",
        "gif",
        "ppm",
        "ff",
        "ico",
        "tga",
        "tiff",
        "pgm",
        "pbm",
        "pam",
    ]:
        out = "opaque13." + dst
        data = exercise("opaque13.apng", out)
        if dst == "webp":
            assert Image.open(out).convert("RGB").tobytes() == white.tobytes()
        elif dst == "ff":
            assert data[16:] == b"\xff" * (32 * 24 * 8)
        else:
            assert (
                ff(
                    "-i",
                    out,
                    "-frames:v",
                    "1",
                    "-f",
                    "rawvideo",
                    "-pix_fmt",
                    "rgb24",
                    "-",
                )
                == white.tobytes()
            ), dst

    def chunk(kind, payload):
        return (
            struct.pack(">I", len(payload))
            + kind
            + payload
            + struct.pack(">I", zlib.crc32(kind + payload))
        )

    # Hand-built, split fdAT data and indexed color. The second frame
    # uses the default denominator (100) and blends a semi-transparent red.
    def control(seq, x, num, den, blend):
        return chunk(
            b"fcTL",
            struct.pack(
                ">IIIIIHHBB", seq, 2 if seq == 0 else 1, 1, x, 0, num, den, 0, blend
            ),
        )

    prefix = b"\x89PNG\r\n\x1a\n" + chunk(
        b"IHDR", struct.pack(">IIBBBBB", 2, 1, 8, 3, 0, 0, 0)
    )
    prefix += chunk(b"PLTE", bytes([0, 0, 255, 255, 0, 0])) + chunk(
        b"tRNS", bytes([255, 128])
    )
    prefix += (
        chunk(b"acTL", struct.pack(">II", 2, 0))
        + control(0, 0, 1, 60, 0)
        + chunk(b"IDAT", zlib.compress(b"\x00\x00\x00"))
    )
    packed = zlib.compress(b"\x00\x01")
    suffix = (
        chunk(b"fdAT", struct.pack(">I", 2) + packed[:4])
        + chunk(b"fdAT", struct.pack(">I", 3) + packed[4:])
        + chunk(b"IEND", b"")
    )
    valid = prefix + control(1, 1, 3, 0, 1) + suffix
    Path("palette13.apng").write_bytes(valid)
    exercise("palette13.apng", "palette13.zip")
    with zipfile.ZipFile("palette13.zip") as z:
        entries = json.loads(z.read("manifest.json"))["frames"]
        assert [(e["delay_ms"], e["delay_num"], e["delay_den"]) for e in entries] == [
            (17, 1, 60),
            (30, 3, 100),
        ]
        assert Image.open(io.BytesIO(z.read(entries[1]["file"]))).convert(
            "RGBA"
        ).getpixel((1, 0)) == (128, 0, 127, 255)
    for data in [
        valid[:-1],
        valid[:-1] + b"\x00",
        prefix + control(3, 1, 3, 0, 1) + suffix,
        prefix + control(1, 2, 3, 0, 1) + suffix,
        Path("opaque13.png").read_bytes(),
    ]:
        Path("bad13.apng").write_bytes(data)
        refuse("bad13.apng", "bad13.zip")
    print(
        "APNG poster exclusion, precise clocks, disposal, blending, bounds and all still destinations OK"
    )

    for loop in [None, 0, 2]:
        src = f"source13-{loop}.gif"
        opts = {} if loop is None else {"loop": loop}
        frames[0].save(
            src,
            save_all=True,
            append_images=frames[1:],
            duration=delays,
            disposal=[1, 2, 3, 1, 2, 1],
            optimize=True,
            **opts,
        )
        dest = src + ".webp"
        exercise(src, dest)
        exercise(dest, dest + ".zip")
        with Image.open(src) as gif, Image.open(dest) as web, zipfile.ZipFile(
            dest + ".zip"
        ) as z:
            assert web.n_frames == gif.n_frames == 6
            assert web.info["loop"] == {None: 1, 0: 0, 2: 3}[loop]
            for i, frame in enumerate(ImageSequence.Iterator(gif)):
                web.seek(i)
                expected = frame.convert("RGBA").tobytes()
                assert web.convert("RGBA").tobytes() == expected
                assert web.info["duration"] == frame.info["duration"]
                assert (
                    Image.open(io.BytesIO(z.read(f"frame-{i+1:04d}.png")))
                    .convert("RGBA")
                    .tobytes()
                    == expected
                )
        run(src, src + "-still.webp", "--frame", "2")
        assert Image.open(src + "-still.webp").n_frames == 1
    Path("cut13.gif").write_bytes(Path(src).read_bytes()[:-6])
    refuse("cut13.gif", "cut13.webp")
    print(
        "GIF to animated lossless WebP, finite and infinite loops and selected still OK"
    )

    for rate in [44100, 48000]:
        for ch in [1, 2]:
            prefix = f"pcm13-{rate}-{ch}"
            args = [
                "-f",
                "lavfi",
                "-i",
                f"anoisesrc=d=0.32:seed=12:c=pink:a=0.2:r={rate}",
            ]
            if ch == 2:
                args += [
                    "-f",
                    "lavfi",
                    "-i",
                    f"anoisesrc=d=0.32:seed=26:c=pink:a=0.15:r={rate}",
                    "-filter_complex",
                    "[0:a][1:a]amerge=inputs=2",
                ]
            ff(*args, "-c:a", "pcm_s24le", prefix + ".wav")
            ff("-i", prefix + ".wav", "-c:a", "pcm_s16le", prefix + "16.wav")
            reference = exercise(prefix + "16.wav", prefix + "16.opus")
            for ext in ["wav", "aiff", "au"]:
                p = prefix + "." + ext
                if ext != "wav":
                    ff("-i", prefix + ".wav", "-c:a", "pcm_s24be", p)
                assert exercise(p, p + ".opus") == reference
                assert len(ff("-i", p + ".opus", "-f", "s16le", "-")) == 15360 * 2 * ch
    ff("-i", prefix + ".wav", "-ar", "32000", "-c:a", "pcm_s24le", "unsup13.wav")
    refuse("unsup13.wav", "unsup13.opus")
    print(
        "24-bit WAV, AU and AIFF produce identical Opus to independently reduced PCM16 OK"
    )
