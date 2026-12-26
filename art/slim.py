"""Takes the triangles out of a finished body that nobody sees from the height of the camera.

    uv run python art/slim.py GODOT MOVES BODY.glb ...

MOVES is how far the surface may move, as a share of the size of the body: 0.01 for creatures, which
are solid, and 0.002 for soldiers. Their cloth and plates are thin, and with more than that the
inside comes through.

The last step for soldiers and creatures: there are many of them, and they are small. Heroes keep
everything. Run it once on a body that people.py has just written, not again on its own result. It
only reads files that figure.py has written.
"""

import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

WIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
KIND = {5121: np.uint8, 5123: np.uint16, 5126: np.float32}
SHAPE = "POSITION", "NORMAL", "TEXCOORD_0"


def slim(godot: str, moves: str, path: Path) -> None:
    raw = path.read_bytes()
    size = struct.unpack("<I", raw[12:16])[0]
    known, data = json.loads(raw[20 : 20 + size]), raw[28 + size :]
    fields = []
    for what in known["accessors"]:
        start = known["bufferViews"][what["bufferView"]]["byteOffset"]
        wide = WIDE[what["type"]]
        numbers = np.frombuffer(data, KIND[what["componentType"]], what["count"] * wide, start)
        fields.append(numbers.reshape(-1, wide))
    part = known["meshes"][0]["primitives"][0]
    corners = part["attributes"]
    before = len(fields[corners["POSITION"]])
    used, triangles = np.unique(
        fewer(godot, moves, *(fields[corners[k]] for k in SHAPE), fields[part["indices"]]),
        return_inverse=True,
    )
    for field in corners.values():
        fields[field] = fields[field][used]
    fields[part["indices"]] = triangles.astype(np.uint16)
    points = known["accessors"][corners["POSITION"]]
    points["min"], points["max"] = (
        edge(fields[corners["POSITION"]], 0).tolist() for edge in (np.min, np.max)
    )

    blob = b""
    for what, view, numbers in zip(known["accessors"], known["bufferViews"], fields, strict=True):
        what["count"] = len(numbers)
        view |= {"byteOffset": len(blob), "byteLength": numbers.nbytes}
        blob += numbers.tobytes() + b"\0" * (-numbers.nbytes % 4)
    known["buffers"] = [{"byteLength": len(blob)}]
    text = json.dumps(known).encode()
    text += b" " * (-len(text) % 4)
    head = struct.pack("<4sIIII", b"glTF", 2, 28 + len(text) + len(blob), len(text), 0x4E4F534A)
    path.write_bytes(head + text + struct.pack("<II", len(blob), 0x004E4942) + blob)
    print(f"{path.stem}: {before} -> {len(used)} corners, {len(triangles) // 3} triangles")


def fewer(godot: str, moves: str, *body: np.ndarray) -> np.ndarray:
    *shape, triangles = body
    with tempfile.TemporaryDirectory() as folder:
        given, taken = Path(folder) / "body", Path(folder) / "triangles"
        numbers = [np.array([len(shape[0]), len(triangles)], np.uint32), *shape]
        numbers.append(triangles.astype(np.uint32))
        given.write_bytes(b"".join(field.tobytes() for field in numbers))
        script = Path(__file__).with_suffix(".gd")
        command = [godot, "--headless", "--path", folder, "-s", str(script)]
        command += ["--", given, taken, moves]
        (Path(folder) / "project.godot").touch()
        subprocess.run(command, check=True, timeout=60, stdout=subprocess.DEVNULL)
        return np.fromfile(taken, np.uint32)


if __name__ == "__main__":
    for name in sys.argv[3:]:
        slim(sys.argv[1], sys.argv[2], Path(name))
