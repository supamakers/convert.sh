"""Independent readers for the audio and video extensions in alpha.16."""

from array import array
import io
import json
import os
from pathlib import Path
import subprocess
import zipfile

from PIL import Image


def audio(exercise, convert, ff):
    ff(
        "-f",
        "lavfi",
        "-i",
        "aevalsrc=0.27*sin(440*2*PI*t)|0.17*sin(800*2*PI*t):s=48000:d=0.192",
        "air16.wav",
    )
    for kind in ["mp2", "mp3", "ac3", "eac3", "flac", "aiff", "au"]:
        ff("-i", "air16.wav", "air16." + kind)
    # 128 kb/s, 48 kHz, 384 samples per packet. Zero allocations are silence.
    Path("air16.mp1").write_bytes((bytes.fromhex("ffff44c0") + bytes(124)) * 24)

    def samples(name):
        return array("h", ff("-i", name, "-f", "s16le", "-"))

    original = samples("air16.wav")
    for src in ["mp1", "mp2", "ac3", "eac3", "wav", "aiff", "au", "flac", "mp3"]:
        source = "air16." + src
        targets = ["mp2", "ac3"]
        reference = samples(source)
        if src in ["mp1", "mp2", "ac3", "eac3"]:
            targets.extend(["wav", "aiff", "au", "flac", "opus", "mp3", "aac", "m4a"])
            Path("short16." + src).write_bytes(Path(source).read_bytes()[:-1])
            convert("short16." + src, "no16.wav", 5)
            assert not Path("no16.wav").exists()
        for dst in targets:
            if src == dst:
                continue
            name = f"air16-{src}.{dst}"
            exercise(source, name)
            decoded = samples(name)
            assert len(reference) <= len(decoded) + 2048 <= len(reference) + 9000, (
                name,
                len(reference),
                len(decoded),
            )
            if dst in ["wav", "aiff", "au", "flac"]:
                assert len(decoded) == len(reference)
                assert max(abs(a - b) for a, b in zip(decoded, reference)) <= 4, name
            if src == "wav":
                shift = (481 if dst == "mp2" else 256) * 2
                assert len(decoded) >= len(original) + shift
                error = sum((a - b) ** 2 for a, b in zip(original, decoded[shift:]))
                assert error < 0.01 * sum(a * a for a in original), (name, error)
            elif src != "mp1":
                assert max(decoded) > 1000, name
    ff("-i", "air16.wav", "-ar", "24000", "-ac", "1", "-c:a", "pcm_s24be", "low16.aiff")
    convert("low16.aiff", "low16.mp2")
    assert max(samples("low16.mp2")) > 1000
    convert("low16.aiff", "low16.ac3", 5)
    assert not Path("low16.ac3").exists()
    ff("-i", "air16.wav", "-ac", "6", "surround16.ac3")
    convert("surround16.ac3", "no16.flac", 5)
    assert not Path("no16.flac").exists()
    # Reference libFLAC, mono 8-bit silence. Do not pass 8-bit samples into a 16/24-bit reader.
    Path("tiny16.flac").write_bytes(
        bytes.fromhex(
            "664c6143000000221000100000000a00000c0ac44070000019d78c5edde9"
            "f9a769ad3c4f3cf12bc48f2c84000028200000007265666572656e636520"
            "6c6962464c414320312e352e3020323032353032313100000000fff8c902"
            "00170000bcbafff879020109d60700004d17"
        )
    )
    ff("-i", "air16.wav", "-ac", "6", "surround16.flac")
    for bad in ("tiny16.flac", "surround16.flac"):
        for dst in ["mp2", "ac3"]:
            convert(bad, "refuse16." + dst, 5)
            assert not Path("refuse16." + dst).exists()
    print(
        "48 audio routes, decoded samples, encoder delay, stereo and damaged packets OK"
    )


