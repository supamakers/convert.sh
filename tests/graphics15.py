"""Check PLY scalar layouts, GLB accessors and SVG glyph/style support."""

import json
import os
import struct
import subprocess
from pathlib import Path

from PIL import Image


def check(exe, exercise):
    def reject(name, data, target):
        Path(name).write_bytes(data)
        result = subprocess.run(
            [exe, name, target],
            capture_output=True,
            timeout=30,
            env={**os.environ, "PATH": "/nonexistent"},
        )
        assert result.returncode == 5, (name, data, result.stdout, result.stderr)
        assert json.loads(result.stdout)["status"] == "invalid_or_unsupported_input"
        assert not Path(target).exists()

    verts = [(-2, 0, -0.5), (1, 0, -0.5), (1, 1.25, -0.5), (-2, 1.25, -0.5)]
    tris = [(0, 1, 2), (0, 2, 3)]
    geometry = [[verts[i] for i in tri] for tri in tris]

    def read_ply(data):
        header, payload = data.split(b"end_header\n", 1)
        rows = header.decode("ascii").splitlines()
        assert rows[:2] == ["ply", "format binary_little_endian 1.0"]
        assert rows[3:6] == ["property float x", "property float y", "property float z"]
        assert rows[6:] == ["element face 2", "property list uchar int vertex_indices"]
        nv = int(rows[2].split()[-1])
        assert len(payload) == nv * 12 + 26
        points = list(struct.iter_unpack("<3f", payload[: 12 * nv]))
        faces = list(struct.iter_unpack("<B3i", payload[12 * nv :]))
        assert all(f[0] == 3 and all(0 <= i < nv for i in f[1:]) for f in faces)
        assert [[points[i] for i in f[1:]] for f in faces] == geometry

    def read_glb(data):
        magic, version, size, n, kind = struct.unpack_from("<4sIII4s", data)
        assert (magic, version, size, kind) == (b"glTF", 2, len(data), b"JSON")
        assert n % 4 == 0
        doc = json.loads(data[20 : 20 + n])
        length, tag = struct.unpack_from("<I4s", data, 20 + n)
        payload = data[28 + n :]
        assert length == len(payload) and tag == b"BIN\0" and length % 4 == 0
        assert doc["asset"]["version"] == "2.0" and doc["buffers"] == [
            {"byteLength": length}
        ]
        node = doc["scenes"][doc["scene"]]["nodes"][0]
        primitive = doc["meshes"][doc["nodes"][node]["mesh"]]["primitives"][0]
        assert primitive.get("mode", 4) == 4

        def read(acc_id, fmt, kind, comp, target):
            acc = doc["accessors"][acc_id]
            view = doc["bufferViews"][acc["bufferView"]]
            assert acc["type"] == kind and acc["componentType"] == comp
            assert view["buffer"] == 0 and view["target"] == target
            start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
            end = start + acc["count"] * struct.calcsize(fmt)
            assert (
                start % 4 == 0
                and end <= len(payload)
                and end - start == view["byteLength"]
            )
            return list(struct.iter_unpack(fmt, payload[start:end]))

        pos = primitive["attributes"]["POSITION"]
        points = read(pos, "<fff", "VEC3", 5126, 34962)
        indices = [
            i for (i,) in read(primitive["indices"], "<I", "SCALAR", 5125, 34963)
        ]
        assert doc["accessors"][pos]["min"] == [min(axis) for axis in zip(*points)]
        assert doc["accessors"][pos]["max"] == [max(axis) for axis in zip(*points)]
        assert [points[i] for i in indices] == sum(geometry, [])

    Path("quad15.obj").write_text(
        "".join(f"v {x} {y} {z}\n" for x, y, z in verts) + "f 1 2 3 4\n"
    )
    Path("quad15.off").write_text(
        "OFF\n4 1 0\n" + "".join(f"{x} {y} {z}\n" for x, y, z in verts) + "4 0 1 2 3\n"
    )
    stl = (
        bytes(80)
        + struct.pack("<I", 2)
        + b"".join(struct.pack("<12fH", 0, 0, 1, *sum(tri, ()), 0) for tri in geometry)
    )
    Path("quad15.stl").write_bytes(stl)
    for src in ["obj", "off", "stl"]:
        read_ply(exercise(f"quad15.{src}", f"native15-{src}.ply"))
        read_glb(exercise(f"quad15.{src}", f"native15-{src}.glb"))
    read_glb(exercise("native15-obj.ply", "native15-ply.glb"))

    def example(fmt):
        head = f"""ply
format {fmt} 1.0
comment input with color, reordered coordinates, and signed fields
element vertex 4
property uchar red
property double z
property short x
property float32 y
element face 1
property char quality
property list uint8 ushort vertex_index
property uint region
end_header
""".replace(
            "\n", "\r\n"
        ).encode()
        if fmt == "ascii":
            return (
                head
                + "".join(f"10 {z} {x} {y}\n" for x, y, z in verts).encode()
                + b"-5 4 0 1 2 3 42\n"
            )
        endian = "<" if fmt == "binary_little_endian" else ">"
        return (
            head
            + b"".join(struct.pack(endian + "Bdhf", 10, z, x, y) for x, y, z in verts)
            + struct.pack(endian + "bB4HI", -5, 4, 0, 1, 2, 3, 42)
        )

    for suffix, fmt in enumerate(
        ["ascii", "binary_little_endian", "binary_big_endian"]
    ):
        src = f"typed15-{suffix}.ply"
        Path(src).write_bytes(example(fmt))
        assert exercise(src, src + ".stl")[80:] == stl[80:]
        for dst in ["obj", "off"]:
            name = src + "." + dst
            exercise(src, name)
            read_ply(exercise(name, name + ".ply"))
    ascii_ply = example("ascii")
    binary = example("binary_little_endian")
    for bad in [
        binary[:-1],
        binary + b"\0",
        ascii_ply + b"extra\n",
        binary.replace(b"4\r\nproperty uchar", b"9999999\r\nproperty uchar"),
        binary.replace(b"double z", b"double x"),
        binary.replace(b"uint8 ushort", b"uint8 float"),
        binary.replace(b"vertex_index", b"colors"),
        ascii_ply.replace(b"10 -0.5", b"256 -0.5"),
        ascii_ply.replace(b"10 -0.5", b"10 nan"),
        ascii_ply.replace(b"-5 4 0", b"-5 255 0"),
        ascii_ply.replace(b"3 42", b"4 42"),
        ascii_ply.replace(b"3 42", b"3 42 8"),
    ]:
        reject("bad15.ply", bad, "reject15.glb")
    print(
        "PLY little/big-endian and ASCII, indexed GLB bounds, winding and bad meshes OK"
    )

    def render(name, markup, w=150, h=32):
        src = f"label15-{name}.svg"
        Path(src).write_text(f'<svg width="{w}" height="{h}">{markup}</svg>')
        exercise(src, src + ".png")
        with Image.open(src + ".png") as im:
            return im.convert("RGBA").getchannel("A")

    letters = (
        "".join(chr(c) for c in range(192, 256))
        + "Ёё"
        + "".join(chr(c) for c in range(0x410, 0x450))
        + "".join(chr(c) for c in range(0x391, 0x3CF) if c != 0x3A2)
    )
    alpha = render("glyphs", f'<text y="14">{letters}</text>', len(letters) * 12, 16)
    for i, letter in enumerate(letters):
        assert alpha.crop((i * 12, 0, (i + 1) * 12, 16)).getbbox(), letter
    accented = render("accent", '<text y="20" x="75" text-anchor="middle">éΩЯ</text>')
    assert accented.getbbox() == (57, 6, 91, 20)
    assert accented.getpixel((63, 6)) == 255
    base = render("plain", '<text x="10" y="20">HI</text>')
    bold = render(
        "bold",
        '<style>.k {font-weight:700}</style><g class="k"><text x="10" y="20">HI</text></g>',
    )
    spaced = render("space", '<text x="10" y="20" style="letter-spacing:4px">HI</text>')
    italic = render("italic", '<text x="10" y="20" font-style="italic">HI</text>')
    assert sum(bold.getdata()) > sum(base.getdata())
    assert spaced.getbbox()[2] == base.getbbox()[2] + 4
    assert (
        italic.getbbox()[2] > base.getbbox()[2]
        and italic.getbbox()[0] == base.getbbox()[0]
    )
    for attr in ['letter-spacing="-18"', 'font-style="bad"', 'font-weight="abc"']:
        reject(
            "bad15.svg",
            f'<svg width="20" height="20"><text y="12" {attr}>x</text></svg>'.encode(),
            "reject15.png",
        )
    print(
        "SVG precomposed Latin, Greek and Cyrillic labels, spacing, bold and italic OK"
    )
