"""Verify animated GIF playback with independent and native readers."""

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
    def pixels(path):
        with Image.open(path) as image:
            return [
                frame.convert("RGBA").tobytes()
                for frame in ImageSequence.Iterator(image)
            ]

    def reject(src):
        assert (
            convert(src, "denied15.gif", 5)["status"] == "invalid_or_unsupported_input"
        )
        assert not Path("denied15.gif").exists()

    def selected(src, index):
        output = src + "-still.gif"
        proc = subprocess.run(
            [exe, src, output, "--frame", str(index)],
            capture_output=True,
            timeout=20,
            env={**os.environ, "PATH": "/nonexistent"},
        )
        assert proc.returncode == 0, (proc.stdout, proc.stderr)
        assert pixels(output) == pixels(src)[index - 1 : index]

    def check_gif(src, repeats, delays, poster=False):
        out = src + ".gif"
        exercise(src, out)
        expected = pixels(src)[int(poster) :]
        assert pixels(out) == expected, src
        with Image.open(out) as gif:
            assert gif.info.get("loop") == repeats
            assert [
                frame.info["duration"] for frame in ImageSequence.Iterator(gif)
            ] == delays
        exercise(out, out + ".zip")
        with zipfile.ZipFile(out + ".zip") as z:
            meta = json.loads(z.read("manifest.json"))
            assert meta["loop_count"] == repeats
            assert [f["delay_ms"] for f in meta["frames"]] == delays
            for reference, item in zip(expected, meta["frames"]):
                img = Image.open(io.BytesIO(z.read(item["file"])))
                assert img.convert("RGBA").tobytes() == reference

    # Start opaque, then clear many pixels, turn fully opaque and clear
    # again. This catches accidental RGB-only canvases and stale pixels.
    size = (67, 37)
    frames = []
    for i in range(6):
        frame = Image.new("RGBA", size, "navy" if i in (0, 3) else (0, 0, 0, 0))
        ImageDraw.Draw(frame).rectangle(
            (1 + i * 6, 3, 13 + i * 6, 19), fill=(225, 33 * i, 125, 255)
        )
        frames.append(frame)
    delays = [33, 33, 33, 33, 33, 33]
    rounded = [30, 40, 30, 30, 40, 30]
    for ext, plays, repeats in [
        ("apng", 1, None),
        ("apng", 65536, 65535),
        ("webp", 0, 0),
        ("webp", 9, 8),
    ]:
        src = f"play15-{plays}." + ext
        frames[0].save(
            src,
            save_all=True,
            append_images=frames[1:],
            lossless=True,
            duration=delays,
            loop=plays,
        )
        check_gif(src, repeats, rounded)
        selected(src, 3)
        broken = "cut15." + ext
        Path(broken).write_bytes(Path(src).read_bytes()[:-7])
        reject(broken)

    # Exclude the independent fallback poster. Use a fractional source
    # clock including zero denominator and test exact maximum GIF delay.
    poster = "poster15.apng"
    frames[0].save(
        poster,
        save_all=True,
        default_image=True,
        append_images=frames[1:],
        duration=delays,
        loop=0,
        disposal=[0, 1, 2, 1, 0],
    )
    original = Path(poster).read_bytes()

    def retime(values):
        data = bytearray(original)
        pos = 8
        frames = iter(values)
        while pos < len(data):
            n = struct.unpack_from(">I", data, pos)[0]
            if data[pos + 4 : pos + 8] == b"fcTL":
                struct.pack_into(">HH", data, pos + 28, *next(frames))
                struct.pack_into(
                    ">I", data, pos + 8 + n, zlib.crc32(data[pos + 4 : pos + 8 + n])
                )
            pos += n + 12
        Path(poster).write_bytes(data)

    retime([(1, 60)] * 3 + [(3, 0), (65535, 100)])
    check_gif(poster, 0, [20, 10, 20, 30, 655350], True)
    retime([(656, 1)] * 5)
    reject(poster)

    # A first frame using 255 opaque colors has one spare table entry.
    # With 256 opaque colors it can still lead an opaque animation.
    def colors(count):
        img = Image.new("RGBA", (257, 1))
        img.putdata([(v % count % 256, v % count // 256, 63, 255) for v in range(257)])
        return img

    opaque = Image.new("RGBA", (257, 1), "green")
    blank = Image.new("RGBA", (257, 1), (0, 0, 0, 0))
    for count in (255, 256):
        src = f"palette15-{count}.apng"
        colors(count).save(
            src,
            save_all=True,
            append_images=[blank if count == 255 else opaque],
            loop=4,
            duration=100,
        )
        check_gif(src, 3, [100, 100])
    assert ff(
        "-i",
        src + ".gif",
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgba",
        "-",
    ) == b"".join(pixels(src))

    for idx, (a, b, plays) in enumerate(
        [
            (colors(256), blank, 1),
            (opaque, colors(257), 1),
            (opaque, Image.new("RGBA", opaque.size, (0, 100, 20, 128)), 1),
            (opaque, blank, 65537),
        ]
    ):
        a.save(
            "unsupported15.apng",
            save_all=True,
            append_images=[b],
            loop=plays,
            duration=80,
        )
        if plays > 65536:
            reject("unsupported15.apng")
        else:
            output = f"adapted15-{idx}.gif"
            exercise("unsupported15.apng", output)
            assert len(pixels(output)) == 2
    frames[0].save(
        "partial15.webp",
        save_all=True,
        lossless=True,
        append_images=[Image.new("RGBA", size, (250, 22, 100, 150))],
        duration=100,
    )
    exercise("partial15.webp", "partial15.gif")
    assert pixels("partial15.gif")[1] == bytes((250, 22, 100, 255)) * (
        size[0] * size[1]
    )
    selected("partial15.webp", 1)
    frames[0].save("static15.webp", lossless=True)
    exercise("static15.webp", "static15.gif")
    assert pixels("static15.webp") == pixels("static15.gif")
    print(
        "Animated GIF exact palettes, disposal, cumulative timing, loop limits and refusal cases OK"
    )
