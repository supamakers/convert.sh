"""Probe and independently decode packet copies and elementary video."""

from pathlib import Path


def check(exercise, convert, ff):
    def video(path):
        return ff("-i", path, "-map", "0:v:0", "-fps_mode", "passthrough",
                  "-pix_fmt", "yuv420p", "-f", "rawvideo", "-")

    def sound(path):
        return ff("-i", path, "-map", "0:a:0", "-f", "s16le", "-")

    def reject(path, dst="mp4"):
        target = "refused17." + dst
        convert(path, target, 5)
        assert not Path(target).exists()

    ff("-f", "lavfi", "-i", "testsrc2=size=96x64:rate=25:duration=0.48", "tv17.y4m")
    for ext in ("m1v", "m2v"):
        name = "vision17." + ext
        exercise("tv17.y4m", name)
        decoded, source = video(name), video("tv17.y4m")
        assert len(decoded) == len(source)
        assert sum(abs(a-b) for a, b in zip(decoded, source)) / len(source) < 9

    ff("-i", "tv17.y4m", "-f", "lavfi", "-i", "sine=r=48000:d=0.48",
       "-c:v", "libx264", "-bf", "2", "-c:a", "aac", "tv17.mp4")
    ff("-i", "tv17.mp4", "-c", "copy", "tv17.mov")
    ff("-i", "tv17.mp4", "-c", "copy", "external17.ts")
    for ext in ("mp4", "mov"):
        name = "tv17-" + ext + ".ts"
        data = exercise("tv17." + ext, name)
        assert len(data) % 188 == 0 and set(data[::188]) == {71}
        assert video(name) == video("tv17.mp4")
        assert sound(name) == sound("external17.ts")
    for src in ("external17.ts", "tv17-mp4.ts"):
        out = src + ".mp4"
        exercise(src, out)
        assert video(src) == video(out)
        assert sound(out)[:16000] == sound("tv17.mp4")[:16000]
        exercise(src, src + ".h264")
        assert video(src + ".h264") == video(src)

    for kind in ("aac", "m4a", "ac3", "eac3", "mp2"):
        src = "tone17." + kind
        ff("-f", "lavfi", "-i", "sine=r=48000:d=0.4", src)
        name = src + ".ts"
        exercise(src, name)
        extracted = exercise(name, name + "." + kind)
        if kind != "m4a":
            assert Path(src).read_bytes() == extracted
        assert sound(name + "." + kind) == sound(name)

    convert("tv17.y4m", "high17.hevc")
    convert("high17.hevc", "high17.mp4")
    convert("high17.mp4", "high17.ts")
    exercise("high17.ts", "raw17.hevc")
    assert video("raw17.hevc") == video("high17.hevc")
    reject("high17.ts")
    ff("-i", "tv17.y4m", "-c:v", "mpeg2video", "legacy17.ts")
    exercise("legacy17.ts", "raw17.m2v")
    assert video("raw17.m2v") == video("legacy17.ts")
    reject("legacy17.ts", "h264")

    raw = Path("external17.ts").read_bytes()
    Path("padded17.m2ts").write_bytes(
        b"".join(bytes(4) + raw[i:i+188] for i in range(0, len(raw), 188))
    )
    convert("padded17.m2ts", "copy17.avc")
    assert video("copy17.avc") == video("tv17.mp4")
    for damaged in (raw[:-1], bytes(len(raw)), raw[:188*5] + raw[188*6:]):
        Path("bad17.ts").write_bytes(damaged)
        reject("bad17.ts")

    # Shift only the second AAC presentation stamp, retaining all continuity
    # counters and marker bits. A simple concatenation would conceal this gap.
    shifted = bytearray(Path("tv17-mp4.ts").read_bytes())
    starts = []
    for at in range(0, len(shifted), 188):
        if shifted[at + 1] & 64:
            pos = at + 4
            if shifted[at + 3] & 32:
                pos += shifted[pos] + 1
            if shifted[pos:pos+4] == b"\0\0\1\xc0":
                starts.append(pos)
    shifted[starts[1] + 12] ^= 16
    Path("gap17.ts").write_bytes(shifted)
    reject("gap17.ts")
    print("MPEG elementary encoders and 16 transport stream routes OK")
