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
    for ext in ("mp3", "aac", "mp4", "m4a"):
        Path("short." + ext).write_bytes(Path("signal." + ext).read_bytes()[:-17])
    for path in (
        "silent.mp4",
        "two.mp4",
        "lossless.m4a",
        "short.mp3",
        "short.aac",
        "short.mp4",
        "short.m4a",
    ):
        convert(path, "refused-mpeg.wav", 5)
        assert not Path("refused-mpeg.wav").exists()
    convert("signal.wav", "refused.mp3", 2)
    assert not Path("refused.mp3").exists()
    print(
        "30 MPEG directions, AAC packet preservation, trimmed PCM, lossy quality and invalid tracks OK"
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
