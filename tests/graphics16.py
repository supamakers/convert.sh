"""Native GLB reading, attribute interchange and styled SVG label checks."""

import copy
import json
import math
import os
import struct
import subprocess
from pathlib import Path

from PIL import Image


def pack_glb(doc, payload):
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    binary = payload + bytes(-len(payload) % 4)
    return (
        struct.pack(
            "<4s4I", b"glTF", 2, 28 + len(text) + len(binary), len(text), 0x4E4F534A
        )
        + text
        + struct.pack("<I4s", len(binary), b"BIN\0")
        + binary
    )


def check(exe, exercise):
    def reject(src, content, dst):
        Path(src).write_bytes(content)
        run = subprocess.run(
            [exe, src, dst],
            capture_output=True,
            timeout=20,
            env={**os.environ, "PATH": "/nonexistent"},
        )
        assert run.returncode == 5, (src, run.stdout, run.stderr)
        assert json.loads(run.stdout)["status"] == "invalid_or_unsupported_input"
        assert not Path(dst).exists()

    def close(a, b):
        assert len(a) == len(b) and all(
            math.isclose(x, y, abs_tol=1e-5) for x, y in zip(a, b)
        ), (a, b)

    # Interleaved positions, normals, normalized UVs and RGBA. The separate
    # index view includes a nonzero byte offset and a two-byte alignment pad.
    q = math.sqrt(0.5)
    raw = b"".join(
        struct.pack("<6f2H4B", x, y, 0, q, 0, q, x * 65535, y * 65535, *color)
        for x, y, color in [
            (0, 0, (255, 0, 0, 255)),
            (1, 0, (0, 255, 0, 255)),
            (0, 1, (0, 0, 255, 255)),
        ]
    ) + struct.pack("<4H", 0, 0, 1, 2)
    doc = {
        "asset": {"version": "2.0"},
        "buffers": [{"byteLength": len(raw)}],
        "bufferViews": [
            {"buffer": 0, "byteLength": 96, "byteStride": 32, "target": 34962},
            {"buffer": 0, "byteOffset": 96, "byteLength": 8, "target": 34963},
        ],
        "accessors": [
            {
                "bufferView": 0,
                "type": "VEC3",
                "componentType": 5126,
                "count": 3,
                "min": [0, 0, 0],
                "max": [1, 1, 0],
            },
            {
                "bufferView": 0,
                "type": "VEC3",
                "componentType": 5126,
                "count": 3,
                "byteOffset": 12,
            },
            {
                "bufferView": 0,
                "type": "VEC2",
                "componentType": 5123,
                "count": 3,
                "byteOffset": 24,
                "normalized": True,
            },
            {
                "bufferView": 0,
                "type": "VEC4",
                "componentType": 5121,
                "count": 3,
                "byteOffset": 28,
                "normalized": True,
            },
            {
                "bufferView": 1,
                "type": "SCALAR",
                "componentType": 5123,
                "count": 3,
                "byteOffset": 2,
            },
        ],
        "materials": [
            {
                "alphaMode": "BLEND",
                "pbrMetallicRoughness": {"baseColorFactor": [0.5, 1, 1, 0.75]},
            }
        ],
        "meshes": [
            {
                "primitives": [
                    {
                        "attributes": {
                            "POSITION": 0,
                            "NORMAL": 1,
                            "TEXCOORD_0": 2,
                            "COLOR_0": 3,
                        },
                        "indices": 4,
                        "material": 0,
                    }
                ]
            }
        ],
        "nodes": [
            {
                "matrix": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 3, 7, 4, 1],
                "children": [1],
            },
            {"mesh": 0, "rotation": [0, 0, q, q], "scale": [-2, 3, 1]},
            {"mesh": 0, "translation": [1, 1, 1]},
        ],
        "scenes": [{"nodes": [2]}, {"nodes": [0]}],
        "scene": 1,
    }
    src = "scene16.glb"
    data = pack_glb(doc, raw)
    Path(src).write_bytes(data)
    points = [(3, 7, 4), (3, 5, 4), (0, 7, 4)]
    ply = exercise(src, "scene16.ply")
    header, body = ply.split(b"end_header\n", 1)
    assert b"element vertex 3\n" in header and b"property float nx" in header
    assert b"property uchar alpha" in header
    colors = [(188, 0, 0, 191), (0, 255, 0, 191), (0, 0, 255, 191)]
    for i in range(3):
        row = struct.unpack_from("<6f4B", body, 28 * i)
        close(row[:3], points[i])
        close(row[3:6], (0, -1 / math.sqrt(5), 2 / math.sqrt(5)))
        assert row[6:] == colors[i]
    assert struct.unpack("<B3i", body[84:]) == (3, 0, 2, 1)

    obj = exercise(src, "scene16.obj").decode().splitlines()
    assert obj[-1] == "f 1/1/1 3/3/3 2/2/2"
    for i, uv in enumerate([(0, 1), (1, 1), (0, 0)]):
        close(list(map(float, obj[i].split()[1:4])), points[i])
        close(list(map(float, obj[i + 3].split()[1:])), uv)
        close(
            list(map(float, obj[i + 6].split()[1:])),
            (0, -1 / math.sqrt(5), 2 / math.sqrt(5)),
        )
    close(list(map(float, obj[0].split()[4:])), (0.73535698, 0, 0))

    off = exercise(src, "scene16.off").decode().splitlines()
    assert off[:2] == ["OFF", "3 1 0"] and off[-1] == "3 0 2 1"
    for i in range(3):
        close(list(map(float, off[2 + i].split())), points[i])
    stl = exercise(src, "scene16.stl")
    assert len(stl) == 134 and struct.unpack_from("<I", stl, 80) == (1,)
    close(
        struct.unpack_from("<12f", stl, 84),
        (0, 0, 1, *points[0], *points[2], *points[1]),
    )

    # Linear GLB color ↔ sRGB PLY/OBJ. Verify the GLB accessor itself as
    # well as the result after decoding our generated uint32 index buffer.
    for kind in ["ply", "obj"]:
        dst = f"colors16-{kind}.glb"
        colored = exercise(f"scene16.{kind}", dst)
        n = struct.unpack_from("<I", colored, 12)[0]
        desc = json.loads(colored[20 : 20 + n])
        col = desc["meshes"][0]["primitives"][0]["attributes"]["COLOR_0"]
        assert desc["accessors"][col]["type"] == "VEC4"
        assert desc["bufferViews"][0]["byteStride"] == 28
        expected = [(*rgb[:3], rgb[3] if kind == "ply" else 255) for rgb in colors]
        if kind == "ply":
            assert desc["materials"][0]["alphaMode"] == "BLEND"
        again = exercise(dst, dst + ".ply").split(b"end_header\n", 1)[1]
        assert [
            struct.unpack_from("<4B", again, 12 + 16 * i) for i in range(3)
        ] == expected

    # Non-indexed strips and fans, mesh instances, and implicit scene roots.
    for mode in [5, 6]:
        coords = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0)]
        if mode == 6:
            coords[2:] = coords[2:][::-1]
        payload = b"".join(struct.pack("<fff", *p) for p in coords)
        primitive = {"attributes": {"POSITION": 0}, "mode": mode}
        case = {
            "asset": {"version": "2.0"},
            "buffers": [{"byteLength": 48}],
            "bufferViews": [{"buffer": 0, "byteLength": 48}],
            "accessors": [
                {
                    "bufferView": 0,
                    "type": "VEC3",
                    "componentType": 5126,
                    "count": 4,
                    "min": [0, 0, 0],
                    "max": [1, 1, 0],
                }
            ],
            "meshes": [{"primitives": [primitive]}],
            "nodes": [{"mesh": 0}, {"mesh": 0, "translation": [1, 2, 3]}],
        }
        Path(f"quad16-{mode}.glb").write_bytes(pack_glb(case, payload))
        result = (
            exercise(f"quad16-{mode}.glb", f"quad16-{mode}.off").decode().splitlines()
        )
        assert result[1] == "8 4 0"
        close(list(map(float, result[6].split())), (1, 2, 3))
        assert result[-4:-2] == ["3 0 1 2", "3 1 3 2" if mode == 5 else "3 0 2 3"]

    malformed = [
        data[:-1],
        data[:12] + b"\xff" * 4 + data[16:],
        pack_glb(doc, raw[:-2] + b"\x03\x00"),
        pack_glb(doc, struct.pack("<f", float("nan")) + raw[4:]),
    ]
    for path, value in [
        (["scene"], 3),
        (["nodes", 0, "children"], [0]),
        (["nodes", 0, "translation"], [1, 1, 1]),
        (["nodes", 1, "skin"], 0),
        (["nodes", 1, "rotation"], [0, 0, 0, 0]),
        (["buffers", 0, "uri"], "file:///unused.bin"),
        (["bufferViews", 0, "byteStride"], 8),
        (["bufferViews", 1, "byteLength"], 6),
        (["accessors", 0, "count"], 2**32),
        (["accessors", 0, "byteOffset"], 2),
        (["accessors", 0, "sparse"], {}),
        (["accessors", 3, "count"], 1),
        (["meshes", 0, "primitives", 0, "mode"], 1),
        (["extensionsRequired"], ["KHR_draco_mesh_compression"]),
    ]:
        invalid = copy.deepcopy(doc)
        obj = invalid
        for key in path[:-1]:
            obj = obj[key]
        obj[path[-1]] = value
        malformed.append(pack_glb(invalid, raw))
    for junk in malformed:
        reject("invalid16.glb", junk, "refuse16.obj")
    print(
        "GLB active scene, instances, winding, attributes, scalar layouts, malformed inputs OK"
    )

    def render(name, markup):
        src = f"svg16-{name}.svg"
        Path(src).write_text(f'<svg width="160" height="54">{markup}</svg>')
        exercise(src, src + ".png")
        return Image.open(src + ".png").convert("RGBA")

    label = render(
        "styled",
        """<style>.red {fill:#ff0000}</style>
        <text x="80" y="18" text-anchor="middle" fill="#00ff00">H<tspan class="red">I</tspan>H<tspan x="80" dy="26" font-size="24">H</tspan></text>""",
    )
    assert label.getpixel((62, 5)) == (0, 255, 0, 255) and label.getpixel((78, 5)) == (
        255,
        0,
        0,
        255,
    )
    assert label.getpixel((86, 5)) == (0, 255, 0, 255) and label.getpixel((71, 24)) == (
        0,
        255,
        0,
        255,
    )
    assert (
        render("composed", '<text y="24">Café Ñ Ё ή</text>').tobytes()
        == render(
            "marks", '<text y="24">Cafe\u0301 N\u0303 Е\u0308 η\u0301</text>'
        ).tobytes()
    )
    hebrew = render("rtl", '<text x="150" y="20" direction="rtl">אב 12</text>')
    assert (
        hebrew.crop((90, 0, 114, 25)).tobytes()
        == render("numbers", '<text y="20">12</text>').crop((0, 0, 24, 25)).tobytes()
    )
    assert (
        hebrew.crop((138, 0, 150, 25)).tobytes()
        == render("alef", '<text y="20">א</text>').crop((0, 0, 12, 25)).tobytes()
    )
    for bad in [
        "<tspan><tspan>x</tspan></tspan>",
        "<tspan rotate='4'>x</tspan>",
        "אabc",
        "\u0300A",
    ]:
        reject(
            "bad16.svg",
            f'<svg width="20" height="20"><text y="16">{bad}</text></svg>'.encode(),
            "refuse16.png",
        )
    print("SVG span styles, baseline offsets, decomposed accents and Hebrew labels OK")
