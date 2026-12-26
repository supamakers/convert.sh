"""Compare both generations of MPEG program streams against FFmpeg demuxing."""

from pathlib import Path


def packets(raw):
    pos = 0
    while pos < len(raw):
        assert raw[pos : pos + 3] == b"\x00\x00\x01"
        kind = raw[pos + 3]
        if kind == 0xBA:
            size = 12 if raw[pos + 4] & 0xF0 == 0x20 else 14 + (raw[pos + 13] & 7)
        elif kind == 0xB9:
            size = 4
        else:
            size = 6 + int.from_bytes(raw[pos + 4 : pos + 6], "big")
        yield pos, kind, size
        pos += size
    assert pos == len(raw)


def check(exercise, convert, ff):
    def reject(raw, ext):
        Path("bad-program17.mpg").write_bytes(raw)
        output = f"denied-program17.{ext}"
        convert("bad-program17.mpg", output, 5)
        assert not Path(output).exists()

    for muxer, codec, ext, alias in [
        ("mpeg", "mpeg1video", "m1v", "mpeg"),
        ("vob", "mpeg2video", "m2v", "vob"),
    ]:
        source = f"program17-{muxer}.mpg"
        ff(
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=160x112:rate=25:duration=1",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=48000:duration=1",
            "-c:v",
            codec,
            "-c:a",
            "mp2",
            "-b:a",
            "192k",
            "-f",
            muxer,
            source,
        )
        raw = Path(source).read_bytes()
        info = list(packets(raw))
        assert info[0][1] == 0xBA
        assert any(k == 0xBB for _, k, _ in info)
        alternate = f"alias17.{alias}"
        Path(alternate).write_bytes(raw)
        for dst, stream, fmt in [(ext, "0:v:0", codec), ("mp2", "0:a:0", "mp2")]:
            expected = ff("-i", source, "-map", stream, "-c", "copy", "-f", fmt, "-")
            assert exercise(source, f"program17-{muxer}.{dst}") == expected
            path = f"via-{alias}17.{dst}"
            convert(alternate, path)
            assert Path(path).read_bytes() == expected
            reject(raw[:-1], dst)
            reject(raw + b"\x00\x00\x01\xb9extra", dst)
            reject(raw[:6], dst)
            damaged = bytearray(raw)
            damaged[4] = 0
            reject(damaged, dst)
            # A second ID of the requested kind is ambiguous. Do not splice it.
            ids = [at for at, k, _ in info if k == (0xC0 if dst == "mp2" else 0xE0)]
            assert len(ids) > 1
            ambiguous = bytearray(raw)
            ambiguous[ids[1] + 3] += 1
            reject(ambiguous, dst)
        reject(raw, "m2v" if ext == "m1v" else "m1v")
        pos = next(at for at, k, _ in info if k == 0xE0)
        malformed = bytearray(raw)
        malformed[pos + 4 : pos + 6] = b"\xff\xff"
        reject(malformed, ext)
        malformed = bytearray(raw)
        if muxer == "vob":
            malformed[pos + 8] = 0  # Timestamp present but no room for it.
        else:
            malformed[pos + 6] = 0  # Invalid MPEG-1 PES timestamp prefix.
        reject(malformed, ext)
        header = raw.index(b"\x00\x00\x01\xb3")
        invalid_video = bytearray(raw)
        invalid_video[header + 4 : header + 7] = b"\x00\x00\x00"
        reject(invalid_video, ext)
        audio_pos = next(at for at, k, _ in info if k == 0xC0)
        # Remove the last byte of an audio packet while preserving packet framing.
        size = int.from_bytes(raw[audio_pos + 4 : audio_pos + 6], "big")
        short = bytearray(raw)
        del short[audio_pos + size + 5]
        short[audio_pos + 4 : audio_pos + 6] = (size - 1).to_bytes(2, "big")
        reject(short, "mp2")
        if muxer == "vob":
            # A private AC-3 track is neither an MPEG Layer II track nor a
            # reason to drop a separate, extractable video stream.
            private = "private17.mpg"
            ff("-i", source, "-c:v", "copy", "-c:a", "ac3", "-f", "vob", private)
            assert exercise(private, "private17.m2v") == ff(
                "-i", private, "-map", "0:v:0", "-c", "copy", "-f", codec, "-"
            )
            reject(Path(private).read_bytes(), "mp2")
            wrong_layer = bytearray(raw)
            first = audio_pos + 9 + raw[audio_pos + 8]
            wrong_layer[first + 1] = (wrong_layer[first + 1] & 0xF9) | 2
            reject(wrong_layer, "mp2")
    print(
        "MPEG-1/2 program streams and VOB PES demuxing match FFmpeg, bad packets rejected"
    )
