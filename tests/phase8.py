"""Independent codec and ebook fixtures for alpha.8."""

import subprocess
from pathlib import Path
from array import array
from mpeg import correlation, audio_info


def modern(exercise, convert, ff):
    def raw(p):
        return ff("-i", p, "-fps_mode", "passthrough", "-f", "rawvideo", "-")

    def compare(a, b, lossy=False):
        left, right = raw(a), raw(b)
        assert len(left) == len(right) > 0, (a, b, len(left), len(right))
        if lossy:
            err = sum(abs(x - y) for x, y in zip(left, right)) / len(left)
            assert err < 12, (a, b, err)
        else:
            assert left == right, (a, b, max(abs(x - y) for x, y in zip(left, right)))

    ff("-f", "lavfi", "-i", "testsrc2=s=96x64:r=25:d=0.4", "modern.y4m")
    for ext in ["webm", "ivf", "hevc"]:
        out = "modern." + ext
        exercise("modern.y4m", out)
        compare("modern.y4m", out, True)
        exercise(out, out + ".y4m")
        compare(out, out + ".y4m")
    ff("-f", "lavfi", "-i", "testsrc2=s=128x96:r=30000/1001:d=0.501", "fractional.y4m")
    for ext in ["hevc", "ivf", "webm"]:
        out = "fractional." + ext
        exercise("fractional.y4m", out)
        assert b" F30000:1001 " in exercise(out, out + ".y4m").split(b"\n", 1)[0]
        compare(out, out + ".y4m")
    for codec in ["libvpx", "libvpx-vp9"]:
        src = codec + ".webm"
        ff("-i", "modern.y4m", "-c:v", codec, "-threads", "1", src)
        exercise(src, src + ".ivf")
        exercise(src + ".ivf", src + ".ivf.webm")
        for p in [src, src + ".ivf", src + ".ivf.webm"]:
            compare(src, p)
            exercise(p, p + ".y4m")
            compare(p, p + ".y4m")
    ff(
        "-i",
        "modern.y4m",
        "-c:v",
        "libx265",
        "-x265-params",
        "log-level=error:pools=none",
        "external.h265",
    )
    convert("external.h265", "external.y4m")
    compare("external.h265", "external.y4m")
    ff(
        "-f",
        "lavfi",
        "-i",
        "anoisesrc=d=0.4:r=48000:seed=3:a=0.12",
        "-c:a",
        "libopus",
        "sound.opus",
    )
    ff("-i", "libvpx-vp9.webm", "-i", "sound.opus", "-c", "copy", "sound.webm")
    exercise("sound.webm", "extracted.opus")

    def pcm(p):
        return array("h", ff("-i", p, "-map", "0:a", "-f", "s16le", "-"))

    ref = pcm("sound.opus")
    assert pcm("extracted.opus") == ref
    for source in ["sound.opus", "sound.webm"]:
        for ext in ["wav", "flac", "au", "aiff", "mp3", "m4a", "aac"]:
            dest = source + "." + ext
            exercise(source, dest)
            result = pcm(dest)
            if ext == "aac":
                result = result[1024 : 1024 + len(ref)]
            if ext == "m4a":
                # FFmpeg emits the entire last AAC block on some builds. Verify
                # the edit list and a native decode before trimming the comparison.
                assert audio_info(dest)["duration_ts"] == len(ref)
                convert(dest, dest + ".wav")
                assert len(pcm(dest + ".wav")) == len(ref)
                result = result[: len(ref)]
            assert len(result) == len(ref), (source, ext, len(result), len(ref))
            assert correlation(ref, result) > (
                0.75 if ext in ["mp3", "m4a", "aac"] else 0.99
            ), (dest, correlation(ref, result))
    for ext in ["ivf", "y4m"]:
        convert("sound.webm", "no." + ext, 5)
    for ext in ["opus", "webm", "ivf", "hevc"]:
        Path("broken." + ext).write_bytes(b"broken")
        dst = "reject." + ("wav" if ext == "opus" else "y4m")
        convert("broken." + ext, dst, 5)
        assert not Path(dst).exists()
    print("VP8/VP9, WebM, IVF, Opus and H.265 interop OK")


