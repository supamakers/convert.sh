"""Independent audio, packet-copy and rejection checks for MPEG sources and targets."""

import json
import math
import subprocess
from array import array
from pathlib import Path


def audio_info(path):
    rows = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "stream=codec_type,codec_name,channels,sample_rate,duration_ts",
                "-of",
                "json",
                path,
            ],
            timeout=20,
        )
    )["streams"]
    assert len(rows) == 1 and rows[0]["codec_type"] == "audio", rows
    return rows[0]


def correlation(a, b):
    return sum(x * y for x, y in zip(a, b)) / math.sqrt(
        sum(x * x for x in a) * sum(y * y for y in b)
    )


def mpeg(exercise, convert, ff):
    def samples(path):
        return array("h", ff("-i", path, "-map", "0:a:0", "-f", "s16le", "-"))

    def packets(path):
        return ff("-i", path, "-map", "0:a:0", "-c:a", "copy", "-f", "adts", "-")

    # A deterministic noise burst, exactly 15 AAC frames. Generate the MP4 with a video track.
    ff(
        "-f",
        "lavfi",
        "-i",
        "anoisesrc=d=0.32:r=48000:seed=47:a=0.12",
        "-ac",
        "2",
        "signal.wav",
    )
    ff("-i", "signal.wav", "-c:a", "libmp3lame", "-q:a", "3", "signal.mp3")
    ff("-i", "signal.wav", "-c:a", "aac", "signal.m4a")
    ff("-i", "signal.m4a", "-c:a", "copy", "signal.aac")
    ff(
        "-f",
        "lavfi",
        "-i",
        "testsrc2=s=96x64:r=25:d=0.32",
        "-i",
        "signal.m4a",
        "-c:a",
        "copy",
        "-c:v",
        "mpeg4",
        "signal.mp4",
    )
    for ext, codec in [("aiff", "pcm_s24be"), ("au", "pcm_s16be"), ("flac", "flac")]:
        ff("-i", "signal.wav", "-c:a", codec, "signal." + ext)

    pcm = ("wav", "flac", "aiff", "au")
    for src in ("mp3", "aac", "m4a", "mp4", *pcm):
        source = "signal." + src
        reference = samples(source)
        if src != "mp3":
            out = f"native-{src}.mp3"
            exercise(source, out)
            meta = audio_info(out)
            assert (meta["codec_name"], meta["sample_rate"], meta["channels"]) == (
                "mp3",
                "48000",
                2,
            )
            result = samples(out)
            assert len(result) == len(reference), (src, len(result), len(reference))
            assert correlation(reference, result) > 0.85, (
                src,
                correlation(reference, result),
            )
        if src not in pcm:
            for dst in pcm:
                out = f"decoded-{src}.{dst}"
                exercise(source, out)
                result = samples(out)
                assert len(result) == len(reference), (
                    src,
                    dst,
                    len(result),
                    len(reference),
                )
                assert max(abs(x - y) for x, y in zip(result, reference)) <= 2, (
                    src,
                    dst,
                )
                info = audio_info(out)
                assert info["channels"] == 2 and info["sample_rate"] == "48000"
        for dst in ("aac", "m4a"):
            if src == dst:
                continue
            out = f"audio-{src}.{dst}"
            exercise(source, out)
            info = audio_info(out)
            assert (
                info["codec_name"] == "aac"
                and info["channels"] == 2
                and info["sample_rate"] == "48000"
            )
            if src in ("aac", "mp4", "m4a"):
                assert packets(out) == packets(source)
                if dst == "m4a":
                    assert samples(out) == reference
            else:
                result = samples(out)
                # ADTS cannot describe the initial encoder delay. M4A has an edit list.
                if dst == "aac":
                    result = result[2048:]
                assert len(result) == len(reference), (
                    src,
                    dst,
                    len(result),
                    len(reference),
                )
                assert correlation(reference, result) > 0.8, (src, dst)

    # Mono with a partial last frame tests MP3 encoder delay/padding and M4A trimming.
    ff("-f", "lavfi", "-i", "anoisesrc=d=0.417:r=44100:seed=7:a=0.09", "mono.wav")
    ff("-i", "mono.wav", "-c:a", "libmp3lame", "-b:a", "96k", "mono.mp3")
    exercise("mono.mp3", "mono-back.wav")
    assert len(samples("mono-back.wav")) == len(samples("mono.wav"))
    exercise("mono.wav", "mono.m4a")
    exercise("mono.m4a", "mono-m4a.wav")
    assert abs(len(samples("mono-m4a.wav")) - len(samples("mono.wav"))) <= 1
    assert audio_info("mono-m4a.wav")["channels"] == 1

    ff("-i", "signal.mp4", "-an", "-c:v", "copy", "silent.mp4")
    ff(
        "-i",
        "signal.mp4",
        "-map",
        "0:v",
        "-map",
        "0:a",
        "-map",
        "0:a",
        "-c",
        "copy",
        "two.mp4",
    )
    ff("-i", "signal.wav", "-c:a", "alac", "lossless.m4a")
    convert("lossless.m4a", "from-lossless.wav")
    assert ff("-i", "from-lossless.wav", "-f", "s16le", "-") == ff("-i", "signal.wav", "-f", "s16le", "-")
    for ext in ("mp3", "aac", "mp4", "m4a"):
        Path("short." + ext).write_bytes(Path("signal." + ext).read_bytes()[:-17])
    for path in (
        "silent.mp4",
        "two.mp4",
        "short.mp3",
        "short.aac",
        "short.mp4",
        "short.m4a",
    ):
        convert(path, "refused-mpeg.wav", 5)
        assert not Path("refused-mpeg.wav").exists()
    for rate in [32000, 44100]:
        source = f"tone-{rate}.wav"
        ff(
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=932:sample_rate={rate}:duration=0.417",
            source,
        )
        exercise(source, source + ".mp3")
        result = samples(source + ".mp3")
        assert (
            len(result) == len(samples(source))
            and correlation(samples(source), result) > 0.999
        )
        exercise(source + ".mp3", source + "-back.wav")
        assert len(samples(source + "-back.wav")) == len(result)
    ff(
        "-f",
        "lavfi",
        "-i",
        "aevalsrc=0.15*sin(932*2*PI*t)|0.12*sin(3210*2*PI*t):s=48000:d=0.273",
        "channels.wav",
    )
    exercise("channels.wav", "channels.mp3")
    before = samples("channels.wav")
    after = samples("channels.mp3")
    assert len(after) == len(before)
    for c in range(2):
        assert correlation(before[c::2], after[c::2]) > 0.999
    # Force multiple 32-frame analysis windows at a fractional byte rate.
    # The FLAC path runs the encoder over one complete in-memory buffer.
    ff(
        "-f",
        "lavfi",
        "-i",
        "anoisesrc=d=2.219:r=44100:seed=74:a=0.12",
        "-c:a",
        "pcm_s24le",
        "window.wav",
    )
    for ext in ["aiff", "au", "flac"]:
        exercise("window.wav", "window." + ext)
    reference = exercise("window.flac", "window-flac.mp3")
    for ext in ["wav", "au", "aiff"]:
        assert exercise("window." + ext, "window-" + ext + ".mp3") == reference
    assert len(samples("window-wav.mp3")) == len(samples("window.wav"))
    convert("a24x2.wav", "refused.mp3", 5)
    assert not Path("refused.mp3").exists()
    print(
        "37 MPEG audio directions, AAC packet preservation, trimmed PCM, lossy quality and invalid tracks OK"
    )


