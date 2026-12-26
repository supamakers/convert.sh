"""Exercise the alpha.10 codecs and track metadata with independent readers."""

from array import array
import json
import os
from pathlib import Path
import subprocess

from mpeg import correlation


def media(exe, exercise, convert, ff):
    # Reuse the 8/10-bit camera and B-frame fixtures from phase9.modern.
    def raw(p):
        return ff(
            "-err_detect",
            "explode",
            "-i",
            p,
            "-map",
            "0:v",
            "-fps_mode",
            "passthrough",
            "-f",
            "rawvideo",
            "-",
        )

    def packets(p, stream):
        return ff("-i", p, "-map", "0:" + stream, "-c", "copy", "-f", "data", "-")

    def reject(p, out):
        convert(p, out, 5)
        assert not Path(out).exists()

    def signal(p):
        return array("h", ff("-i", p, "-f", "s16le", "-"))

    ff(
        "-f",
        "lavfi",
        "-i",
        "anoisesrc=d=0.423:r=48000:seed=2:a=0.1:c=pink",
        "-f",
        "lavfi",
        "-i",
        "anoisesrc=d=0.423:r=48000:seed=967:a=0.1:c=pink",
        "-filter_complex",
        "[0:a][1:a]amerge=inputs=2",
        "stereo10.wav",
    )
    original = signal("stereo10.wav")
    for ext in ["wav", "au", "aiff"]:
        src = "stereo10." + ext
        if ext != "wav":
            ff("-i", "stereo10.wav", "-c:a", "pcm_s16be", src)
        dest = src + ".opus"
        exercise(src, dest)
        exercise(dest, dest + ".wav")
        decoded, native = signal(dest), signal(dest + ".wav")
        assert len(original) == len(decoded) == len(native)
        assert max(abs(x - y) for x, y in zip(decoded, native)) <= 2
        for channel in [0, 1]:
            assert correlation(original[channel::2], decoded[channel::2]) > 0.97
            assert (
                abs(correlation(original[channel::2], decoded[1 - channel :: 2])) < 0.15
            )
    ff("-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=0.031", "quiet10.wav")
    exercise("quiet10.wav", "quiet10.opus")
    assert signal("quiet10.opus") == signal("quiet10.wav")
    print(
        "Stereo Opus channel separation, sample counts, silence and independent decode OK"
    )

    # Every pair repeats, but later pictures introduce moving edges. Span
    # a periodic key frame and make sure decoding resumes from that frame.
    ff(
        "-f",
        "lavfi",
        "-i",
        "testsrc2=s=96x64:r=24:d=1.375",
        "-vf",
        "fps=48",
        "long10.y4m",
    )
    frames = raw("long10.y4m")
    for codec in ["vp9", "av1"]:
        for ext in ["webm", "ivf"]:
            dest = f"long10-{codec}.{ext}"
            subprocess.check_output(
                [exe, "long10.y4m", dest, "--codec", codec],
                env={**os.environ, "PATH": "/nonexistent"},
                timeout=30,
            )
            info = json.loads(
                subprocess.check_output(
                    [
                        "ffprobe",
                        "-v",
                        "error",
                        "-show_entries",
                        "packet=size,flags",
                        "-of",
                        "json",
                        dest,
                    ]
                )
            )["packets"]
            assert (
                len(info) == 66 and "K" in info[0]["flags"] and "K" in info[60]["flags"]
            )
            assert "K" not in info[1]["flags"] and int(info[1]["size"]) * 10 < int(
                info[0]["size"]
            )
            assert raw(dest) == frames
            exercise(dest, dest + ".y4m")
            assert raw(dest + ".y4m") == frames
    print(
        "VP9 and AV1 prediction, packet sizes, keyframe refresh and exact decoded frames OK"
    )

    ff("-i", "ten9.mov", "-c", "copy", "external10.mkv")
    for src in ["nine.mp4.mkv", "nine.mov.mkv", "external10.mkv", "camera9.mkv"]:
        expected = raw(src)
        for ext in ["hevc", "mp4", "y4m"]:
            dest = src + "." + ext
            if src == "camera9.mkv" and ext == "y4m":
                reject(src, dest)
                continue
            exercise(src, dest)
            assert raw(dest) == expected
            if ext == "mp4":
                assert packets(src, "v") == packets(dest, "v")
                if src == "camera9.mkv":
                    assert packets(src, "a") == packets(dest, "a")
                    assert signal(dest) == signal("camera9.mov")
    exercise("avc9.mp4", "wrong10.mkv")
    reject("wrong10.mkv", "wrong10.hevc")
    malformed = bytearray(Path("nine.mov.mkv").read_bytes())
    malformed[malformed.index(b"V_MPEGH/ISO/HEVC")] = 0
    Path("broken10.mkv").write_bytes(malformed)
    reject("broken10.mkv", "broken10.mp4")
    print(
        "HEVC Matroska packet copies, raw extraction, 10-bit decoding and AAC trimming OK"
    )

    for orig in ["avc9.mp4", "nine.mov", "ten9.mov"]:
        for angle in [90, 180, 270]:
            p = f"{orig}-{angle}.mov"
            ff("-display_rotation:v:0", str(angle), "-i", orig, "-c", "copy", p)
            exercise(p, p + ".y4m")
            exercise(p, p + ".mp4")
            assert raw(p) == raw(p + ".y4m") == raw(p + ".mp4")
            assert packets(p, "v") == packets(p + ".mp4", "v")
            mkv = p + ".mkv"
            exercise(p, mkv)
            exercise(mkv, mkv + ".mp4")
            exercise(mkv, mkv + ".y4m")
            assert raw(p) == raw(mkv) == raw(mkv + ".mp4") == raw(mkv + ".y4m")
            assert packets(p, "v") == packets(mkv + ".mp4", "v")
            if orig != "avc9.mp4":
                reject(p, p + ".hevc")
                reject(mkv, mkv + ".hevc")
    ff("-display_rotation:v:0", "45", "-i", "avc9.mp4", "-c", "copy", "angle10.mp4")
    reject("angle10.mp4", "angle10.y4m")
    ff("-i", "angle10.mp4", "-c", "copy", "angle10.mkv")
    reject("angle10.mkv", "angle10.y4m")
    ff(
        "-display_rotation:v:0",
        "90",
        "-i",
        "camera9.mov",
        "-c",
        "copy",
        "external-camera10.mkv",
    )
    exercise("external-camera10.mkv", "external-camera10.mp4")
    assert raw("external-camera10.mkv") == raw("external-camera10.mp4")
    assert packets("camera9.mov", "a") == packets("external-camera10.mp4", "a")
    print("AVC, HEVC and Main 10 quarter turns and unsupported transform refusal OK")