def books(exercise, convert):
    import json
    import zipfile
    from xml.etree import ElementTree as ET
    from docx import Document

    text = "Résumé & notes\n東京 <test> 🦊\n"
    Path("notes.txt").write_text(text)
    raw = exercise("notes.txt", "notes.epub")
    assert (
        raw[:4] == b"PK\x03\x04" and raw[28:30] == b"\0\0" and raw[30:38] == b"mimetype"
    )
    with zipfile.ZipFile("notes.epub") as book:
        assert book.infolist()[0].compress_type == zipfile.ZIP_STORED
        assert book.read("mimetype") == b"application/epub+zip"
        assert book.testzip() is None
        opf = (
            ET.fromstring(book.read("META-INF/container.xml"))
            .find(".//{*}rootfile")
            .attrib["full-path"]
        )
        pkg = ET.fromstring(book.read(opf))
        item = pkg.find(".//{*}itemref").attrib["idref"]
        href = pkg.find(f".//{{*}}item[@id='{item}']").attrib["href"]
        doc = ET.fromstring(book.read("EPUB/" + href))
        assert [e.text for e in doc.findall(".//{*}p")] == text.splitlines()
    assert exercise("notes.epub", "notes-back.txt").decode() == text

    def create(name, target="part%202.xhtml", encrypted=False):
        with zipfile.ZipFile(name, "w") as z:
            z.writestr("mimetype", b"application/epub+zip")
            z.writestr(
                "META-INF/container.xml",
                '<container><rootfiles><rootfile full-path="OEBPS/content.opf"/></rootfiles></container>',
            )
            z.writestr(
                "OEBPS/content.opf",
                f"""<package><manifest>
               <item id="a" media-type="application/xhtml+xml" href="part1.xhtml"/>
               <item id="b" media-type="application/xhtml+xml" href="{target}"/>
               <item id="c" media-type="application/xhtml+xml" href="skip.xhtml"/>
               </manifest><spine><itemref idref="b"/><itemref idref="c" linear="no"/><itemref idref="a"/></spine></package>""",
            )
            z.writestr(
                "OEBPS/part1.xhtml",
                "<html><head><title>skip</title></head><body><p>Last.</p></body></html>",
            )
            z.writestr(
                "OEBPS/part 2.xhtml",
                '<!DOCTYPE html><html><body><h1>First</h1><p>one <b>two</b> &amp; 三</p><script>skip</script><p hidden="">secret</p></body></html>',
            )
            if encrypted:
                z.writestr("META-INF/encryption.xml", "<encryption/>")

    create("reader.epub")
    assert (
        exercise("reader.epub", "reader.txt").decode() == "First\none two & 三\nLast.\n"
    )
    assert exercise("reader.epub", "reader.md").startswith(b"# First\n\n")
    rows = json.loads(exercise("reader.epub", "reader.json"))
    assert rows == [
        json.loads(x) for x in exercise("reader.epub", "reader.jsonl").splitlines()
    ]
    assert [r["chapter"] for r in rows] == [1, 2] and rows[1]["text"] == "Last.\n"
    exercise("reader.epub", "reader.docx")
    assert [p.text for p in Document("reader.docx").paragraphs] == [
        "First",
        "one two & 三",
        "Last.",
    ]
    for target in ["https://example.org", "../outside", "absent", "part1.xhtml"]:
        create("wrong.epub", target)
        convert("wrong.epub", "wrong.txt", 5)
        assert not Path("wrong.txt").exists()
    create("wrong.epub", encrypted=True)
    convert("wrong.epub", "wrong.txt", 5)
    print(
        "EPUB 3 packaging, text, Markdown, Word, ordered chapter data and rejected links OK"
    )


