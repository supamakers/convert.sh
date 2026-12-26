"""Independent decoding checks for native animated PNG and WebP output."""

import json
import os
import struct
import subprocess
import zlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageSequence


def check(exe, exercise, convert, ff):
    def frames(src):
        with Image.open(src) as im:
            plays = im.info.get("loop")
            result = []
            for img in ImageSequence.Iterator(im):
                rgba = img.convert("RGBA").tobytes()
                result.append((rgba, round(img.info.get("duration", 0))))
            return plays, result

    def select(src, dst, n, code=0):
        result = subprocess.run(
            [exe, src, dst, "--frame", str(n)],
            capture_output=True,
            timeout=20,
            env={**os.environ, "PATH": "/nonexistent"},
        )
        assert result.returncode == code, (src, dst, result.stdout, result.stderr)
        if code:
            assert json.loads(result.stdout)["status"] == "selection_out_of_range"
            assert not Path(dst).exists()

    def reject(src, dst):
        assert convert(src, dst, 5)["status"] == "invalid_or_unsupported_input"
        assert not Path(dst).exists()

    # GIF repeat counts become APNG plays. Previous/background disposal,
    # unaligned patches, full transparency, long delays and no repeat tag.
    sequence = []
    for i in range(6):
        frame = Image.new("RGBA", (63, 39))
        ImageDraw.Draw(frame).rectangle(
            (3 + i * 7, 5, 19 + i * 7, 15), fill=(255, i * 41, 127, 255)
        )
        sequence.append(frame)
    for repeats, plays in [(None, 1), (0, 0), (3, 4), (65535, 65536)]:
        src = f"anim14-{repeats}.gif"
        sequence[0].save(
            src,
            save_all=True,
            append_images=sequence[1:],
            disposal=[1, 2, 3, 1, 2, 1],
            duration=[10, 20, 655350, 40, 80, 250],
            **({} if repeats is None else {"loop": repeats}),
        )
        apng = src + ".apng"
        exercise(src, apng)
        expected = frames(src)[1]
        assert frames(apng) == (plays, expected)
        if repeats == 65535:
            reject(apng, "excess14.webp")
            continue
        webp = apng + ".webp"
        exercise(apng, webp)
        assert frames(webp) == (plays, expected)
        # A second independent decoder verifies subframe reconstruction.
        if repeats == 3:
            assert ff(
                "-i",
                apng,
                "-fps_mode",
                "passthrough",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgba",
                "-",
            ) == b"".join(rgba for rgba, _ in expected)
    select(src, "selected14.apng", 3)
    assert frames("selected14.apng") == (1, expected[2:3])
    select(src, "absent14.apng", 7, 5)
    select(apng, "selected14.webp", 5)
    assert frames("selected14.webp")[1][0][0] == expected[4][0]
    Path("cut14.gif").write_bytes(Path(src).read_bytes()[:-8])
    reject("cut14.gif", "cut14.apng")

    # Independent lossless WebP source with fractional alpha and millisecond
    # delays. Verify all decoded pixels in both conversion directions.
    sequence[0].paste((0, 70, 200, 255), (0, 0, 63, 39))
    sequence[1].paste((255, 160, 20, 127), (9, 1, 13, 35))
    delays = [25, 75, 87, 94, 121, 193]
    webp = "anim14.webp"
    sequence[0].save(
        webp,
        save_all=True,
        append_images=sequence[1:],
        lossless=True,
        duration=delays,
        loop=17,
    )
    expected = frames(webp)
    assert len(expected[1]) == 6
    exercise(webp, "anim14.apng")
    assert frames("anim14.apng") == expected
    exercise("anim14.apng", "back14.webp")
    assert frames("back14.webp") == expected
    select(webp, "selected-web14.apng", 2)
    assert frames("selected-web14.apng") == (1, expected[1][1:2])
    select(webp, "absent14.apng", 7, 5)
    for ext in ["gif", "webp"]:
        src = "single14." + ext
        sequence[0].save(src, lossless=True)
        exercise(src, src + ".apng")
        assert frames(src + ".apng") == (1, frames(src)[1])

    # An APNG fallback poster must never become an animation frame.
    # Replace every delay with 1/60 s, with a valid CRC, and make sure
    # fractional milliseconds carry over instead of accumulating drift.
    sequence[0].save(
        "poster14.apng",
        save_all=True,
        default_image=True,
        append_images=sequence[1:],
        duration=delays,
        loop=5,
        disposal=[0, 1, 2, 0, 2],
        blend=[0, 0, 0, 1, 0],
    )
    original = Path("poster14.apng").read_bytes()

    def retime(num, den):
        src = bytearray(original)
        pos = 8
        while pos < len(src):
            size = struct.unpack_from(">I", src, pos)[0]
            if src[pos + 4 : pos + 8] == b"fcTL":
                struct.pack_into(">HH", src, pos + 28, num, den)
                crc = zlib.crc32(src[pos + 4 : pos + 8 + size])
                struct.pack_into(">I", src, pos + 8 + size, crc)
            pos += 12 + size
        Path("poster14.apng").write_bytes(src)

    retime(1, 60)
    exercise("poster14.apng", "poster14.webp")
    plays, decoded = frames("poster14.webp")
    assert plays == 5 and [d for _, d in decoded] == [17, 16, 17, 17, 16]
    assert [rgba for rgba, _ in decoded] == [
        rgba for rgba, _ in frames("poster14.apng")[1][1:]
    ]
    retime(65535, 1)
    reject("poster14.apng", "excess14.webp")
    Path("cut14.apng").write_bytes(original[:-9])
    reject("cut14.apng", "cut14.webp")
    invalid = bytearray(Path(webp).read_bytes())
    at = invalid.index(b"ANMF") + 20
    # A 65537 ms delay requires more than 16 bits in lowest terms.
    invalid[at : at + 3] = (65537).to_bytes(3, "little")
    Path("long14.webp").write_bytes(invalid)
    reject("long14.webp", "long14.apng")
    Path("cut14.webp").write_bytes(invalid[:-3])
    reject("cut14.webp", "cut-web14.apng")
    print(
        "GIF/WebP to APNG and APNG to WebP pixels, duration, playback counts and rejection cases OK"
    )