def remux(exercise, convert, ff):
    def timeline(path, stream):
        rows = json.loads(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-select_streams",
                    stream,
                    "-show_packets",
                    "-show_data_hash",
                    "sha256",
                    "-show_entries",
                    "packet=pts_time,data_hash",
                    "-of",
                    "json",
                    path,
                ],
                timeout=20,
            )
        )["packets"]
        return rows

    ff(
        "-f",
        "lavfi",
        "-i",
        "testsrc2=s=128x96:r=30000/1001:d=1.001",
        "-f",
        "lavfi",
        "-i",
        "anoisesrc=d=1.001:r=48000:seed=47:a=0.12",
        "-c:a",
        "aac",
        "-c:v",
        "libx264",
        "-bf",
        "2",
        "-g",
        "12",
        "-movflags",
        "+faststart",
        "av.mp4",
    )
    exercise("av.mp4", "av.mkv")
    for stream in ["v:0", "a:0"]:
        old = timeline("av.mp4", stream)
        new = timeline("av.mkv", stream)
        assert old and len(old) == len(new)
        for x, y in zip(old, new):
            assert x["data_hash"] == y["data_hash"]
            assert abs(float(x["pts_time"]) - float(y["pts_time"])) <= 0.001001, (x, y)

    def video(path):
        # Do not let FFmpeg synthesize a duplicate frame for the negative AAC priming PTS.
        return ff(
            "-i", path, "-map", "0:v", "-fps_mode", "passthrough", "-f", "rawvideo", "-"
        )

    assert video("av.mp4") == video("av.mkv")

    def audio(path):
        # Align the decoded streams to the movie interval, excluding codec priming.
        return ff("-i", path, "-map", "0:a", "-f", "s16le", "-")

    original = audio("av.mp4")
    remuxed = audio("av.mkv")
    samples = 48048 * 2
    assert (
        remuxed[:samples] == original[:samples]
        or remuxed[2048 : 2048 + samples] == original[:samples]
    )
    ff("-i", "av.mp4", "-an", "-c:v", "copy", "video-only.mp4")
    exercise("video-only.mp4", "video-only.y4m")
    assert video("video-only.y4m") == video("video-only.mp4")
    convert("av.mp4", "no-loss.y4m", 5)
    assert not Path("no-loss.y4m").exists()
    exercise("video-only.mp4", "video-only.mkv")
    assert video("video-only.mkv") == video("av.mp4")
    ff(
        "-i",
        "av.mp4",
        "-map",
        "0:v",
        "-map",
        "0:a",
        "-map",
        "0:a",
        "-c",
        "copy",
        "two-audio.mp4",
    )
    for src in ["signal.mp4", "two-audio.mp4", "short.mp4"]:
        convert(src, "no-copy.mkv", 5)
        assert not Path("no-copy.mkv").exists()
    print(
        "H.264 + AAC copy, B-frame order, packet hashes, decoded frames and millisecond A/V timing OK"
    )

    # Compare the native round trip and independently muxed camera-style MOV/MKV.
    ff("-i", "av.mp4", "-c", "copy", "camera.mov")
    ff("-i", "av.mp4", "-c", "copy", "third-party.mkv")
    ff(
        "-i",
        "av.mp4",
        "-c:v",
        "ffv1",
        "-level",
        "3",
        "-slices",
        "4",
        "-c:a",
        "copy",
        "lossless-av.mkv",
    )
    for source, out in [
        ("av.mkv", "restored.mp4"),
        ("camera.mov", "camera.mp4"),
        ("camera.mov", "camera.mkv"),
        ("third-party.mkv", "from-external.mp4"),
        ("lossless-av.mkv", "transcoded.mp4"),
    ]:
        exercise(source, out)
        assert video(source) == video(out), (source, out)
        for stream in ["a:0", "v:0"]:
            before = timeline(source, stream)
            after = timeline(out, stream)
            assert len(before) == len(after) > 0
            for a, b in zip(before, after):
                if source != "lossless-av.mkv" or stream == "a:0":
                    assert a["data_hash"] == b["data_hash"], (source, stream)
                assert abs(float(a["pts_time"]) - float(b["pts_time"])) <= 0.001001, (
                    source,
                    stream,
                    a,
                    b,
                )
    assert audio("restored.mp4") == original
    for source in ["av.mkv", "camera.mov"]:
        for ext in ["wav", "aiff", "au", "flac", "mp3", "aac", "m4a"]:
            out = f"{source}-audio.{ext}"
            exercise(source, out)
            if ext in ("aac", "m4a"):
                assert ff("-i", out, "-c:a", "copy", "-f", "adts", "-") == ff(
                    "-i", "av.mp4", "-map", "0:a", "-c:a", "copy", "-f", "adts", "-"
                )
            else:
                decoded = array("h", audio(out))
                assert len(decoded) == 48048, (source, ext, len(decoded))
                assert correlation(decoded, array("h", original[:samples])) > 0.85
        convert(source, "discard.y4m", 5)
        assert not Path("discard.y4m").exists()
    ff("-i", "video-only.mp4", "-c", "copy", "silent.mov")
    for source in ["silent.mov", "video-only.mkv"]:
        exercise(source, source + ".y4m")
        assert video(source) == video(source + ".y4m")
        convert(source, "absent.m4a", 5)
    ff("-i", "two-audio.mp4", "-map", "0", "-c", "copy", "two-audio.mkv")
    for source in ["two-audio.mkv", "extra.mkv", "broken.mkv"]:
        convert(source, "rejected.mp4", 5)
        assert not Path("rejected.mp4").exists()
    print(
        "MOV and MKV extraction, AVC round trip, FFV1 transcoding with AAC and timeline checks OK"
    )
