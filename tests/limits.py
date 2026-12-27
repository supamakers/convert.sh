"""Verify all size gates using sparse files. Planning does not decode their contents."""

import json
import os
from pathlib import Path
import subprocess
import tempfile


def streaming_pairs():
    groups = [
        ("wav aiff au flac", "wav aiff au flac"),
        ("mp3", "wav aiff au flac"),
        ("wav aiff au", "mp3 aac m4a mp2 ac3"),
        ("aac m4a", "aac m4a wav aiff au flac mp3"),
        ("mp4 mov mkv", "aac m4a wav aiff au flac mp3"),
        ("mov", "mp4"),
        ("mp4 mkv", "mov"),
        ("mp4 mov", "mkv y4m hevc webm"),
        ("mkv", "y4m mp4 hevc"),
        ("y4m", "mkv"),
        ("mp4 mov mkv y4m", "png jpeg webp apng gif zip"),
    ]
    return {
        (src, dst)
        for sources, targets in groups
        for src in sources.split()
        for dst in targets.split()
        if src != dst
    }


def verify(exe, folder):
    catalog = json.loads(subprocess.check_output([exe, "formats"]))
    plan = set()
    source = folder / "test.bin"

    def check(src, dst, permitted):
        dest = folder / ("output." + dst)
        result = subprocess.run(
            [exe, "plan", source, dest],
            capture_output=True,
            timeout=20,
            env=dict(os.environ, PATH="/nonexistent"),
        )
        actual = result.returncode, json.loads(result.stdout)["status"]
        expected = (0, "planned") if permitted else (3, "too_large")
        assert actual == expected, (src, dst, result.stdout, result.stderr)
        assert not dest.exists()

    expected = streaming_pairs()
    for size in (2**31, 2**31 + 1):
        with source.open("wb") as f:
            f.truncate(size)
        for item in catalog["routes"]:
            src = item["source"]
            source = source.rename(folder / ("input." + src))
            for dst in item["targets"]:
                if size == 2**31:
                    check(src, dst, (src, dst) in expected)
                    plan.add((src, dst))
                elif (src, dst) in expected:
                    check(src, dst, False)
    assert expected <= plan
    assert len(plan) == catalog["pairs"]
    print(
        f"{len(plan)} routes checked at 2 GiB, {len(expected)} streaming routes accept the limit and reject larger inputs"
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        verify(Path(__file__).resolve().parents[1] / "dist" / "convert.sh", Path(temp))
