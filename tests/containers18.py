"""Verify container interop with independent FFmpeg encoders and decoders."""

import json
from pathlib import Path
import subprocess


def check(exercise, convert, ff):
    def video(name):
        return ff(
            "-i",
            name,
            "-map",
            "0:v:0",
            "-fps_mode",
            "passthrough",
            "-pix_fmt",
            "yuv420p",
            "-f",
            "rawvideo",
            "-",
        )

    def audio(name):
        return ff("-i", name, "-map", "0:a:0", "-f", "s16le", "-")

    def reject(name, ext):
        target = "denied-container18." + ext
        convert(name, target, 5)
        assert not Path(target).exists()

    def truncate(source, ext):
        bad = "broken-container18." + source.split(".")[-1]
        Path(bad).write_bytes(Path(source).read_bytes()[:-7])
        reject(bad, ext)

    picture = ["-f", "lavfi", "-i", "testsrc2=size=160x112:rate=25:duration=1"]
    tone = ["-f", "lavfi", "-i", "sine=frequency=320:sample_rate=44100:duration=1"]
    frames = ff(*picture, "-f", "rawvideo", "-")
    size = 160 * 112 * 3 // 2
    assert len(frames) == 25 * size
    raw = b"YUV4MPEG2 W160 H112 F25:1 Ip A1:1 C420jpeg\n" + b"".join(
        b"FRAME\n" + frames[i : i + size] for i in range(0, len(frames), size)
    )
    Path("source18.y4m").write_bytes(raw)
    exercise("source18.y4m", "planar18.avi")
    assert video("planar18.avi") == frames
    assert exercise("planar18.avi", "round18.y4m") == raw
    truncate("planar18.avi", "y4m")
    ff(*picture, *tone, "-c:v", "mjpeg", "-q:v", "4", "-c:a", "pcm_s16le", "jpeg18.avi")
    exercise("jpeg18.avi", "pcm18.wav")
    assert audio("jpeg18.avi") == audio("pcm18.wav")
    exercise("jpeg18.avi", "jpeg18.mp4")
    decoded = video("jpeg18.mp4")
    assert len(decoded) == len(frames)
    delta = sum(abs(a - b) for a, b in zip(decoded, video("jpeg18.avi"))) / len(decoded)
    assert delta < 12, delta
    ff(
        *picture,
        *tone,
        "-c:v",
        "libx264",
        "-bf",
        "0",
        "-c:a",
        "libmp3lame",
        "avc18.avi"
    )
    exercise("avc18.avi", "avc18.h264")
    assert video("avc18.avi") == video("avc18.h264")
    exercise("avc18.avi", "avc18.mp3")
    assert audio("avc18.avi") == audio("avc18.mp3")
    ff(*picture, "-c:v", "libx264", "-bf", "0", "no-audio18.avi")
    convert("no-audio18.avi", "no-b18.mp4")
    assert video("no-b18.mp4") == video("avc18.avi")
    ff("-i", "no-b18.mp4", "-c", "copy", "no-b18.mov")
    for src in ["no-b18.mp4", "no-b18.mov"]:
        exercise(src, src + ".avi")
        assert video(src + ".avi") == video(src)
    reject("jpeg18.avi", "mp3")
    reject("avc18.avi", "wav")
    print("AVI raw I420, MJPEG, PCM, AVC and MP3 tracks OK")

    ff(*picture, *tone, "-c:v", "libx264", "-bf", "2", "-c:a", "aac", "mix18.mp4")
    ff("-i", "mix18.mp4", "-c", "copy", "mix18.mov")
    ff("-i", "mix18.mp4", "-c", "copy", "mix18.flv")
    reference = video("mix18.flv")
    sound = audio("mix18.flv")
    for ext in ["mp4", "h264", "aac", "m4a"]:
        path = "demux18." + ext
        exercise("mix18.flv", path)
        if ext in ["mp4", "h264"]:
            assert video(path) == reference
        if ext in ["aac", "m4a"]:
            assert audio(path) == sound
    for name in [
        "mix18.mp4",
        "mix18.mov",
        "source18.y4m",
        "demux18.aac",
        "demux18.m4a",
    ]:
        dst = name + ".flv"
        exercise(name, dst)
        if name.endswith("y4m"):
            assert len(video(dst)) == len(frames)
        else:
            assert audio(dst) == sound
            if name.startswith("mix18"):
                assert video(dst) == reference
                convert(dst, dst + ".mp4")
                assert video(dst + ".mp4") == reference
    ff(*tone, "-c:a", "libmp3lame", "voice18.flv")
    exercise("voice18.flv", "voice18.mp3")
    assert audio("voice18.mp3") == audio("voice18.flv")
    exercise("voice18.mp3", "mp3-out18.flv")
    assert audio("mp3-out18.flv") == audio("voice18.flv")
    reject("mix18.mp4", "avi")
    reject("mix18.flv", "mp3")
    truncate("mix18.flv", "mp4")
    bad = bytearray(Path("mix18.flv").read_bytes())
    bad[-1] ^= 1
    Path("length18.flv").write_bytes(bad)
    reject("length18.flv", "h264")
    print(
        "AVC/AAC FLV interleaving, reordered pictures, elementary tracks and tag lengths OK"
    )

    for ext, codec in [("m1v", "mpeg1video"), ("m2v", "mpeg2video"), ("mp2", "mp2")]:
        src = "element18." + ext
        if ext == "mp2":
            ff(*tone, "-c:a", codec, src)
        else:
            ff(*picture, "-c:v", codec, "-bf", "2", "-f", codec, src)
        stream = src + ".mpg"
        exercise(src, stream)
        assert exercise(stream, stream + "." + ext) == Path(src).read_bytes()
        decode = audio if ext == "mp2" else video
        assert decode(stream) == decode(src)
    exercise("source18.y4m", "encoded18.mpg")
    assert len(video("encoded18.mpg")) == len(frames)
    truncate("element18.mp2", "mpg")
    print(
        "MPEG pack timestamps, picture reordering, MP2 and exact elementary stream recovery OK"
    )

    def times(path):
        packets = json.loads(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_entries",
                    "packet=codec_type,pts,dts,size",
                    "-of",
                    "json",
                    path,
                ],
                timeout=15,
            )
        )["packets"]
        base = min(int(p["dts"]) for p in packets)
        return {
            kind: [
                (int(p["pts"]) - base, int(p["dts"]) - base, int(p["size"]))
                for p in packets
                if p["codec_type"] == kind
            ]
            for kind in ("video", "audio")
        }

    ff(
        *picture,
        "-itsoffset",
        "0.137",
        *tone,
        "-c:v",
        "mpeg2video",
        "-bf",
        "2",
        "-c:a",
        "mp2",
        "-b:a",
        "192k",
        "timed18.ts"
    )
    exercise("timed18.ts", "mux18.mpg")
    assert video("mux18.mpg") == video("timed18.ts")
    assert audio("mux18.mpg") == audio("timed18.ts")
    timeline = times("timed18.ts")
    assert timeline["audio"][0][0] > timeline["video"][0][0]
    assert any(p != d for p, d, _ in timeline["video"])
    assert times("mux18.mpg") == timeline
    for ext in ("m2v", "mp2"):
        assert exercise("timed18.ts", "original18." + ext) == exercise(
            "mux18.mpg", "recovered18." + ext
        )
    ff(*picture, "-c:v", "mpeg2video", "-bf", "2", "silent18.ts")
    exercise("silent18.ts", "silent18.mpg")
    assert times("silent18.mpg") == times("silent18.ts")
    assert video("silent18.mpg") == video("silent18.ts")
    truncate("timed18.ts", "mpg")
    ff("-i", "timed18.ts", "-c:v", "copy", "-c:a", "aac", "wrong-audio18.ts")
    reject("wrong-audio18.ts", "mpg")
    print(
        "MPEG TS to PS interleaving, A/V offset, B-frame timestamps and exact payloads OK"
    )

    ff(*picture, *tone, "-c:v", "wmv2", "-c:a", "wmav2", "windows18.wmv")
    exercise("windows18.wmv", "windows18.mkv")
    assert video("windows18.mkv") == video("windows18.wmv")
    assert audio("windows18.mkv") == audio("windows18.wmv")
    for codec, ext in [("pcm_s16le", "wav"), ("libmp3lame", "mp3")]:
        src = ext + "18.wmv"
        ff(*tone, "-c:a", codec, "-f", "asf", src)
        exercise(src, "windows18." + ext)
        assert audio("windows18." + ext) == audio(src)
    truncate("windows18.wmv", "mkv")
    reject("windows18.wmv", "mp3")
    print(
        "ASF fragmented fixed-size packets, WMV2/WMA2 Matroska remux and audio extraction OK"
    )
