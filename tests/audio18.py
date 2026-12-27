"""Validate Ogg Vorbis and Apple Lossless with independent sample decoders."""

from array import array
from pathlib import Path
import math
import struct


def check(exercise, convert, ff):
    def samples(name, bits=16):
        return ff("-i", name, "-f", f"s{bits}le", "-")

    def reject(name, ext):
        target = "denied-audio18." + ext
        convert(name, target, 5)
        assert not Path(target).exists()

    def close(ref, output, limit):
        a, b = array("h", ref), array("h", output)
        assert len(a) == len(b), (len(a), len(b))
        error = sum(abs(x - y) for x, y in zip(a, b)) / len(a)
        assert error < limit, error

    def create(name, codec, extra=()):
        ff(
            "-f",
            "s16le",
            "-ar",
            "44100",
            "-ac",
            "2",
            "-i",
            "music18.raw",
            "-c:a",
            codec,
            *extra,
            name,
        )

    pcm = b"".join(
        struct.pack(
            "<hh", int(12000 * math.sin(i * 0.049)), int(8000 * math.sin(i * 0.13))
        )
        for i in range(44100)
    )
    Path("music18.raw").write_bytes(pcm)
    for ext, codec in [
        ("wav", "pcm_s16le"),
        ("aiff", "pcm_s16be"),
        ("au", "pcm_s16be"),
        ("flac", "flac"),
    ]:
        name = "samples18." + ext
        create(name, codec)
        exercise(name, name + ".alac")
        assert samples(name + ".alac") == pcm
        exercise(name, name + ".ogg")
        close(pcm, samples(name + ".ogg"), 300)
    create("external18.m4a", "alac")
    exercise("external18.m4a", "external18.alac")
    exercise("external18.alac", "copy18.m4a")
    assert samples("copy18.m4a") == pcm
    # Real-world Apple Lossless commonly uses an .m4a extension.
    for ext in ("wav", "au", "aiff", "flac", "mp3", "aac", "opus"):
        name = "m4a-direct18." + ext
        convert("external18.m4a", name)
        result = samples(name)
        if ext in ("wav", "au", "aiff", "flac"):
            assert result == pcm
        else:
            assert 165000 < len(result) < 205000, (name, len(result))
    create("external18.ogg", "libvorbis")
    vorbis = samples("external18.ogg")
    for ext in ["wav", "aiff", "au", "flac"]:
        exercise("external18.alac", "alac18." + ext)
        assert samples("alac18." + ext) == pcm
        exercise("external18.ogg", "ogg18." + ext)
        decoded = samples("ogg18." + ext)
        # FFmpeg may discard the first overlap from the final reported
        # length on short single-page files. Compare all shared samples.
        assert len(decoded) == len(pcm)
        assert len(decoded) - 4096 <= len(vorbis) <= len(decoded)
        close(vorbis, decoded[: len(vorbis)], 2)
    exercise("external18.ogg", "from-ogg18.alac")
    assert samples("from-ogg18.alac") == samples("ogg18.wav")
    exercise("external18.alac", "from-alac18.ogg")
    close(pcm, samples("from-alac18.ogg"), 300)

    # An odd number of 24-bit samples requires a pad in RIFF and AIFF.
    wide = b"".join(
        ((i * 156811 + 123) % 16777216).to_bytes(3, "little") for i in range(8193)
    )
    Path("wide18.pcm").write_bytes(wide)
    ff(
        "-f",
        "s24le",
        "-ar",
        "48000",
        "-ac",
        "1",
        "-i",
        "wide18.pcm",
        "-c:a",
        "pcm_s24le",
        "wide18.wav",
    )
    convert("wide18.wav", "wide18.alac")
    assert samples("wide18.alac", 24) == wide
    for ext in ["wav", "flac", "au", "aiff"]:
        name = "lossless18." + ext
        convert("wide18.alac", name)
        assert samples(name, 24) == wide
        convert(name, name + ".alac")
        assert samples(name + ".alac", 24) == wide
    print(
        "Ogg Vorbis sample fidelity, ALAC exact 16/24-bit PCM, M4A and odd-length padding OK"
    )

    for ext, codec in [
        ("aac", "aac"),
        ("mp3", "libmp3lame"),
        ("opus", "libopus"),
        ("m4a", "aac"),
    ]:
        src = "encoded18." + ext
        create(src, codec)
        for other in ["ogg", "alac"]:
            dst = src + "." + other
            exercise(src, dst)
            assert abs(len(samples(dst)) - len(samples(src))) <= 4096
            if ext == "m4a" and other == "alac":
                continue
            name = other + "-other18." + ext
            exercise("external18." + other, name)
            decoded = samples(name)
            assert 165000 < len(decoded) < 205000, (name, len(decoded))
    print("MP3, AAC, M4A and Opus audio interchange with Vorbis and ALAC OK")

    for ext in ("ogg", "alac"):
        raw = Path("external18." + ext).read_bytes()
        path = "damaged18." + ext
        Path(path).write_bytes(raw[:-11])
        reject(path, "wav")
    crc = bytearray(Path("external18.ogg").read_bytes())
    crc[-9] ^= 1
    Path("crc18.ogg").write_bytes(crc)
    reject("crc18.ogg", "alac")
    path = "offset18.alac"
    data = bytearray(Path("external18.alac").read_bytes())
    start = data.index(b"stco") + 12
    data[start : start + 4] = b"\x00" * 4
    Path(path).write_bytes(data)
    reject(path, "ogg")
    # Ordinary AAC in M4A continues through the indexed streaming path.
    convert("encoded18.m4a", "ordinary18.wav")
    assert abs(len(samples("ordinary18.wav")) - len(pcm)) <= 4096
    Path("damaged18.m4a").write_bytes(Path("external18.m4a").read_bytes()[:-8])
    reject("damaged18.m4a", "wav")
    print("Ogg CRC, ALAC packet bounds, truncation and partial output rejection OK")
