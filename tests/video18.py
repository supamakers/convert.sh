"""Interoperability and timestamp checks for MOV, WebM and VFR export."""

import io
import json
from pathlib import Path
import subprocess
import zipfile

from PIL import Image


def probe(path, *flags):
    return json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", *flags, "-of", "json", path], timeout=30))


def stamps(path):
    tracks = probe(path, "-select_streams", "v:0", "-show_packets",
                   "-show_entries", "packet=pts_time")["packets"]
    return sorted(round(float(p["pts_time"]) * 1000) for p in tracks)


def check(exe, exercise, convert, ff):
    def pixels(path):
        return ff("-i", path, "-map", "0:v", "-fps_mode", "passthrough",
                  "-pix_fmt", "yuv420p", "-f", "rawvideo", "-")

    def audio(path):
        return ff("-i", path, "-map", "0:a", "-c", "copy", "-f", "data", "-")

    ff("-f", "lavfi", "-i", "testsrc2=size=96x64:rate=25:duration=0.48", "view18.y4m")
    ff("-i", "view18.y4m", "-f", "lavfi", "-i", "sine=r=48000:d=0.48",
       "-c:v", "libx264", "-bf", "2", "-c:a", "aac", "view18.mp4")
    for dst in ("m1v", "m2v", "hevc", "webm", "ivf"):
        convert("view18.y4m", "view18." + dst)
    for dst in ("aac", "m4a", "ts", "mkv"):
        convert("view18.mp4", "view18." + dst)
    frames = [Image.new("RGB", (96, 64), c) for c in ["red", "blue", "lime"]]
    for ext in ("apng", "gif", "webp"):
        frames[0].save("view18." + ext, save_all=True, append_images=frames[1:],
                       duration=[40, 80, 120], lossless=True, loop=1)
    for ext in ("mp4", "mkv", "ts", "hevc", "webm", "ivf", "aac", "m4a",
                "y4m", "m1v", "m2v", "gif", "webp", "apng"):
        name = "view18-" + ext + ".mov"
        data = exercise("view18." + ext, name)
        assert data[4:12] == b"ftypqt  " and b"mhlr" in data
        assert probe(name, "-show_format")["format"]["tags"]["major_brand"] == "qt  "
        if ext not in ("aac", "m4a"):
            decoded = pixels(name)
            assert len(decoded) == 96*64*3//2*(6 if ext in ("gif","apng","webp") else 12)
            if ext in ("mp4", "ts", "mkv", "hevc"):
                assert decoded == pixels("view18." + ext)
        if ext in ("mp4", "ts", "mkv", "aac", "m4a"):
            assert b"wave" in data and audio(name) == audio("view18.mp4"), name
    convert("view18-mp4.mov", "again18.mp4")
    assert pixels("again18.mp4") == pixels("view18.mp4")
    assert audio("again18.mp4") == audio("view18.mp4")
    for src in ("view18.mp4", "view18-mp4.mov"):
        path = src + ".webm"
        exercise(src, path)
        assert stamps(path) == stamps(src)
        assert len(pixels(path)) == len(pixels(src))
        assert {s["codec_name"] for s in probe(path, "-show_streams")["streams"]} == {"vp8","opus"}
        assert len(ff("-i", path, "-map", "0:a", "-f", "s16le", "-")) == 23040*2
    # Vary each interval independently and exercise the reorder buffer.
    ff("-i", "view18.y4m", "-vf", "select='eq(n,0)+eq(n,1)+eq(n,4)+eq(n,6)+eq(n,11)'",
       "-fps_mode", "vfr", "-c:v", "libx264", "-bf", "2", "clock18.mp4")
    pts = stamps("clock18.mp4")
    assert pts == [0, 40, 160, 240, 440], pts
    for dst in ("mov", "mkv", "webm"):
        path = "clock18." + dst
        convert("clock18.mp4", path)
        assert stamps(path) == pts, (path, stamps(path))
    for ext in ("mp4", "mov", "mkv"):
        src = "clock18." + ext
        convert(src, src + ".zip")
        with zipfile.ZipFile(src + ".zip") as z:
            doc = json.loads(z.read("manifest.json"))
            assert doc["fps_num"] == 0
            assert [f["delay_ms"] for f in doc["frames"]] == [40,120,80,200,40], doc
            selected = subprocess.check_output([exe, src, src + ".png", "--frame", "4"])
            assert json.loads(selected)["status"] == "ok"
            assert Path(src + ".png").read_bytes() == z.read(doc["frames"][3]["file"])
        for out in ("apng", "webp", "gif"):
            convert(src, src + "." + out)
            with Image.open(io.BytesIO(Path(src + "." + out).read_bytes())) as im:
                delays = []
                for i in range(im.n_frames):
                    im.seek(i)
                    im.load()
                    delays.append(round(im.info["duration"]))
                assert delays == [40,120,80,200,40], (src,out,delays)
    Path("cut18.mp4").write_bytes(Path("view18.mp4").read_bytes()[:-37])
    for target in ("fail18.mov", "fail18.webm"):
        convert("cut18.mp4", target, 5)
        assert not Path(target).exists()
    print("QuickTime, synchronized WebM, VFR packets, image delays and selection OK")
