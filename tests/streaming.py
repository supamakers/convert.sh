"""Exercise large files in a temporary directory. No fixture is retained."""

import hashlib
import wave
from array import array
import json
import os
import random
import resource
import signal
import struct
import subprocess
import tempfile
from pathlib import Path


def large_wave(path):
    """72 MiB plus a final 24-bit sample, odd padded metadata and a trailing chunk."""
    n = 72 * 1024 * 1024 + 3
    rng = random.Random(29)
    block = bytearray(3 * 32768)
    block[::3] = rng.randbytes(32768)
    block[1::3] = rng.randbytes(32768)
    digest = hashlib.sha256()
    with path.open("wb") as f:
        f.write(b"RIFF" + struct.pack("<I", n + 36 + 12 + 1 + 10) + b"WAVE")
        f.write(b"JUNK\x03\0\0\0abc\0")
        f.write(b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, 44100, 132300, 3, 24))
        f.write(b"data" + struct.pack("<I", n))
        for _ in range(n // len(block)):
            f.write(block)
            digest.update(block)
        final = b"\xff\xff\x80"
        digest.update(final)
        f.write(final + b"\0JUNK\x02\0\0\0xy")
    return digest.hexdigest()


def decoded_hash(path):
    return (
        subprocess.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-xerror",
                "-nostdin",
                "-i",
                path,
                "-c:a",
                "pcm_s24le",
                "-f",
                "hash",
                "-hash",
                "sha256",
                "-",
            ],
            text=True,
            timeout=60,
        )
        .strip()
        .split("=")[1]
    )


def limited_write():
    # Only the converter child gets this limit. Turn the signal into a write error.
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (32768, 32768))


def long_mp3(call):
    # Long, independently encoded VBR audio crosses many scanner and decoder
    # windows. Use nonperiodic samples to detect one-sample skips or repeats.
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "anoisesrc=d=360.013:r=48000:seed=65:a=0.12",
            "-ac",
            "2",
            "-c:a",
            "libmp3lame",
            "-q:a",
            "5",
            "long.mp3",
        ],
        check=True,
    )
    data = Path("long.mp3").read_bytes()
    # A legal ID3v2.4 padding tag larger than the initial probe.
    Path("tagged.mp3").write_bytes(
        b"ID3" + bytes([4, 0, 0, 0, 4, 0, 0]) + bytes(65536) + data
    )
    assert call("tagged.mp3", "long.wav")["bytes"] > 67108864
    with wave.open("long.wav", "rb") as w:
        assert (w.getnchannels(), w.getframerate(), w.getnframes()) == (
            2,
            48000,
            17280624,
        )
        with subprocess.Popen(
            ["ffmpeg", "-v", "error", "-i", "long.mp3", "-f", "s16le", "-"],
            stdout=subprocess.PIPE,
        ) as ref:
            for pos in range(0, w.getnframes(), 65536):
                a = array("h", w.readframes(65536))
                b = array("h", ref.stdout.read(len(a) * 2))
                assert len(a) == len(b)
                assert max(abs(a[i] - b[i]) for i in range(0, len(a), 113)) <= 3, pos
            assert ref.stdout.read() == b""
            assert ref.wait(timeout=10) == 0
    call("long.wav", "streamed.mp3")
    call("streamed.mp3", "roundtrip.wav")
    with wave.open("roundtrip.wav", "rb") as w:
        assert (w.getnchannels(), w.getframerate(), w.getnframes()) == (
            2,
            48000,
            17280624,
        )
    call("long.wav", "partial.mp3", code=3, limited=True)
    assert not Path("partial.mp3").exists()
    call("long.mp3", "long.flac")
    assert decoded_hash("long.wav") == decoded_hash("long.flac")
    call("long.mp3", "failed.au", code=3, limited=True)
    assert not Path("failed.au").exists()
    Path("short.mp3").write_bytes(data[:-8192])
    call("short.mp3", "truncated.wav", code=5)
    assert not Path("truncated.wav").exists()
    with open("cap.mp3", "wb") as f:
        f.truncate(2**31 + 1)
    assert call("plan", "cap.mp3", "cap.wav", code=3)["status"] == "too_large"
    print(
        "Six-minute VBR MP3, ID3, gapless trimming, independent PCM and streaming FLAC OK"
    )


def check(exe):
    def call(*args, code=0, limited=False):
        proc = subprocess.run(
            [exe, *args],
            env=dict(os.environ, PATH="/nonexistent"),
            capture_output=True,
            timeout=90,
            restore_signals=not limited,
            preexec_fn=limited_write if limited else None,
        )
        assert proc.returncode == code, (
            args,
            proc.returncode,
            proc.stderr,
            proc.stdout,
        )
        return json.loads(proc.stdout)

    long_mp3(call)
    import phase8

    phase8.large_media(call, decoded_hash)
    import phase16

    phase16.large_frames(call)

    src = Path("source.wav")
    checksum = large_wave(src)
    assert src.stat().st_size > 67108864
    assert call("plan", src, "large.aiff")["status"] == "planned"
    assert not Path("large.aiff").exists()
    assert call(src, "limited.aiff", code=3, limited=True)["status"] == "io_error"
    assert not Path("limited.aiff").exists()
    for inp, out in [
        (src, "large.aiff"),
        ("large.aiff", "large.au"),
        ("large.au", "large.wav"),
        ("large.aiff", "encoded.flac"),
        ("encoded.flac", "decoded.wav"),
    ]:
        res = call(inp, out)
        assert res["status"] == "ok" and res["bytes"] == Path(out).stat().st_size
        assert decoded_hash(out) == checksum
    assert call(src, "large.aiff", code=4)["status"] == "output_exists"
    assert decoded_hash("large.aiff") == checksum
    with open("cap.au", "wb") as f:
        f.truncate(2**31 + 1)
    assert call("plan", "cap.au", "cap.wav", code=3)["status"] == "too_large"
    assert not Path("cap.wav").exists()
    # Force an independently encoded FLAC beyond the previous input ceiling.
    with open("noise.raw", "wb") as f:
        rng = random.Random(45)
        for _ in range(69):
            f.write(rng.randbytes(1048576))
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "s24le",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-i",
            "noise.raw",
            "noise.flac",
        ],
        check=True,
    )
    assert Path("noise.flac").stat().st_size > 67108864
    call("noise.flac", "noise.au")
    assert decoded_hash("noise.au") == decoded_hash("noise.flac")
    with open("encoded.flac", "r+b") as f:
        f.seek(26)
        f.write(bytes([17]) * 16)
    assert (
        call("encoded.flac", "bad.wav", code=5)["status"]
        == "invalid_or_unsupported_input"
    )
    assert not Path("bad.wav").exists()
    with open("noise.flac", "r+b") as f:
        f.truncate(f.seek(0, 2) - 1)
    call("noise.flac", "bad.aiff", code=5)
    assert not Path("bad.aiff").exists()
    with open("cap.flac", "wb") as f:
        f.truncate(2**31 + 1)
    assert call("plan", "cap.flac", "cap.wav", code=3)["status"] == "too_large"
    print(
        "Streaming PCM24 and FLAC over 64 MiB, decoded hashes, failed-write cleanup and limits OK"
    )


if __name__ == "__main__":
    binary = Path(__file__).resolve().parents[1] / "dist" / "convert.sh"
    with tempfile.TemporaryDirectory() as d:
        os.chdir(d)
        check(binary)