def video(exe, exercise, convert, ff):
    def select(src, dst, n):
        r = subprocess.run(
            [exe, src, dst, "--frame", str(n)],
            capture_output=True,
            timeout=45,
            env={**os.environ, "PATH": "/nonexistent"},
        )
        assert r.returncode == 0, (src, dst, r.stdout, r.stderr)

    ff("-f", "lavfi", "-i", "testsrc2=s=96x64:r=25:d=0.4", "show16.y4m")
    for ext, codec in [("m1v", "mpeg1video"), ("m2v", "mpeg2video")]:
        src = "show16." + ext
        ff("-i", "show16.y4m", "-c:v", codec, "-bf", "2", "-q:v", "2", "-f", codec, src)
        base = "movie16-" + ext + "."
        for dst in ["y4m", "png", "jpeg", "webp", "apng", "zip"]:
            exercise(src, base + dst)
        ref = ff("-i", src, "-fps_mode", "passthrough", "-f", "rawvideo", "-")
        dec = ff("-i", base + "y4m", "-f", "rawvideo", "-")
        assert len(dec) == len(ref) == 96 * 64 * 3 // 2 * 10
        assert max(abs(a - b) for a, b in zip(ref, dec)) <= 2
        assert (
            Image.open(base + "apng").n_frames
            == Image.open(base + "webp").n_frames
            == 10
        )
        assert Image.open(base + "jpeg").size == (96, 64)
        with zipfile.ZipFile(base + "zip") as z:
            assert z.read("frame-0001.png") == Path(base + "png").read_bytes()
        Path("short16." + ext).write_bytes(Path(src).read_bytes()[:40])
        convert("short16." + ext, "absent16.y4m", 5)
        assert not Path("absent16.y4m").exists()
    for ext in ["m1v", "m2v", "mp4", "mov", "mkv", "webm", "ivf", "hevc", "y4m"]:
        source = "show16." + ext if ext.startswith(("m1v", "m2v")) else "clip15." + ext
        name = "motion16-" + ext + ".gif"
        exercise(source, name)
        num = 10 if source.startswith("show") else 6
        with Image.open(name) as im:
            assert im.n_frames == num
            total = 0
            for i in range(num):
                im.seek(i)
                total += im.info["duration"]
            assert total == (400 if num == 10 else 250), (source, total)
        select(source, "one16-" + ext + ".gif", 3)
        assert Image.open("one16-" + ext + ".gif").n_frames == 1
    select("clip15.mp4", "clean16.png", 4)
    for ext, codec in [("mp4", "ac3"), ("mov", "pcm_s16le")]:
        name = "ignore16." + ext
        ff(
            "-i",
            "clip15.mp4",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=48000:d=0.25",
            "-c:v",
            "copy",
            "-c:a",
            codec,
            name,
        )
        select(name, name + ".png", 4)
        assert Path(name + ".png").read_bytes() == Path("clean16.png").read_bytes()
    for depth in [8, 10]:
        name = f"hevc16-{depth}.mp4"
        ff(
            "-i",
            "show16.y4m",
            "-pix_fmt",
            "yuv420p10le" if depth == 10 else "yuv420p",
            "-c:v",
            "libx265",
            "-x265-params",
            "log-level=error:pools=1:bframes=2",
            "-tag:v",
            "hvc1",
            name,
        )
        ref = ff("-i", name, "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
        for ext in ["mp4", "mov", "mkv"]:
            source = f"hevc16-{depth}." + ext
            if ext != "mp4":
                ff("-i", name, "-c", "copy", source)
            select(source, source + ".png", 7)
            convert(source, source + ".zip")
            with zipfile.ZipFile(source + ".zip") as z:
                assert z.read("frame-0007.png") == Path(source + ".png").read_bytes()
                for i in range(10):
                    pixels = (
                        Image.open(io.BytesIO(z.read(f"frame-{i+1:04d}.png")))
                        .convert("RGB")
                        .tobytes()
                    )
                    target = ref[i * len(pixels) : (i + 1) * len(pixels)]
                    assert (
                        sum(abs(a - b) for a, b in zip(pixels, target)) / len(pixels)
                        < 4.5
                    ), (source, i)
    print(
        "MPEG-1/2 elementary video, nine GIF routes, 8- and 10-bit HEVC container frames OK"
    )


def inventory(exercise, convert):
    import csv

    for ext in ("tar", "zip", "txz", "tzst", "tgz"):
        source = "bundle." + ext
        ref = json.loads(Path(f"list15-{ext}.json").read_bytes())
        lines = exercise(source, f"names16-{ext}.jsonl")
        assert [json.loads(line) for line in lines.splitlines()] == ref
        for dst, delimiter in [("csv", ","), ("tsv", "\t")]:
            blob = exercise(source, f"names16-{ext}." + dst)
            rows = csv.DictReader(io.StringIO(blob.decode()), delimiter=delimiter)
            assert list(rows) == [
                dict(
                    path=x["path"],
                    bytes=str(x["bytes"]),
                    directory=str(x["directory"]).lower(),
                )
                for x in ref
            ]
    convert("unsafe.zip", "denied16.jsonl", 5)
    assert not Path("denied16.jsonl").exists()
    print("15 archive inventory directions, UTF-8 names and unsafe paths OK")


def large_frames(call):
    # Independent source and demuxer fixtures produced by phase8.large_media.
    call("large.y4m", "end16.png", "--frame", "175")
    call("large-ffv1.mkv", "end-mkv16.png", "--frame", "175")
    assert Path("end16.png").read_bytes() == Path("end-mkv16.png").read_bytes()
    for ext in ["mp4", "mov"]:
        call("video-only." + ext, "end16-" + ext + ".png", "--frame", "175")
        assert Image.open("end16-" + ext + ".png").size == (640, 480)
    # 68 MiB of actual Y4M. Different first and last images, compact animation.
    with open("long16.y4m", "wb") as f:
        f.write(b"YUV4MPEG2 W1024 H768 F25:1 Ip A1:1 C420jpeg\n")
        for i in range(60):
            f.write(b"FRAME\n" + bytes([16 + i]) * 786432 + bytes([128]) * 393216)
    assert Path("long16.y4m").stat().st_size > 67108864
    call("long16.y4m", "long16.apng")
    with Image.open("long16.apng") as im:
        assert im.n_frames == 60
        im.seek(59)
        assert im.getpixel((42, 42))[0] == 69
    call("long16.y4m", "short16.png", "--frame", "61", code=5)
    assert not Path("short16.png").exists()
    with open("many16.y4m", "wb") as f:
        f.write(b"YUV4MPEG2 W32 H32 F25:1 Ip A1:1 C420jpeg\n")
        f.write((b"FRAME\n" + bytes([128]) * 1536) * 4096)
    call("many16.y4m", "last16.png", "--frame", "4096")
    call("many16.y4m", "many16.zip", code=5)
    assert not Path("many16.zip").exists()
    print("Video stills beyond 64 MiB, late selection and long APNG export OK")
