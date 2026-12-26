"""Read native mesh outputs independently, and inspect rendered SVG pixels."""

import json
import os
import struct
import subprocess
from html import escape
from pathlib import Path

from PIL import Image


def check(exe, exercise):
    def reject(source, data, target):
        Path(source).write_bytes(data)
        result = subprocess.run(
            [exe, source, target],
            capture_output=True,
            timeout=30,
            env={**os.environ, "PATH": "/nonexistent"},
        )
        assert result.returncode == 5, (source, result.stdout, result.stderr)
        assert json.loads(result.stdout)["status"] == "invalid_or_unsupported_input"
        assert not Path(target).exists()

    xyz = [(0, 0, -0.5), (1.25, 0, -0.5), (1.25, 1, -0.5), (0, 1, -0.5)]
    expected = [xyz[:3], [xyz[0], xyz[2], xyz[3]]]
    verts = "".join(f"v {x}\t{y} {z}\n" for x, y, z in xyz)
    Path("panel14.obj").write_text(
        "# geometry only\nmtllib absent.mtl\no frame\n"
        + verts
        + "vn 0 0 1\nvt 0 1\nf -4/1/1 -3/1/1 -2/1/1 -1/1/1 # quad\n"
    )
    Path("panel14.off").write_text(
        "OFF\n# two triangles\n4 2 0\n" + verts.replace("v ", "") + "3 0 1 2\n3 0 2 3\n"
    )
    solid = bytearray(b"solid binary".ljust(80, b"\0") + struct.pack("<I", 2))
    for tri in expected:
        solid.extend(struct.pack("<12fH", 0, 0, 1, *sum(tri, ()), 0))
    Path("panel14.stl").write_bytes(solid)
    for src in ["obj", "off", "stl"]:
        for dst in ["obj", "off", "stl"]:
            if src == dst:
                continue
            result = exercise(f"panel14.{src}", f"converted14-{src}.{dst}")
            if dst == "stl":
                assert result[80:] == solid[80:]
                continue
            rows = [line.split() for line in result.decode().splitlines()]
            if dst == "off":
                assert rows[0] == ["OFF"]
                count, faces, _ = map(int, rows[1])
                assert faces == 2 and count + 4 == len(rows)
                points = [tuple(map(float, row)) for row in rows[2:-2]]
                assert all(row[0] == "3" for row in rows[-2:])
                base = 0
            else:
                assert all(row[0] == "v" for row in rows[:-2])
                points = [tuple(map(float, row[1:])) for row in rows[:-2]]
                assert all(row[0] == "f" for row in rows[-2:])
                base = 1
            assert [
                [points[int(index) - base] for index in row[1:]] for row in rows[-2:]
            ] == expected

    ascii_stl = b"""solid test
    facet normal 0 0 0
    outer loop
    vertex 0 0 -5e-1
    vertex 1.25 0 -0.5
    vertex 1.25 1 -0.5
    endloop
    endfacet
    endsolid test
    """
    Path("single14.stl").write_bytes(ascii_stl)
    assert exercise("single14.stl", "single14.obj").endswith(b"f 1 2 3\n")
    for bad in [
        "f 1 2 5",
        "f 1 2 -5",
        "f 0 1 2",
        "f 1 1 2",
        "f 1 3 2 4",
        "f 1//1 2 3",
        "v nan 0 1\nf 1 2 5",
        "v 1e99 0 0\nf 1 2 5",
        "l 1 2",
    ]:
        reject("bad14.obj", (verts + bad).encode(), "mesh14-reject.stl")
    reject("bad14.off", b"OFF 3 1 0\n0 0 0\n0 1 0\n1 0 0\n3 0 1 4", "mesh14-reject.obj")
    for data in [
        solid[:-1],
        solid[:96] + struct.pack("<f", float("inf")) + solid[100:],
        ascii_stl.split(b"endfacet")[0],
    ]:
        reject("bad14.stl", data, "mesh14-reject.obj")
    print(
        "OBJ, OFF, and ASCII/binary STL geometry, winding, normals and invalid meshes OK"
    )

    Path("style14.svg").write_text(
        """<svg width="90" height="32">
          <rect width="90" height="32" fill="#ff00ff" class="bg"/>
          <g transform="translate(10,4)" font-size="16px" text-anchor="middle">
            <text x="34" y="20" id="title" class="bg">Hi &amp; A</text>
          </g>
          <rect x="80" width="10" height="4" class="bg" style="fill:#ff0000"/>
          <style>.bg {fill:#001122} text {fill:#ff00ff} #title {fill:#ffff00}</style>
        </svg>"""
    )
    exercise("style14.svg", "style14.png")
    im = Image.open("style14.png").convert("RGB")
    bg, ink = (0, 17, 34), (255, 255, 0)
    assert im.getpixel((0, 0)) == bg
    assert im.getpixel((86, 2)) == (255, 0, 0)
    # 6 ASCII glyphs × 12px advance, centered at x=44, baseline y=24.
    assert [im.getpixel((x, 10)) for x in range(8, 18, 2)] == [ink, bg, bg, bg, ink]
    assert all(im.getpixel((x, 17)) == ink for x in range(8, 18))
    assert im.getpixel((70, 10)) == ink
    assert im.getpixel((70, 24)) == bg
    letters = escape("".join(chr(i) for i in range(33, 127)))
    Path("ascii14.svg").write_text(
        f'<svg width="1128" height="18"><text y="14">{letters}</text></svg>'
    )
    exercise("ascii14.svg", "ascii14.png")
    with Image.open("ascii14.png") as labels:
        alpha = labels.convert("RGBA").getchannel("A")
        for index in range(94):
            assert alpha.crop((index * 12, 0, (index + 1) * 12, 18)).getbbox()
    for markup in [
        '<text x="2" y="18">字</text>',
        '<text y="18"><textPath>X</textPath></text>',
        "<style>g rect {fill:red}</style>",
        '<style>.x {filter:url(#blur)}</style><rect class="x"/>',
        '<text x="1 2" y="18">AB</text>',
    ]:
        reject(
            "bad-label14.svg",
            ('<svg width="32" height="32">' + markup + "</svg>").encode(),
            "svg14-reject.png",
        )
    print(
        "SVG embedded CSS, inline priority, text anchors, transforms and rejection OK"
    )
