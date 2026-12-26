"""Check glTF binary layout, embedded assets and textured OBJ bundles."""

import base64
import copy
import io
import json
import os
import struct
import subprocess
import zipfile
from pathlib import Path

from PIL import Image


def uri(mime, payload):
    return "data:" + mime + ";base64," + base64.b64encode(payload).decode("ascii")


def glb_parts(data):
    magic, version, length, size, kind = struct.unpack_from("<4sIII4s", data)
    assert (magic, version, length, kind) == (b"glTF", 2, len(data), b"JSON")
    n, tag = struct.unpack_from("<I4s", data, 20 + size)
    assert n + size + 28 == length and tag == b"BIN\0" and size % 4 == n % 4 == 0
    meta = json.loads(data[20 : 20 + size])
    payload = data[28 + size :]
    assert 0 <= n - meta["buffers"][0]["byteLength"] < 4
    return meta, payload


def embedded_scene():
    # Unaligned first buffer, secondary buffer, animation keys and a texture
    # shared by two separate material slots. None of the filenames are trusted.
    idx = bytes([0, 1, 2])
    block = struct.pack(
        "<9f6f2f6f", 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 1, 0, 1, 0, 0, 0, 2, 3, 4
    )
    pixels = []
    for fmt in ["PNG", "JPEG"]:
        out = io.BytesIO()
        Image.new("RGB", (8, 5), (80, 140, 210)).save(out, fmt)
        pixels.append(out.getvalue())
    doc = {
        "asset": {"version": "2.0", "generator": "convert.sh tests"},
        "extras": {"caption": "Café, δ", "custom": [True, 17, None]},
        "buffers": [
            {"uri": uri("application/octet-stream", idx), "byteLength": len(idx)},
            {"uri": uri("application/gltf-buffer", block), "byteLength": len(block)},
        ],
        "bufferViews": [
            {"buffer": 0, "byteLength": 3, "target": 34963},
            {"buffer": 1, "byteLength": 36, "target": 34962},
            {"buffer": 1, "byteOffset": 36, "byteLength": 24, "target": 34962},
            {"buffer": 1, "byteOffset": 60, "byteLength": 8},
            {"buffer": 1, "byteOffset": 68, "byteLength": 24},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5121, "count": 3, "type": "SCALAR"},
            {
                "bufferView": 1,
                "componentType": 5126,
                "count": 3,
                "type": "VEC3",
                "min": [0, 0, 0],
                "max": [1, 1, 0],
            },
            {"bufferView": 2, "componentType": 5126, "count": 3, "type": "VEC2"},
            {
                "bufferView": 3,
                "componentType": 5126,
                "count": 2,
                "type": "SCALAR",
                "min": [0],
                "max": [1],
            },
            {"bufferView": 4, "componentType": 5126, "count": 2, "type": "VEC3"},
        ],
        "images": [
            {"uri": uri("image/png", pixels[0]), "name": "../../unsafe.png"},
            {"uri": uri("image/jpeg", pixels[1])},
        ],
        "samplers": [{"magFilter": 9729}],
        "textures": [{"source": 0, "sampler": 0}, {"source": 1}],
        "materials": [
            {
                "name": "unsafe\nmtllib /tmp/ignored",
                "alphaMode": "BLEND",
                "pbrMetallicRoughness": {
                    "baseColorFactor": [1, 0.5, 0.25, 0.75],
                    "metallicFactor": 0.1,
                    "roughnessFactor": 0.6,
                    "baseColorTexture": {"index": 0},
                },
                "emissiveTexture": {"index": 1},
                "emissiveFactor": [0.25, 0.25, 0.25],
            },
            {"normalTexture": {"index": 0}},
        ],
        "meshes": [
            {
                "primitives": [
                    {
                        "attributes": {"POSITION": 1, "TEXCOORD_0": 2},
                        "indices": 0,
                        "material": k,
                    }
                ]
            }
            for k in range(2)
        ],
        "nodes": [{"mesh": 0}, {"mesh": 1, "translation": [0, 0, 3]}],
        "scene": 0,
        "scenes": [{"nodes": [0, 1]}],
        "animations": [
            {
                "samplers": [{"input": 3, "output": 4}],
                "channels": [
                    {"sampler": 0, "target": {"node": 0, "path": "translation"}}
                ],
            }
        ],
    }
    return doc, pixels, idx, block


