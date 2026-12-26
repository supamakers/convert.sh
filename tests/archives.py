"""Check complete member contents with independent archive readers."""

import gzip
import io
import lzma
import subprocess
import tarfile
import zipfile
from pathlib import Path


def archives(exercise, convert):
    files = {
        "logs/": None,
        "logs/東京.txt": "Hello 世界\n".encode(),
        "empty": b"",
        "raw": bytes(range(256)) * 50,
    }
    with zipfile.ZipFile("bundle.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data or b"")
    with tarfile.open("bundle.tar", "w") as t:
        for name, data in files.items():
            item = tarfile.TarInfo(name)
            if data is None:
                item.type = tarfile.DIRTYPE
            item.size = len(data or b"")
            t.addfile(item, io.BytesIO(data or b""))
    raw = Path("bundle.tar").read_bytes()

    def zstd(data, *args):
        return subprocess.check_output(["zstd", "-qc", *args], input=data)

    for ext, blob in [
        ("tgz", gzip.compress(raw)),
        ("txz", lzma.compress(raw)),
        ("tzst", zstd(raw)),
    ]:
        Path("bundle." + ext).write_bytes(blob)

    def check(ext, data):
        if ext == "zip":
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                assert z.testzip() is None
                result = {
                    x.filename: None if x.is_dir() else z.read(x) for x in z.infolist()
                }
        else:
            if ext == "tzst":
                data = zstd(data, "-d")
            with tarfile.open(
                fileobj=io.BytesIO(data), mode="r:gz" if ext == "tgz" else "r:"
            ) as t:
                result = {
                    x.name.rstrip("/") + "/" if x.isdir() else x.name: (
                        None if x.isdir() else t.extractfile(x).read()
                    )
                    for x in t
                }
        assert result == files, (ext, list(result))

    targets = ["zip", "tar", "tgz", "tzst"]
    for src in targets + ["txz"]:
        for dst in targets:
            if src != dst:
                check(dst, exercise("bundle." + src, "repacked-" + src + "." + dst))
    convert("bundle.zip", "compound.tar.gz")
    convert("compound.tar.gz", "compound.tar.zst")
    convert("compound.tar.zst", "compound.zip")
    check("zip", Path("compound.zip").read_bytes())
    for names in [
        ["../outside"],
        ["/tmp/escape"],
        ["test", "test/file"],
        ["X", "x"],
        ["x/../y"],
        ["link"],
    ]:
        with zipfile.ZipFile("unsafe.zip", "w") as z:
            for name in names:
                item = zipfile.ZipInfo(name)
                if name == "link":
                    item.external_attr = 0o120777 << 16
                z.writestr(item, b"target")
        convert("unsafe.zip", "reject.tar", 5)
        assert not Path("reject.tar").exists()
    for kind in [tarfile.SYMTYPE, tarfile.LNKTYPE]:
        with tarfile.open("unsafe.tar", "w") as t:
            link = tarfile.TarInfo("link")
            link.type = kind
            link.linkname = "target"
            t.addfile(link)
        convert("unsafe.tar", "reject.zip", 5)
        assert not Path("reject.zip").exists()
    for ext in targets + ["txz"]:
        Path("partial." + ext).write_bytes(Path("bundle." + ext).read_bytes()[:65])
        convert("partial." + ext, "reject." + ("zip" if ext != "zip" else "tar"), 5)
    print(
        "16 archive routes, nested Unicode names, empty members, compound suffixes and path checks OK"
    )
