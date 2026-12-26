"""Check native image and audio routes against Pillow and FFmpeg."""

import io
import json
import os
import random
import struct
import subprocess
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps, ImageSequence


def check(exe, exercise, convert, ff):
    def run(*args, code=0):
        proc = subprocess.run(
            [exe, *args],
            timeout=30,
            capture_output=True,
            env={**os.environ, "PATH": "/nonexistent"},
        )
        assert proc.returncode == code, (args, proc.stdout, proc.stderr)
        return json.loads(proc.stdout)

    def refuse(*args, code=5):
        result = run(*args, code=code)
        if code == 5 and ("--page" in args or "--frame" in args):
            assert result["status"] == "selection_out_of_range"
        assert not Path(args[1]).exists()

    for mode in ["RGB", "RGBA"]:
        for w, h in [(1, 1), (174, 246), (403, 301)]:
            img = Image.frombytes(
                mode, (w, h), random.Random(445).randbytes(w * h * len(mode))
            )
            p = f"x{mode}{w}"
            img.save(p + ".png")
            exercise(p + ".png", p + ".tiff")
            with Image.open(p + ".tiff") as back:
                assert (len(back.tag_v2[273]) > 1) == (w > 1)
                assert (
                    back.tag_v2[259] == 8
                    and back.mode == mode
                    and img.tobytes() == back.tobytes()
                )
            exercise(p + ".tiff", p + "-back.png")
            assert Image.open(p + "-back.png").convert(mode).tobytes() == img.tobytes()
    img = img.convert("RGB")
    img.save("a.jpg", quality=90)
    convert("a.jpg", "normal.png")
    for i in range(1, 9):
        p = f"rot{i}.jpg"
        exif = Image.Exif()
        exif[274] = i
        img.save(p, quality=90, exif=exif)
        convert(p, p + ".png")
        ref = Image.open("normal.png")
        ref.getexif()[274] = i
        assert (
            ImageOps.exif_transpose(ref).tobytes() == Image.open(p + ".png").tobytes()
        )

    # A separate little-endian EXIF header exercises the other byte order.
    raw = Path("a.jpg").read_bytes()
    for orientation in [6, 9]:
        ifd = struct.pack("<2sHIHHHIHHI", b"II", 42, 8, 1, 274, 3, 1, orientation, 0, 0)
        payload = b"Exif\x00\x00" + ifd
        Path("le.jpg").write_bytes(
            raw[:2]
            + b"\xff\xe1"
            + struct.pack(">H", len(payload) + 2)
            + payload
            + raw[2:]
        )
        if orientation == 9:
            refuse("le.jpg", "invalid12.png")
        else:
            convert("le.jpg", "le.png")
            assert (
                Image.open("le.png").tobytes() == Image.open("rot6.jpg.png").tobytes()
            )
    print("RGB/RGBA TIFF strips and all JPEG EXIF orientations OK")

    pages = [
        img,
        img.resize((32, 46)),
        Image.new("RGBA", (35, 26), (21, 125, 230, 121)),
    ]
    img.save(
        "multi12.tiff", save_all=True, append_images=pages[1:], compression="tiff_lzw"
    )
    assert (
        run("plan", "multi12.tiff", "--to", "png", "--page", "2")["status"] == "planned"
    )
    assert not Path("multi12.png").exists()
    run("multi12.tiff", "--to", "png", "--page", "2")
    assert Image.open("multi12.png").convert("RGB").tobytes() == pages[1].tobytes()
    exercise("multi12.tiff", "multi12.zip")
    with zipfile.ZipFile("multi12.zip") as z:
        entries = json.loads(z.read("manifest.json"))["pages"]
        assert len(entries) == len(pages)
        for i, entry in enumerate(entries):
            assert entry == dict(
                file=f"page-{i+1:04d}.png", width=pages[i].width, height=pages[i].height
            )
            got = Image.open(io.BytesIO(z.read(entry["file"])))
            assert got.convert("RGBA").tobytes() == pages[i].convert("RGBA").tobytes()
    for n in ["0", "4", "-1", "4096", "1x"]:
        refuse("multi12.tiff", "invalid12.png", "--page", n, code=5 if n == "4" else 2)
    refuse("multi12.tiff", "invalid12.zip", "--page", "1", code=2)
    refuse("multi12.tiff", "invalid12.png", "--frame", "2", code=2)
    refuse("a.jpg", "invalid12.png", "--page", "1", code=2)
    # Detect self-referential directories, including loops beyond page one.
    cyclic = bytearray(Path("multi12.tiff").read_bytes())
    at = struct.unpack_from("<I", cyclic, 4)[0]
    for i in range(2):
        link = at + 2 + 12 * struct.unpack_from("<H", cyclic, at)[0]
        if i == 0:
            at = struct.unpack_from("<I", cyclic, link)[0]
    struct.pack_into("<I", cyclic, link, at)
    Path("loop12.tif").write_bytes(cyclic)
    refuse("loop12.tif", "invalid12.zip")
    print("TIFF page selection, ordered ZIP export and directory cycle refusal OK")

    for lossy in [False, True]:
        frames = []
        for k in range(5):
            img = Image.new("RGBA", (72, 49), (0, 0, 0, 0))
            ImageDraw.Draw(img).rectangle(
                (3 + k * 9, 8, 20 + k * 9, 26), fill=(k * 42, 80, 255, 136 + k * 20)
            )
            frames.append(img)
        path = f"anim{lossy}.webp"
        frames[0].save(
            path,
            save_all=True,
            append_images=frames[1:],
            duration=[30, 40, 90, 130, 50],
            loop=2,
            lossless=not lossy,
            minimize_size=True,
        )
        exercise(path, path + ".zip")
        with zipfile.ZipFile(path + ".zip") as z:
            m = json.loads(z.read("manifest.json"))
            assert [item["delay_ms"] for item in m["frames"]] == [
                30,
                40,
                90,
                130,
                50,
            ] and m["loop_count"] == 2
            for i, frame in enumerate(ImageSequence.Iterator(Image.open(path))):
                img = Image.open(io.BytesIO(z.read(m["frames"][i]["file"]))).convert(
                    "RGBA"
                )
                expected = frame.convert("RGBA")
                assert img.tobytes() == expected.tobytes()
                if i == 2:
                    run(path, path + ".png", "--frame", "3")
                    assert (
                        Image.open(path + ".png").convert("RGBA").tobytes()
                        == expected.tobytes()
                    )

    # Force partial alpha blending, disposal, and no-blend rectangles.
    def le(x):
        return x.to_bytes(3, "little")

    def chunk(tag, b):
        return tag + struct.pack("<I", len(b)) + b + b"\0" * (len(b) % 2)

    def anmf(x, y, w, h, col, flags):
        img = Image.new("RGBA", (w, h), col)
        f = io.BytesIO()
        img.save(f, format="WEBP", lossless=True)
        payload = f.getvalue()[12:]
        return chunk(
            b"ANMF",
            le(x // 2)
            + le(y // 2)
            + le(w - 1)
            + le(h - 1)
            + le(32)
            + bytes([flags])
            + payload,
        )

    frames = [
        anmf(0, 0, 16, 12, (124, 59, 171, 224), 2),
        anmf(2, 4, 10, 6, (31, 200, 10, 128), 1),
        anmf(6, 6, 8, 4, (4, 220, 8, 64), 0),
        anmf(8, 2, 4, 6, (255, 10, 220, 89), 2),
    ]
    anim = (
        b"WEBP"
        + chunk(b"VP8X", b"\x12\0\0\0" + le(15) + le(11))
        + chunk(b"ANIM", b"\xff\xff\x00\xff\0\0")
        + b"".join(frames)
    )
    Path("blend.webp").write_bytes(chunk(b"RIFF", anim))
    exercise("blend.webp", "blend.zip")
    with zipfile.ZipFile("blend.zip") as z:
        for i, frame in enumerate(ImageSequence.Iterator(Image.open("blend.webp"))):
            expected = frame.convert("RGBA")
            got = Image.open(io.BytesIO(z.read(f"frame-{i+1:04d}.png"))).convert("RGBA")
            assert got.tobytes() == expected.tobytes()
    refuse("blend.webp", "invalid12.png", "--frame", "5")
    refuse("blend.webp", "invalid12.png", "--page", "2", code=2)
    bad = bytearray(Path("blend.webp").read_bytes())
    bad[bad.index(b"ANMF") + 8 : bad.index(b"ANMF") + 11] = b"\xff" * 3
    Path("bad12.webp").write_bytes(bad)
    refuse("bad12.webp", "invalid12.zip")
    print("Lossy and lossless WebP, offsets, blending, disposal, timing and bounds OK")

    for rate in [44100, 48000]:
        for bits in [16, 24]:
            p = f"fl{rate}-{bits}"
            args = [
                "-f",
                "lavfi",
                "-i",
                f"anoisesrc=d=0.43:r={rate}:seed=42:a=0.2:c=pink",
            ]
            if bits == 24:
                args += [
                    "-f",
                    "lavfi",
                    "-i",
                    f"anoisesrc=d=0.43:r={rate}:seed=99:a=0.1:c=pink",
                    "-filter_complex",
                    "[0:a][1:a]amerge=inputs=2",
                ]
            ff(*args, "-sample_fmt", "s32" if bits == 24 else "s16", p + ".flac")
            ff("-i", p + ".flac", "-c:a", "pcm_s16le", p + ".wav")
            a = exercise(p + ".wav", p + ".opus")
            b = exercise(p + ".flac", p + ".flac.opus")
            assert a == b
            pcm = ff("-i", p + ".flac.opus", "-f", "s16le", "-")
            assert len(pcm) == 20640 * 2 * (1 if bits == 16 else 2)
    ff("-i", p + ".wav", "-ar", "32000", "wrong12.flac")
    refuse("wrong12.flac", "invalid12.opus")
    Path("short12.flac").write_bytes(Path(p + ".flac").read_bytes()[:-32])
    refuse("short12.flac", "invalid12.opus")
    print("FLAC to Opus matches independent PCM16 input for 16/24 bits and both rates")