def check(exe, exercise):
    def reject(scene, ext="glb"):
        name = "bad17.gltf"
        Path(name).write_text(json.dumps(scene))
        target = f"reject17.{ext}"
        p = subprocess.run(
            [exe, name, target],
            capture_output=True,
            timeout=25,
            env={**os.environ, "PATH": "/nonexistent"},
        )
        assert (
            p.returncode == 5
            and json.loads(p.stdout)["status"] == "invalid_or_unsupported_input"
        ), (p.stdout, p.stderr)
        assert not Path(target).exists()

    src = "scene17.gltf"
    doc, pixels, idx, block = embedded_scene()
    Path(src).write_text(json.dumps(doc))
    glb = exercise(src, "packed17.glb")
    meta, payload = glb_parts(glb)
    assert len(meta["buffers"]) == 1 and "uri" not in meta["buffers"][0]
    assert payload.startswith(idx + b"\0" + block)
    assert meta["bufferViews"][1]["byteOffset"] == 4
    for i, img in enumerate(meta["images"]):
        assert "uri" not in img
        view = meta["bufferViews"][img["bufferView"]]
        off = view["byteOffset"]
        assert off % 4 == 0 and payload[off : off + view["byteLength"]] == pixels[i]
    for key in [
        "nodes",
        "meshes",
        "materials",
        "animations",
        "textures",
        "accessors",
        "samplers",
        "extras",
    ]:
        assert meta[key] == doc[key], key
    standalone = json.loads(exercise("packed17.glb", "restored17.gltf"))
    blob = standalone["buffers"][0]
    assert blob["uri"] == uri("application/octet-stream", payload[: blob["byteLength"]])
    again, raw = glb_parts(exercise("restored17.gltf", "again17.glb"))
    assert again == meta and raw == payload

    for name in [src, "packed17.glb"]:
        with zipfile.ZipFile(io.BytesIO(exercise(name, name + ".zip"))) as z:
            assert z.testzip() is None
            assert set(z.namelist()) == {
                "model.obj",
                "model.mtl",
                "textures/image-0.png",
                "textures/image-1.jpg",
            }
            assert z.read("textures/image-0.png") == pixels[0]
            assert z.read("textures/image-1.jpg") == pixels[1]
            obj = z.read("model.obj").decode()
            mtl = z.read("model.mtl").decode()
            assert "unsafe" not in obj + mtl
            assert obj.startswith("mtllib model.mtl\n")
            assert "vt 0.0 1.0" in obj and "vt 0.0 0.0" in obj
            assert "usemtl mat-1\nf 1/1 2/2 3/3" in obj
            assert "usemtl mat-2\nf 4/4 5/5 6/6" in obj
            assert (
                "map_Kd textures/image-0.png" in mtl
                and "map_Ke textures/image-1.jpg" in mtl
            )
            assert "norm textures/image-0.png" in mtl
            assert "Kd 1.0 0.5 0.25\nd 0.75\nPr 0.6\nPm 0.1" in mtl

    for ext in ["obj", "off", "stl", "ply"]:
        name = "plain17." + ext
        exercise(src, name)
        standalone = json.loads(exercise(name, f"plain17-{ext}.gltf"))
        assert standalone["asset"]["version"] == "2.0"
        buf = base64.b64decode(
            standalone["buffers"][0]["uri"].split(",", 1)[1], validate=True
        )
        assert struct.unpack_from("<3f", buf) == (0, 0, 0)
        assert (
            standalone["accessors"][0]["count"] == 6
            and standalone["accessors"][1]["count"] == 6
        )
        assert standalone["accessors"][0]["max"] == [1, 1, 3]

    for path, value in [
        (["buffers", 0, "uri"], "../external.bin"),
        (["buffers", 1, "byteLength"], 10000),
        (["bufferViews", 2, "byteOffset"], 9999),
        (["accessors", 2, "count"], 9999),
        (["images", 0, "uri"], "https://example.org/photo.jpg"),
        (["images", 0, "uri"], "data:image/png;base64,AAAA"),
        (["images", 1, "mimeType"], "image/png"),
        (["textures", 0, "source"], 456),
        (["materials", 0, "emissiveTexture", "index"], 99),
        (["meshes", 0, "primitives", 0, "material"], 99),
    ]:
        invalid = copy.deepcopy(doc)
        obj = invalid
        for k in path[:-1]:
            obj = obj[k]
        obj[path[-1]] = value
        reject(invalid)
    invalid = copy.deepcopy(doc)
    invalid["materials"][0]["pbrMetallicRoughness"]["baseColorTexture"]["texCoord"] = 1
    reject(invalid, "zip")
    print(
        "Embedded GLB/glTF scene interchange, textured OBJ bundles and invalid resources OK"
    )
