"""Adaptive GIF quality, binary alpha, frame timing and exact fallback."""

import os
import subprocess
from pathlib import Path

from PIL import Image, ImageChops, ImageStat


def check(exe, exercise, convert, ff):
    width, height = 212, 126
    frames = []
    for index in range(6):
        frame = Image.new("RGBA", (width, height))
        frame.putdata(
            [
                (
                    (x + index * 17) % 256,
                    (y * 2 + index * 11) % 256,
                    (x + y + index * 17) % 256,
                    255 if index == 0 or y > 20 else (x * 3 + index) % 256,
                )
                for y in range(height)
                for x in range(width)
            ]
        )
        frames.append(frame)

    def compare(actual, reference):
        assert (
            actual.getchannel("A").tobytes()
            == reference.getchannel("A")
            .point(lambda n: 255 if n >= 128 else 0)
            .tobytes()
        )
        error = ImageChops.difference(actual.convert("RGB"), reference.convert("RGB"))
        stats = ImageStat.Stat(error, actual.getchannel("A"))
        assert max(stats.rms) < 10, stats.rms
        assert len(set(actual.getdata())) <= 256

    frames[0].save("gradient16.png")
    a = exercise("gradient16.png", "gradient16.gif")
    assert exercise("gradient16.png", "again16.gif") == a
    compare(Image.open("gradient16.gif").convert("RGBA"), frames[0])
    assert (
        ff(
            "-i",
            "gradient16.gif",
            "-frames:v",
            "1",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        )
        == Image.open("gradient16.gif").convert("RGB").tobytes()
    )
    for ext in ["apng", "webp"]:
        src = "gradient16." + ext
        frames[0].save(
            src,
            save_all=True,
            append_images=frames[1:],
            duration=33,
            loop=5,
            lossless=True,
        )
        out = src + ".gif"
        exercise(src, out)
        with Image.open(out) as gif, Image.open(src) as original:
            assert gif.n_frames == 6 and gif.info["loop"] == 4
            for i, duration in enumerate([30, 40, 30, 30, 40, 30]):
                gif.seek(i)
                original.seek(i)
                assert gif.info["duration"] == duration
                compare(gif.convert("RGBA"), original.convert("RGBA"))
        selected = src + "-selected.gif"
        subprocess.run(
            [exe, src, selected, "--frame", "2"],
            env={**os.environ, "PATH": "/nonexistent"},
            check=True,
            capture_output=True,
        )
        with Image.open(selected) as still, Image.open(src) as original:
            original.seek(1)
            assert still.n_frames == 1
            compare(still.convert("RGBA"), original.convert("RGBA"))
    alpha = Image.new("RGBA", (4, 1))
    alpha.putdata([(3, 2, 1, 0), (23, 11, 0, 127), (32, 5, 78, 128), (17, 61, 71, 254)])
    alpha.save("threshold16.png")
    exercise("threshold16.png", "threshold16.gif")
    assert Image.open("threshold16.gif").convert("RGBA").tobytes() == bytes(
        [0] * 8 + [32, 5, 78, 255, 17, 61, 71, 255]
    )
    Path("invalid16.png").write_bytes(Path("threshold16.png").read_bytes()[:-15])
    convert("invalid16.png", "invalid16.gif", 5)
    assert not Path("invalid16.gif").exists()
    print(
        "Adaptive GIF palettes, gradient error, transparent-frame disposal and rounded timing OK"
    )
