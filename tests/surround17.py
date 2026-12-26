"""WAVE_FORMAT_EXTENSIBLE in native AC-3 and E-AC-3 conversion."""

import math
import struct
from array import array
from pathlib import Path


PCM_GUID = bytes.fromhex("0100000000001000800000aa00389b71")


def fixture(mask, bits, rate, count):
    # A separate sinusoid in each speaker, including a low tone in the LFE.
    tones = [(60 if k == 3 else 230 + 127 * k) for k in range(12) if mask & (1 << k)]
    channels = len(tones)
    block = channels * (bits // 8)
    raw = bytearray()
    for i in range(count):
        for freq in tones:
            sample = round(6500 * math.sin(2 * math.pi * freq * i / rate))
            raw.extend(
                (sample << (bits - 16)).to_bytes(bits // 8, "little", signed=True)
            )
    return (
        struct.pack(
            "<4sI8sIHHIIHHHHI",
            b"RIFF",
            60 + len(raw) + len(raw) % 2,
            b"WAVEfmt ",
            40,
            65534,
            channels,
            rate,
            rate * block,
            block,
            bits,
            22,
            bits,
            mask,
        )
        + PCM_GUID
        + struct.pack("<4sI", b"data", len(raw))
        + raw
        + bytes(len(raw) % 2)
    )


def check(exercise, convert, ff):
    def pcm(name):
        return array("h", ff("-i", name, "-f", "s16le", "-"))

    def verify_wave(src, name, rate, mask):
        wave = exercise(src, name)
        channels = mask.bit_count()
        assert wave[:4] == b"RIFF" and struct.unpack_from("<I", wave, 4)[0] + 8 == len(
            wave
        )
        assert wave[8:16] == b"WAVEfmt "
        assert struct.unpack_from("<IHHIIHHHHI", wave, 16) == (
            40,
            65534,
            channels,
            rate,
            rate * channels * 2,
            channels * 2,
            16,
            22,
            16,
            mask,
        )
        assert wave[44:60] == PCM_GUID and wave[60:64] == b"data"
        assert struct.unpack_from("<I", wave, 64)[0] == len(wave) - 68
        samples = array("h", wave[68:])
        reference = pcm(src)
        assert len(reference) == len(samples) > 0
        assert max(abs(a - b) for a, b in zip(reference, samples)) <= 4, src
        assert samples == pcm(name)
        return samples

    for mask, bits, rate in [
        (0x7, 16, 48000),
        (0xB, 16, 48000),
        (0x107, 24, 44100),
        (0x37, 16, 32000),
        (0x60F, 24, 48000),
        (0x3F, 16, 48000),
    ]:
        base = f"speakers17-{mask:x}"
        channels = mask.bit_count()
        src = base + ".wav"
        current = base + ".ac3"
        Path(src).write_bytes(fixture(mask, bits, rate, 9217))
        exercise(src, current)
        # AC-3 uses a common surround pair for both rear and side inputs.
        expected_mask = (mask - 0x30 + 0x600) if mask & 0x30 else mask
        decoded = verify_wave(current, base + "-pcm.wav", rate, expected_mask)
        original = pcm(src)
        shift = 256 * channels
        assert len(decoded) >= len(original) + shift
        for i in range(channels):
            # Exclude filter transients and check each channel independently.
            # The encoder low-pass filters LFE, so compare relative signal energy.
            a = original[channels * 1024 + i : channels * 8192 : channels]
            b = decoded[
                shift + channels * 1024 + i : shift + channels * 8192 : channels
            ]
            error = sum((x - y) ** 2 for x, y in zip(a, b)) / sum(x * x for x in a)
            assert error < 0.05, (mask, i, error)
    ff("-i", "speakers17-60f.wav", "-c:a", "eac3", "-b:a", "448k", "enhanced17.eac3")
    verify_wave("enhanced17.eac3", "enhanced17.wav", 48000, 0x60F)

    # Neither channel count nor sample rate changes at this boundary.
    Path("changed17.ac3").write_bytes(
        Path("speakers17-7.ac3").read_bytes() + Path("speakers17-b.ac3").read_bytes()
    )
    convert("changed17.ac3", "mixed17.wav", 5)
    assert not Path("mixed17.wav").exists()
    for src in ["speakers17-60f.wav", "speakers17-60f.ac3", "enhanced17.eac3"]:
        for ext in ["mp2", "aiff", "opus", "flac", "mp3", "aac", "au", "m4a"]:
            target = "refuse17-surround." + ext
            convert(src, target, 5)
            assert not Path(target).exists()
    convert("enhanced17.eac3", "refuse17-surround.ac3", 5)
    assert not Path("refuse17-surround.ac3").exists()

    # Unknown mask, wrong population, unsupported assignments, wrong codec,
    # seven speakers and a partial interleaved frame must leave no output.
    valid = fixture(0x7, 16, 48000, 200)
    bad = [valid[:40] + struct.pack("<I", mask) + valid[44:] for mask in [0, 3, 0x13]]
    bad.append(valid[:20] + b"\x01\x00" + valid[22:])
    bad.append(fixture(0x70F, 16, 48000, 200))
    bad.append(
        valid[:4]
        + struct.pack("<I", len(valid) - 10)
        + valid[8:64]
        + struct.pack("<I", len(valid) - 70)
        + valid[68:-2]
    )
    for content in bad:
        Path("invalid17-surround.wav").write_bytes(content)
        convert("invalid17-surround.wav", "refuse17-surround.ac3", 5)
        assert not Path("refuse17-surround.ac3").exists()
    print(
        "Explicit 3–6 channel WAV masks, AC-3/E-AC-3 speaker order, FFmpeg and layout rejection OK"
    )
