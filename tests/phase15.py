"""Check agent-oriented clip, audio, data, transcript and archive routes."""

import base64
import csv
import gzip
import io
import json
import lzma
import os
import subprocess
import zipfile
import zlib
from pathlib import Path

from PIL import Image
from openpyxl import load_workbook


def video(exe, exercise, convert, ff):
    def select(src, dst, n, code=0):
        r = subprocess.run(
            [exe, src, dst, "--frame", str(n)],
            capture_output=True,
            timeout=20,
            env={**os.environ, "PATH": "/nonexistent"},
        )
        assert r.returncode == code, (src, dst, r.stdout, r.stderr)
        if code:
            assert not Path(dst).exists()
        return json.loads(r.stdout)

    ff("-f", "lavfi", "-i", "testsrc2=s=64x48:r=24:d=0.25", "clip15.y4m")
    for src in ["mp4", "mov", "mkv"]:
        ff(
            "-i",
            "clip15.y4m",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-bf",
            "2",
            "clip15." + src,
        )
    for src in ["ivf", "webm"]:
        ff("-i", "clip15.y4m", "-c:v", "libvpx-vp9", "-lossless", "1", "clip15." + src)
    convert("clip15.y4m", "clip15.hevc")
    for src in ["mp4", "mov", "mkv", "hevc", "webm", "ivf", "y4m"]:
        source = "clip15." + src
        ref = ff("-i", source, "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
        length = 64 * 48 * 3
        assert len(ref) == 6 * length
        stem = "frames15-" + src + "."
        for dst in ["png", "zip", "jpeg", "apng", "webp"]:
            exercise(source, stem + dst)
        with zipfile.ZipFile(stem + "zip") as z:
            manifest = json.loads(z.read("manifest.json"))
            assert (manifest["width"], manifest["height"]) == (64, 48)
            assert (manifest["fps_num"], manifest["fps_den"]) == (24, 1)
            frames = manifest["frames"]
            assert len(frames) == 6 and sum(f["delay_ms"] for f in frames) == 250
            raw = [z.read(f["file"]) for f in frames]
        assert raw[0] == Path(stem + "png").read_bytes()
        select(source, stem + "four.png", 4)
        assert raw[3] == Path(stem + "four.png").read_bytes()
        assert (
            select(source, stem + "absent.png", 7, 5)["status"]
            == "selection_out_of_range"
        )
        decoded = []
        for i, blob in enumerate(raw):
            pixels = Image.open(io.BytesIO(blob)).convert("RGB").tobytes()
            target = ref[i * length : (i + 1) * length]
            error = sum(abs(a - b) for a, b in zip(pixels, target)) / length
            assert error < 3.0, (src, i, error)
            decoded.append(pixels)
        assert Image.open(stem + "jpeg").size == (64, 48)
        for kind in ["apng", "webp"]:
            with Image.open(stem + kind) as im:
                assert im.n_frames == 6 and im.info["loop"] == 1
                for i, pixels in enumerate(decoded):
                    im.seek(i)
                    assert im.convert("RGB").tobytes() == pixels
                    assert int(im.info["duration"]) == frames[i]["delay_ms"]
        select(source, stem + "one.webp", 2)
        assert Image.open(stem + "one.webp").convert("RGB").tobytes() == decoded[1]
        Path("broken15." + src).write_bytes(Path(source).read_bytes()[:23])
        convert("broken15." + src, "reject15.png", 5)
        assert not Path("reject15.png").exists()
    convert("clip15.y4m", "ffv15.mkv")
    convert("ffv15.mkv", "ffv15.png")
    assert Path("ffv15.png").read_bytes() == Path("frames15-y4m.png").read_bytes()
    ff("-display_rotation:v:0", "90", "-i", "clip15.mp4", "-c", "copy", "turn15.mp4")
    convert("turn15.mp4", "turn15.png")
    assert Image.open("turn15.png").size == (48, 64)
    select("clip15.mp4", "refuse15.zip", 1, 2)
    select("clip15.mp4", "refuse15.apng", 1, 2)
    print(
        "35 clip routes, FFmpeg display order, rotation, animated timing and invalid selections OK"
    )


def audio(exercise, convert, ff):
    ff(
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=423:sample_rate=44100:duration=0.5",
        "-ac",
        "2",
        "sound15.wav",
    )
    for src in ["m4a", "aac", "mp3", "mkv", "mov", "mp4"]:
        source = "sound15." + src
        if src in ["mp4", "mov", "mkv"]:
            ff(
                "-i",
                "clip15.mp4",
                "-i",
                "sound15.wav",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                source,
            )
        else:
            ff("-i", "sound15.wav", source)
        stem = "sound15-" + src + "."
        opus = exercise(source, stem + "opus")
        convert(source, stem + "wav")
        convert(stem + "wav", stem + "ref.opus")
        assert Path(stem + "ref.opus").read_bytes() == opus
        pcm = ff("-i", stem + "opus", "-f", "s16le", "-")
        assert 0.46 < len(pcm) / (48000 * 4) < 0.6 and any(pcm)
    ff("-i", "sound15.wav", "-ar", "32000", "unsupported15.m4a")
    for name in ["clip15.mp4", "unsupported15.m4a"]:
        convert(name, "absent15.opus", 5)
        assert not Path("absent15.opus").exists()
    print("MP3 and AAC-LC to Opus, track extraction, resampling and write cleanup OK")


def tables(exercise, convert):
    rows = [
        {"Name": "東京", "ID": 9007199254740993, "Memo": "a,b\nc", "Active": True},
        {"ID": "007", "Memo": "=A1", "Active": None, "Name": "Alex"},
    ]
    Path("rows15.json").write_text(json.dumps(rows))
    Path("rows15.jsonl").write_text("\n".join(map(json.dumps, rows)))
    expected = [
        list(rows[0]),
        ["東京", "9007199254740993", "a,b\nc", "true"],
        ["Alex", "007", "=A1", ""],
    ]
    for src in ["json", "jsonl"]:
        for dst in ["csv", "tsv", "xlsx"]:
            result = exercise("rows15." + src, "table15-" + src + "." + dst)
            if dst == "xlsx":
                sheet = load_workbook(io.BytesIO(result)).active
                assert sheet["C3"].data_type == "s"
                assert [
                    [cell or "" for cell in row] for row in sheet.values
                ] == expected
            else:
                assert (
                    list(
                        csv.reader(
                            io.StringIO(result.decode()),
                            delimiter="\t" if dst == "tsv" else ",",
                        )
                    )
                    == expected
                )
    Path("bom15.json").write_text(json.dumps([{"\ufeffid": 1, "id": 2}]))
    convert("bom15.json", "bom15.xlsx")
    assert list(load_workbook("bom15.xlsx").active.values)[0] == ("\ufeffid", "id")
    for data in [
        "[]",
        "[{}]",
        '[{"a":1},{"b":2}]',
        '[{"a":1,"a":2}]',
        '[{" ":0}]',
        '[{"a":[2]}]',
        '[{"a":1,"b":2},{"a":1}]',
    ]:
        Path("badrow15.json").write_text(data)
        convert("badrow15.json", "badrow15.csv", 5)
        assert not Path("badrow15.csv").exists()
    print(
        "JSON and JSONL tables, key order, literal formulas, precision and rejected nested data OK"
    )


def files(exercise, convert):
    raw = bytes(range(256)) * 100
    Path("payload15.xz").write_bytes(lzma.compress(raw))
    decoders = {
        "bin": lambda b: b,
        "gz": gzip.decompress,
        "base64": base64.b64decode,
        "hex": lambda b: bytes.fromhex(b.decode()),
        "zlib": zlib.decompress,
        "deflate": lambda b: zlib.decompress(b, -15),
        "zst": lambda b: subprocess.check_output(["zstd", "-qdc"], input=b),
    }
    for dst, decode in decoders.items():
        assert decode(exercise("payload15.xz", "unxz15." + dst)) == raw
    Path("corrupt15.xz").write_bytes(Path("payload15.xz").read_bytes()[:-1])
    convert("corrupt15.xz", "corrupt15.bin", 5)
    # Use the independent ZIP and TAR fixtures generated by archives.archives().
    for src in ["zip", "tar", "txz", "tgz", "tzst"]:
        items = json.loads(exercise("bundle." + src, "list15-" + src + ".json"))
        got = {
            i["path"].rstrip("/"): None if i["directory"] else i["bytes"] for i in items
        }
        assert got == {
            "logs": None,
            "logs/東京.txt": len("Hello 世界\n".encode()),
            "empty": 0,
            "raw": 12800,
        }
    convert("unsafe.zip", "unsafe15.json", 5)
    assert not Path("unsafe15.json").exists()
    print("XZ single streams, normalized member sizes and unsafe archive refusal OK")


def transcripts(exercise, convert):
    Path("trans15.srt").write_text(
        "9\n01:02:03,004 --> 01:02:04,123\nHi!\n世界\n\n12\n01:10:03,004 --> 01:10:05,004\nBye\n"
    )
    convert("trans15.srt", "trans15.vtt")
    for src in ["srt", "vtt"]:
        source = "trans15." + src
        txt = exercise(source, src + "15.txt")
        rows = json.loads(exercise(source, src + "15.json"))
        assert txt.decode() == "Hi!\n世界\nBye\n"
        assert [
            json.loads(x) for x in exercise(source, src + "15.jsonl").splitlines()
        ] == rows
        assert len(rows) == 2 and rows[0] == dict(
            cue=1, start_ms=3723004, end_ms=3724123, text="Hi!\n世界"
        )
    Path("badcue15.vtt").write_text("WEBVTT\n\n00:01:00.000 --> 00:00:02.000\nOops")
    convert("badcue15.vtt", "badcue15.json", 5)
    print("SRT and VTT transcript and timed JSON cues OK")


def check(exe, exercise, convert, ff):
    tables(exercise, convert)
    transcripts(exercise, convert)
    files(exercise, convert)
    video(exe, exercise, convert, ff)
    audio(exercise, convert, ff)
