"""Compare native decoders, video packet copies and audio timing with FFmpeg."""

from array import array
from pathlib import Path

from mpeg import correlation


def modern(exercise, convert, ff):
    def raw(path):
        return ff(
            "-i", path, "-map", "0:v", "-fps_mode", "passthrough", "-f", "rawvideo", "-"
        )

    def pcm(path):
        return array("h", ff("-i", path, "-map", "0:a", "-f", "s16le", "-"))

    def packets(path, kind):
        return ff("-i", path, "-map", "0:" + kind, "-c", "copy", "-f", "data", "-")

    def reject(path, out):
        convert(path, out, 5)
        assert not Path(out).exists()

    ff("-f", "lavfi", "-i", "testsrc2=s=128x96:r=25:d=0.6", "nine.y4m")
    for ext, tag in [("mp4", "hev1"), ("mov", "hvc1")]:
        source = "nine." + ext
        ff(
            "-i",
            "nine.y4m",
            "-c:v",
            "libx265",
            "-x265-params",
            "log-level=error:pools=none",
            "-tag:v",
            tag,
            source,
        )
        expected = raw(source)
        for target in [".hevc", ".y4m", ".mkv"]:
            dest = source + target
            exercise(source, dest)
            assert raw(dest) == expected, dest
        exercise(source + ".hevc", source + ".rewrapped.mp4")
        assert raw(source + ".rewrapped.mp4") == expected
        print(source, "HEVC frames matched")
    ff("-f", "lavfi", "-i", "anoisesrc=d=0.6:r=48000:seed=3:a=0.12", "nine.wav")
    ff("-i", "nine.mov", "-i", "nine.wav", "-c:v", "copy", "-c:a", "aac", "camera9.mov")
    for target in ["mp4", "mkv"]:
        dest = "camera9." + target
        exercise("camera9.mov", dest)
        for kind in ["v", "a"]:
            assert packets(dest, kind) == packets("camera9.mov", kind)
        assert raw(dest) == raw("camera9.mov")
    reject("camera9.mov", "silent9.y4m")
    ff(
        "-f",
        "lavfi",
        "-i",
        "testsrc2=s=128x96:r=30000/1001:d=0.501",
        "-c:v",
        "libx265",
        "-x265-params",
        "log-level=error:pools=none",
        "-pix_fmt",
        "yuv420p10le",
        "-tag:v",
        "hvc1",
        "ten9.mov",
    )
    exercise("ten9.mov", "ten9.mp4")
    for src in ["ten9.mov", "ten9.mp4"]:
        header = exercise(src, src + ".y4m").splitlines()[0]
        assert b"420p10" in header and b" F30000:1001 " in header
        assert raw(src + ".y4m") == raw("ten9.mov")
    print("10-bit HEVC and fractional frame timing OK")
    data = bytearray(Path("nine.mov").read_bytes())
    data[data.index(b"hvcC") + 4 + 21] = 2
    Path("corrupt9.mov").write_bytes(data)
    for target in ["mp4", "mkv", "hevc", "y4m"]:
        reject("corrupt9.mov", "corrupt9." + target)
    ff("-i", "nine.y4m", "-c:v", "libx264", "avc9.mp4")
    reject("avc9.mp4", "wrong9.hevc")
    for codec in ["libvpx", "libvpx-vp9", "libaom-av1"]:
        src = codec + "-9.ivf"
        args = ["-cpu-used", "8"] if codec == "libaom-av1" else []
        ff("-i", "nine.y4m", "-threads", "1", "-c:v", codec, *args, src)
        expected = raw(src)
        exercise(src, src + ".y4m")
        assert raw(src + ".y4m") == expected
        exercise(src, src + ".mp4")
        assert len(raw(src + ".mp4")) == len(expected)
        exercise(src, src + ".webm")
        exercise(src + ".webm", src + ".webm.y4m")
        assert raw(src + ".webm.y4m") == expected
        av = codec + "-9.webm"
        ff("-i", src, "-i", "nine.wav", "-c:v", "copy", "-c:a", "libopus", av)
        exercise(av, av + ".mkv")
        exercise(av + ".mkv", av + ".back.webm")
        for dest in [av + ".mkv", av + ".back.webm"]:
            assert raw(dest) == expected
            assert pcm(dest) == pcm(av)
            for kind in ["v", "a"]:
                assert packets(av, kind) == packets(dest, kind), (dest, kind)
        exercise(av, av + ".mp4")
        actual = raw(av + ".mp4")
        assert (
            len(expected) == len(actual)
            and sum(abs(x - y) for x, y in zip(actual, expected)) / len(expected) < 12
        )
        exercise(av + ".mp4", av + ".wav")
        ref = pcm(av)
        result = pcm(av + ".wav")
        assert len(result) == len(ref) and correlation(result, ref) > 0.75, (
            len(ref),
            len(result),
            correlation(result, ref),
        )
        print(codec, "frames, Opus packet copies and AAC audio matched")
    ff(
        "-i",
        "nine.y4m",
        "-i",
        "nine.wav",
        "-c:v",
        "libvpx",
        "-c:a",
        "libvorbis",
        "vorbis9.webm",
    )
    reject("vorbis9.webm", "vorbis9.mp4")
    reject("vorbis9.webm", "vorbis9.mkv")
    ff(
        "-i",
        "libvpx-vp9-9.webm",
        "-map",
        "0:v",
        "-map",
        "0:a",
        "-map",
        "0:a",
        "-c",
        "copy",
        "dual9.webm",
    )
    ff(
        "-i",
        "libvpx-vp9-9.ivf",
        "-itsoffset",
        "0.15",
        "-i",
        "nine.wav",
        "-c:v",
        "copy",
        "-c:a",
        "libopus",
        "late9.webm",
    )
    for src in ["dual9.webm", "late9.webm"]:
        for ext in ["mp4", "mkv"]:
            reject(src, "dropped9." + ext)


