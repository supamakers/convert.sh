"""Interoperability tests. External tools only generate fixtures and check results."""

import json
import random
import subprocess
from fractions import Fraction
from itertools import permutations
from pathlib import Path


def probe(path):
    return json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "stream=sample_rate,channels,codec_name,width,height,avg_frame_rate:packet=pts_time:format=duration",
                "-of",
                "json",
                path,
            ],
            timeout=20,
        )
    )


def audio(exercise, convert, ff):
    formats = ["wav", "aiff", "flac", "au"]
    for depth, ch, hz in [(16, 2, 48000), (24, 1, 44100), (24, 2, 96000)]:
        prefix = f"a{depth}x{ch}"
        data = random.Random(depth + ch).randbytes(ch * (depth // 8) * 1001)
        Path("samples.raw").write_bytes(data)
        fmt = f"s{depth}le"
        for ext in formats:
            codec = (
                "flac"
                if ext == "flac"
                else f"pcm_s{depth}" + ("le" if ext == "wav" else "be")
            )
            ff(
                "-f",
                fmt,
                "-ar",
                str(hz),
                "-ac",
                str(ch),
                "-i",
                "samples.raw",
                "-c:a",
                codec,
                prefix + "." + ext,
            )
        for src, dst in permutations(formats, 2):
            output = f"{prefix}-{src}.{dst}"
            exercise(prefix + "." + src, output)
            assert ff("-i", output, "-f", fmt, "-") == data, (src, dst, depth)
            stream = probe(output)["streams"][0]
            assert stream["channels"] == ch and int(stream["sample_rate"]) == hz
    for ext in formats:
        broken = f"truncated.{ext}"
        Path(broken).write_bytes(Path(prefix + "." + ext).read_bytes()[:-5])
        dest = "refused.wav" if ext != "wav" else "refused.flac"
        convert(broken, dest, 5)
        assert not Path(dest).exists()
    print("All 12 audio directions match independent PCM, rate and channel checks")


def video(exercise, convert, ff):
    for num, den in [(24, 1), (25, 1), (30000, 1001), (60000, 1001)]:
        name = f"clip-{num}"
        src = name + ".y4m"
        mkv = name + ".mkv"
        frames = 37
        rate = f"{num}/{den}"
        ff(
            "-f",
            "lavfi",
            "-i",
            f"testsrc2=s=96x64:r={rate}",
            "-frames:v",
            str(frames),
            src,
        )
        raw = Path(src).read_bytes().split(b"\n", 1)[1]
        pixels = ff("-i", src, "-f", "rawvideo", "-")
        exercise(src, mkv)
        for origin in (src, mkv):
            output = origin + ".mp4"
            exercise(origin, output)
            movie = probe(output)
            assert (
                movie["streams"][0]["codec_name"] == "h264"
                and len(movie["packets"]) == frames
            )
            for i, packet in enumerate(movie["packets"]):
                assert abs(float(packet["pts_time"]) - i * den / num) <= 0.000501
            assert ff("-i", output, "-f", "rawvideo", "-") == pixels
            assert exercise(output, output + ".y4m").split(b"\n", 1)[1] == raw
        info = probe(mkv)
        assert len(info["streams"]) == 1
        s = info["streams"][0]
        assert (s["width"], s["height"], s["codec_name"]) == (96, 64, "ffv1"), s
        # DefaultDuration is in whole nanoseconds. ffprobe may reduce the ratio.
        delta = abs(1 / Fraction(s["avg_frame_rate"]) - Fraction(den, num))
        assert delta <= Fraction(1, 1_000_000_000), s
        assert abs(float(info["format"]["duration"]) - frames * den / num) < 0.000002
        assert len(info["packets"]) == frames
        for i, packet in enumerate(info["packets"]):
            assert abs(float(packet["pts_time"]) - i * den / num) <= 0.000501
        assert ff("-i", mkv, "-f", "rawvideo", "-") == pixels
        # Check our decoder with both our own keyframes and FFmpeg's inter frames.
        external = name + "-external.mkv"
        ff(
            "-i",
            src,
            "-c:v",
            "ffv1",
            "-level",
            "3",
            "-coder",
            "1",
            "-g",
            "12",
            "-slices",
            "4",
            external,
        )
        for path in (mkv, external):
            data = exercise(path, path + "-decoded.y4m")
            header, body = data.split(b"\n", 1)
            assert f"F{num}:{den} ".encode() in header and body == raw
    ff(
        "-i",
        mkv,
        "-f",
        "lavfi",
        "-i",
        "anullsrc=r=44100:cl=mono",
        "-c:v",
        "copy",
        "-c:a",
        "pcm_s16le",
        "-shortest",
        "extra.mkv",
    )

    def refuse(path):
        target = "reject.y4m" if path.endswith(".mkv") else "reject.mkv"
        convert(path, target, 5)
        assert not Path(target).exists()

    refuse("extra.mkv")
    original = Path(mkv).read_bytes()
    tampered = bytearray(original)
    tampered[-1] ^= 1
    # Second cluster's timestamp is an unsigned one-byte EBML value.
    stamp = b"\xe7\x10\x00\x00\x01\x11"
    assert stamp in original
    for content in [
        original[:-1],
        tampered,
        original.replace(stamp, stamp[:-1] + b"\x19", 1),
        b"non-video",
    ]:
        Path("broken.mkv").write_bytes(content)
        refuse("broken.mkv")
    y = Path(src).read_bytes()
    for content in [
        y[:-1],
        y.replace(b" Ip ", b" It ", 1),
        y.replace(b"C420jpeg", b"C444", 1),
        y.replace(b"F60000:1001", b"F0:0", 1),
        y.replace(b"FRAME\n", b"BOGUS\n", 1),
    ]:
        Path("broken.y4m").write_bytes(content)
        refuse("broken.y4m")
    print(
        "FFV1 and H.264 frames, independent encoding, fractional timing, corruption and extra-track refusal OK"
    )