def large_media(call, decoded_hash):
    # An AAC edit list ends between packet boundaries. Compare exact packet
    # bytes after rewrapping, and the presentation length after PCM decoding.
    import wave

    def ff(*args):
        return subprocess.check_output(
            ["ffmpeg", "-nostdin", "-v", "error", *args], timeout=120
        )

    call("long.wav", "native-long.m4a")
    assert audio_info("native-long.m4a")["duration_ts"] == 17280624
    call("native-long.m4a", "native-long.wav")
    with wave.open("native-long.wav", "rb") as w:
        assert w.getnframes() == 17280624
    ff("-i", "long.wav", "-c:a", "aac", "long.m4a")
    ff("-i", "long.m4a", "-c:a", "copy", "long.aac")
    call("long.m4a", "copy.aac")
    assert Path("copy.aac").read_bytes() == Path("long.aac").read_bytes()
    call("long.aac", "copy.m4a")
    assert (
        ff("-i", "copy.m4a", "-c:a", "copy", "-f", "adts", "-")
        == Path("long.aac").read_bytes()
    )
    call("long.m4a", "aac-long.wav")
    with wave.open("aac-long.wav", "rb") as w:
        assert (w.getnchannels(), w.getframerate(), w.getnframes()) == (
            2,
            48000,
            17280624,
        )
    assert Path("aac-long.wav").stat().st_size > 67108864
    call("long.aac", "raw.flac")
    call("copy.m4a", "raw.wav")
    assert decoded_hash("raw.flac") == decoded_hash("raw.wav")
    call("long.aac", "partial.m4a", code=3, limited=True)
    assert not Path("partial.m4a").exists()
    Path("cut.aac").write_bytes(Path("long.aac").read_bytes()[:-3])
    call("cut.aac", "cut.wav", code=5)
    assert not Path("cut.wav").exists()
    # Exercise real payloads over the old 64 MiB limit without sparse filler.
    ff(
        "-f",
        "lavfi",
        "-i",
        "nullsrc=s=640x480:r=25:d=7,noise=alls=100:allf=t+u:all_seed=35",
        "large.y4m",
    )
    assert Path("large.y4m").stat().st_size > 67108864
    call("large.y4m", "large-ffv1.mkv")

    def digest(p):
        return ff(
            "-i",
            p,
            "-map",
            "0:v",
            "-fps_mode",
            "passthrough",
            "-f",
            "hash",
            "-hash",
            "sha256",
            "-",
        )

    assert digest("large-ffv1.mkv") == digest("large.y4m")
    assert call("large-ffv1.mkv", "back-ffv1.y4m")["bytes"] > 67108864
    assert digest("back-ffv1.y4m") == digest("large.y4m")
    call("large-ffv1.mkv", "partial.y4m", code=3, limited=True)
    assert not Path("partial.y4m").exists()
    ff(
        "-i",
        "large.y4m",
        "-i",
        "long.m4a",
        "-t",
        "7",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-qp",
        "0",
        "-c:a",
        "copy",
        "over.mp4",
    )
    assert Path("over.mp4").stat().st_size > 67108864
    # Exercise both large reverse paths, including an output write failure.
    for ext in ["mp4", "mov"]:
        src = f"video-only.{ext}"
        dest = src + ".y4m"
        ff("-i", "over.mp4", "-an", "-c:v", "copy", src)
        assert Path(src).stat().st_size > 67108864
        assert call(src, dest)["bytes"] > 67108864
        assert digest(dest) == digest("large.y4m")
        call(src, "partial.y4m", code=3, limited=True)
        assert not Path("partial.y4m").exists()
    print("Large MP4 and MOV reverse decoding and partial-write cleanup OK")
    call("over.mp4", "over.mkv")
    assert digest("over.mkv") == digest("over.mp4")
    assert Path("over.mkv").stat().st_size > 67108864
    assert call("over.mkv", "restored.mp4")["bytes"] > 67108864
    assert digest("restored.mp4") == digest("over.mp4")
    call("over.mkv", "partial.mp4", code=3, limited=True)
    assert not Path("partial.mp4").exists()
    ff("-i", "over.mp4", "-c", "copy", "large11.mov")
    assert Path("large11.mov").stat().st_size > 67108864
    assert call("large11.mov", "mov11.mp4")["bytes"] > 67108864
    assert digest("mov11.mp4") == digest("large11.mov")
    for src, target in [
        ("large11.mov", "partial.mp4"),
        ("over.mkv", "partial.m4a"),
        ("over.mkv", "partial.wav"),
        ("over.mkv", "partial.mp3"),
    ]:
        call(src, target, code=3, limited=True)
        assert not Path(target).exists()
    call("over.mp4", "over.m4a")
    call("over.mkv", "extracted11.m4a")
    call("over.mkv", "extracted11.wav")
    call("over.mkv", "extracted11.mp3")
    call("over.mp4", "reference11.wav")
    assert Path("extracted11.wav").read_bytes() == Path("reference11.wav").read_bytes()
    call("reference11.wav", "reference11.mp3")
    assert Path("extracted11.mp3").read_bytes() == Path("reference11.mp3").read_bytes()
    print(
        "Large MOV and MKV streaming, MP3 window boundaries and failed-write cleanup OK"
    )
    for stream in ["v", "a"]:

        def packet_hash(p):
            return ff(
                "-i",
                p,
                "-map",
                "0:" + stream,
                "-c",
                "copy",
                "-f",
                "hash",
                "-hash",
                "sha256",
                "-",
            )

        assert packet_hash("over.mkv") == packet_hash("over.mp4")
        assert packet_hash("restored.mp4") == packet_hash("over.mp4")
        assert packet_hash("mov11.mp4") == packet_hash("large11.mov")
        if stream == "a":
            assert packet_hash("over.m4a") == packet_hash("over.mp4")
            assert packet_hash("extracted11.m4a") == packet_hash("over.mp4")
    call("over.mp4", "partial.mkv", code=3, limited=True)
    assert not Path("partial.mkv").exists()
    print(
        "Streaming AAC/M4A, Y4M and H.264/AAC over 64 MiB, packet and frame hashes OK"
    )