def encoders(exe, exercise, convert, ff):
    import os, json, random, subprocess

    def run(*args, code=0):
        result = subprocess.run(
            [exe, *args],
            capture_output=True,
            timeout=30,
            env={**os.environ, "PATH": "/nonexistent"},
        )
        assert result.returncode == code, (args, result.stdout, result.stderr)
        return json.loads(result.stdout)

    def pixels(name):
        return ff(
            "-err_detect",
            "explode",
            "-i",
            name,
            "-fps_mode",
            "passthrough",
            "-f",
            "rawvideo",
            "-",
        )

    run("nine.y4m", "native9.mp4", "--codec", "hevc")
    exercise("native9.mp4", "native9.hevc")
    exercise("native9.mp4", "native9.y4m")
    assert pixels("native9.mp4") == pixels("native9.hevc") == pixels("native9.y4m")
    for w, h in [(16, 16), (80, 72), (128, 96), (456, 232)]:
        # Flat, high-contrast and random planes exercise coefficient contexts,
        # partial superblocks and carry propagation in both range coders.
        n = w * h * 3 // 2
        frames = [
            bytes([128]) * n,
            bytes([0, 255]) * (n // 2),
            random.Random(w).randbytes(n),
        ]
        src = f"lossless{w}.y4m"
        Path(src).write_bytes(
            f"YUV4MPEG2 W{w} H{h} F30000:1001 Ip A1:1 C420jpeg\n".encode()
            + b"".join(b"FRAME\n" + p for p in frames)
        )
        for codec in ["vp9", "av1"]:
            for ext in ["ivf", "webm"]:
                dest = f"lossless{w}-{codec}.{ext}"
                args = [src, dest, "--codec", codec]
                assert (
                    run("plan", *args)["engine"] == "blood." + codec
                    and not Path(dest).exists()
                )
                assert run(*args)["engine"] == "blood." + codec
                assert pixels(dest) == b"".join(frames)
                exercise(dest, dest + ".y4m")
                assert pixels(dest + ".y4m") == b"".join(frames)
                if ext == "ivf":
                    data = Path(dest).read_bytes()
                    assert data[8:12] == (b"AV01" if codec == "av1" else b"VP90")
                    Path("short9.ivf").write_bytes(data[:-1])
                    convert("short9.ivf", "invalid9.y4m", 5)
                    assert not Path("invalid9.y4m").exists()
    ff("-f", "lavfi", "-i", "testsrc2=s=66x68:r=25:d=0.08", "unaligned.y4m")
    for codec in ["vp9", "av1"]:
        run("unaligned.y4m", "--to", "webm", "--codec", codec, code=5)
        assert not Path("unaligned.webm").exists()
    run("nine.y4m", "--to", "mp4", "--codec", "vp9", code=2)
    run("nine.y4m", "--to", "webm", "--codec", "unknown", code=2)
    print("Independent VP9 and AV1 lossless encoding OK")

    def signal(path):
        return array("h", ff("-i", path, "-f", "s16le", "-"))

    ff(
        "-f",
        "lavfi",
        "-i",
        "anoisesrc=d=0.413:r=48000:seed=7:a=0.2:c=pink",
        "mono9.wav",
    )
    for ext in ["wav", "au", "aiff"]:
        src = "mono9." + ext
        if ext != "wav":
            ff("-i", "mono9.wav", "-c:a", "pcm_s16be", src)
        dest = src + ".opus"
        exercise(src, dest)
        exercise(dest, dest + ".wav")
        a, b, c = signal(src), signal(dest), signal(dest + ".wav")
        assert len(a) == len(b) == len(c)
        assert max(abs(x - y) for x, y in zip(b, c)) <= 2
        assert correlation(a, b) > 0.97
    ff("-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono:d=0.03", "quiet9.wav")
    exercise("quiet9.wav", "quiet9.opus")
    assert signal("quiet9.opus") == signal("quiet9.wav")
    for rate, channels in [(44100, 1), (44100, 2)]:
        src = f"invalid9-{rate}-{channels}.wav"
        ff("-i", "mono9.wav", "-ar", str(rate), "-ac", str(channels), src)
        convert(src, "bad9.opus", 5)
        assert not Path("bad9.opus").exists()
    print("Experimental mono CELT encoder, sample counts, silence and PCM guards OK")
