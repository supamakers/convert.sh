"""Validate one play of a timed animation through independent video decoders."""

import json
from pathlib import Path
import struct
import subprocess
import zlib

from PIL import Image


def check(exe, exercise, convert, ff):
    def save(path, frames, delays, **kwargs):
        frames[0].save(
            path,
            save_all=True,
            append_images=frames[1:],
            duration=delays,
            loop=2,
            lossless=True,
            **kwargs
        )

    def raw(path):
        return ff(
            "-i",
            path,
            "-fps_mode",
            "passthrough",
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "-",
        )

    colors = ("red", "lime", "blue")
    size = (96, 64)
    length = size[0] * size[1] * 3
    frames = [Image.new("RGB", size, color) for color in colors]
    codecs = {
        "y4m": "rawvideo",
        "mkv": "ffv1",
        "mp4": "h264",
        "ivf": "vp8",
        "webm": "vp8",
        "hevc": "hevc",
        "m1v": "mpeg1video",
        "m2v": "mpeg2video",
    }
    for src in ("gif", "webp", "apng"):
        source = "work17." + src
        save(source, frames, [40, 80, 120])
        for dst, codec in codecs.items():
            path = source + "." + dst
            exercise(source, path)
            probe = json.loads(
                subprocess.check_output(
                    [
                        "ffprobe",
                        "-v",
                        "error",
                        "-show_entries",
                        "stream=codec_name,avg_frame_rate,r_frame_rate,width,height",
                        "-of",
                        "json",
                        path,
                    ],
                    timeout=20,
                )
            )
            assert len(probe["streams"]) == 1
            stream = probe["streams"][0]
            assert stream["codec_name"] == codec
            assert stream["avg_frame_rate" if dst == "m1v" else "r_frame_rate"] == "25/1", (path,stream)
            assert (stream["width"], stream["height"]) == size
            samples = raw(path)
            assert len(samples) == length * 6
            for i, index in enumerate((0, 1, 1, 2, 2, 2)):
                block = samples[i * length : (i + 1) * length]
                reference = frames[index].tobytes()
                assert (
                    sum(abs(a - b) for a, b in zip(block, reference)) / length < 4
                ), path
        bad = "truncated17." + src
        Path(bad).write_bytes(Path(source).read_bytes()[:-14])
        convert(bad, "invalid17.y4m", 5)
        assert not Path("invalid17.y4m").exists()

    save("slow17.gif", frames, [100, 100, 100])
    convert("slow17.gif", "slow17.m1v")
    assert len(raw("slow17.m1v")) == length * 9

    # Transparent APNG fallback posters are excluded and alpha composites over white.
    rgba = [
        Image.new("RGBA", size, c) for c in ("lime", (255, 0, 0, 128), (0, 0, 0, 0))
    ]
    save("alpha17.apng", rgba, [100, 100], default_image=True)
    convert("alpha17.apng", "alpha17.y4m")
    samples = raw("alpha17.y4m")
    assert len(samples) == length * 2
    assert samples[0] >= 250 and abs(samples[1] - 127) < 4 and abs(samples[2] - 127) < 4
    assert min(samples[length:]) >= 250
    save("rounded17.webp", frames, [33, 34, 33])
    convert("rounded17.webp", "rounded17.y4m")
    assert b" F30:1 " in Path("rounded17.y4m").read_bytes().splitlines()[0]
    assert len(raw("rounded17.y4m")) == length * 3

    # Change every APNG delay to an exact 1001/24000 seconds.
    data = bytearray(Path("work17.apng").read_bytes())
    at = 8
    while at < len(data):
        stop = at + 8 + int.from_bytes(data[at : at + 4], "big")
        if data[at + 4 : at + 8] == b"fcTL":
            struct.pack_into(">HH", data, at + 28, 1001, 24000)
            struct.pack_into(">I", data, stop, zlib.crc32(data[at + 4 : stop]))
        at = stop + 4
    Path("clock17.apng").write_bytes(data)
    convert("clock17.apng", "clock17.y4m")
    assert b" F24000:1001 " in Path("clock17.y4m").read_bytes().splitlines()[0]

    for delays, shape in [
        ([0, 100], size),
        ([1, 5], size),
        ([100, 100], (95, 63)),
        ([2040, 40], (1280, 720)),
    ]:
        save("bad17.apng", [Image.new("RGB", shape, c) for c in colors[:2]], delays)
        convert("bad17.apng", "bad17.mp4", 5)
        assert not Path("bad17.mp4").exists()
    frames[0].save("untimed17.webp")
    convert("untimed17.webp", "untimed17.mp4", 5)
    assert not Path("untimed17.mp4").exists()
    print(
        "24 animation video exports, delay expansion, alpha, fractional clocks and size guards OK"
    )
