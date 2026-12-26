"""Check complete member contents with independent archive readers."""

import gzip
import io
import lzma
import os
import shutil
import sysconfig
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

    def check(ext, data, expected=files):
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
        assert result == expected, (ext, list(result))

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
    # Exercise actual package metadata, data descriptors and Deflate
    # streams. Debian and some other Python builds omit ensurepip wheels.
    bundled = Path(sysconfig.get_path("stdlib")) / "ensurepip" / "_bundled"
    wheel = next(bundled.glob("pip-*.whl"), None)
    if wheel is not None:
        with zipfile.ZipFile(wheel) as z:
            expected = {
                i.filename: None if i.is_dir() else z.read(i) for i in z.infolist()
            }
        Path("wheel.zip").write_bytes(wheel.read_bytes())
        check("tar", exercise("wheel.zip", "wheel.tar"), expected)
        check("zip", exercise("wheel.tar", "wheel-back.zip"), expected)
        print(f"{wheel.name}: {len(expected)} wheel members matched across ZIP/TAR/ZIP")
    else:
        print("Skipping pip wheel round trip: Python has no bundled pip wheel")

    # Build a synthetic repository without a checkout, user configuration,
    # hooks or a remote. Git archives include a global PAX header in TAR,
    # an archive comment in ZIP and, for this long name, a local PAX path.
    long_name = "guide-" + "a" * 112 + ".txt"
    body = "Examples, 東京\n".encode() * 1024
    if shutil.which("git"):

        def git(*args, data=b""):
            return subprocess.check_output(
                ["git", *args],
                input=data,
                timeout=20,
                env={
                    "PATH": os.environ["PATH"],
                    "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_CONFIG_GLOBAL": os.devnull,
                    "GIT_AUTHOR_NAME": "Test",
                    "GIT_AUTHOR_EMAIL": "test@example.invalid",
                    "GIT_COMMITTER_NAME": "Test",
                    "GIT_COMMITTER_EMAIL": "test@example.invalid",
                    "GIT_AUTHOR_DATE": "2024-01-01T00:00:00Z",
                    "GIT_COMMITTER_DATE": "2024-01-01T00:00:00Z",
                },
            )

        git("init", "--quiet", "--bare", "--template=", "archive-repo")
        repo = "--git-dir=archive-repo"
        blob = git(repo, "hash-object", "-w", "--stdin", data=body).decode().strip()
        entry = f"100644 blob {blob}\t{long_name}\n".encode()
        tree = git(repo, "mktree", data=entry).decode().strip()
        commit = git(repo, "commit-tree", tree, "-m", "fixture").decode().strip()
        expected = {"docs/": None, "docs/" + long_name: body}
        for src, dst in [("tar", "zip"), ("zip", "tar")]:
            data = git(repo, "archive", "--format=" + src, "--prefix=docs/", commit)
            Path("git." + src).write_bytes(data)
            check(dst, exercise("git." + src, "git-back." + dst), expected)
        # Corrupt the record length prefix, preserving the TAR header checksum.
        data = bytearray(Path("git.tar").read_bytes())
        assert data[156] == ord("g") and b"comment=" in data[512:1024]
        data[512] = ord("x")
        Path("damaged.tar").write_bytes(data)
        convert("damaged.tar", "damaged.zip", 5)
        assert not Path("damaged.zip").exists()
        print("Git TAR/ZIP archives with PAX metadata and long filenames OK")
    else:
        print("Skipping git archive fixtures: git unavailable")

    if shutil.which("tar"):
        folder = Path("native-archive")
        folder.mkdir()
        (folder / long_name).write_bytes(body)
        subprocess.run(
            ["tar", "-cf", "native.tar", "-C", str(folder), "."],
            check=True,
            timeout=20,
            env={**os.environ, "COPYFILE_DISABLE": "1"},
        )
        check("zip", exercise("native.tar", "native.zip"), {long_name: body})
        print("System TAR with explicit root directory and long member name OK")

    # Some systems emit a directory bit but omit the trailing slash.
    # Also include an explicit root, a streamed ZIP64 file and a bad CRC.
    class Stream(io.BytesIO):
        def seek(self, *args):
            raise io.UnsupportedOperation

    stream = Stream()
    with zipfile.ZipFile(stream, "w") as z:
        z.writestr("./", b"")
        for folder, creator, attributes in [
            ("posix", 3, 0o40755 << 16),
            ("dos", 0, 0x10),
        ]:
            entry = zipfile.ZipInfo("./" + folder)
            entry.create_system = creator
            entry.external_attr = attributes
            z.writestr(entry, b"")
            with z.open("./" + folder + "/guide", "w", force_zip64=True) as f:
                f.write(body)
    Path("streamed.zip").write_bytes(stream.getvalue())
    check(
        "tar",
        exercise("streamed.zip", "streamed.tar"),
        {"posix/": None, "posix/guide": body, "dos/": None, "dos/guide": body},
    )
    corrupted = bytearray(stream.getvalue())
    corrupted[corrupted.index(body)] ^= 1
    Path("bad-crc.zip").write_bytes(corrupted)
    convert("bad-crc.zip", "bad-crc.tar", 5)
    assert not Path("bad-crc.tar").exists()
    for mode in ["root", "conflict", "payload"]:
        with zipfile.ZipFile("bad-dir.zip", "w") as z:
            if mode == "root":
                z.writestr("./", b"")
            item = zipfile.ZipInfo("." if mode == "root" else "dir")
            item.external_attr = (0o100644 << 16 if mode == "conflict" else 0) | 0x10
            z.writestr(item, b"data" if mode == "payload" else b"")
        convert("bad-dir.zip", "bad-dir.tar", 5)
        assert not Path("bad-dir.tar").exists()
    print("Streamed ZIP64 member, root handling, directory bits and bad CRC checks OK")
