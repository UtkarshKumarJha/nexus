"""Reads the finished models of the client, to check what their clips promise."""

import json
import math
import struct
from pathlib import Path
from typing import Any

import numpy as np
from numba import njit

TYPES = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}

REST = {"translation": (0, 0, 0), "rotation": (0, 0, 0, 1), "scale": (1, 1, 1)}


class Model:
    """A .glb file."""

    def __init__(self, path: Path) -> None:
        data = path.read_bytes()
        size = struct.unpack("<I", data[12:16])[0]
        self.json, self.bin = json.loads(data[20 : 20 + size]), data[28 + size :]

    def view(self, index: int) -> bytes:
        view = self.json["bufferViews"][index]
        start = view.get("byteOffset", 0)
        assert "byteStride" not in view
        return self.bin[start : start + view["byteLength"]]

    def read(self, index: int) -> np.ndarray:
        what = self.json["accessors"][index]
        width, kind = WIDTHS[what["type"]], TYPES[what["componentType"]]
        values = np.frombuffer(
            self.view(what["bufferView"]), kind, what["count"] * width, what.get("byteOffset", 0)
        )
        return values.reshape(-1, width)


class Film:
    """One animation: times and values for the translation, rotation and scale of each bone."""

    def __init__(self, model: Model, name: str) -> None:
        self.nodes = model.json["nodes"]
        self.parent = {c: i for i, n in enumerate(self.nodes) for c in n.get("children", ())}
        film = next(film for film in model.json["animations"] if film["name"] == name)
        self.tracks = {}
        for channel in film["channels"]:
            sampler = film["samplers"][channel["sampler"]]
            assert sampler.get("interpolation", "LINEAR") == "LINEAR"
            times, values = model.read(sampler["input"])[:, 0], model.read(sampler["output"]).copy()
            if channel["target"]["path"] == "rotation":  # both signs mean the same turn
                for i in range(1, len(values)):
                    values[i] *= 1 if values[i] @ values[i - 1] >= 0 else -1
            self.tracks[channel["target"]["node"], channel["target"]["path"]] = times, values
        self.length = max(times[-1] for times, _ in self.tracks.values())

    def at(self, track: tuple[int, str], times: np.ndarray) -> np.ndarray:
        known, values = self.tracks[track]
        found = np.stack([np.interp(times, known, column) for column in values.T], axis=1)
        if track[1] == "rotation":
            found /= np.linalg.norm(found, axis=1, keepdims=True)
        return found

    def path(self, bone: str, times: np.ndarray) -> np.ndarray:
        """Where a bone is at these times."""
        chain = [next(i for i, node in enumerate(self.nodes) if node.get("name") == bone)]
        while chain[-1] in self.parent:
            chain.append(self.parent[chain[-1]])
        moves = {(i, p): self.at((i, p), times) for i, p in self.tracks if i in chain}
        places = []
        for k in range(len(times)):
            whole = np.eye(4)
            for i in reversed(chain):
                now = {p: values[k] for (j, p), values in moves.items() if j == i}
                whole = whole @ matrix(self.nodes[i] | now)
            places.append(whole[:3, 3])
        return np.array(places)

    def stride(self) -> float:
        """How fast the feet move backwards while they are on the ground."""
        times, speeds = np.linspace(0, self.length, 97), []
        for foot in ("toes.l", "toes.r"):
            place = self.path(foot, times)
            low = place[:, 1] < place[:, 1].min() + 0.25 * np.ptp(place[:, 1])
            back = -np.gradient(place[:, 2], times)[low]
            speeds.append(np.median(back[back > 0]))
        return float(np.mean(speeds))

    def blow(self) -> float:
        """When the right hand is furthest forward."""
        times = np.linspace(0, self.length, 121)
        return float(times[self.path("handslot.r", times)[:, 2].argmax()])


def matrix(node: dict[str, Any]) -> np.ndarray:
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    turn = np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )
    made = np.eye(4)
    made[:3, :3] = turn * np.array(node.get("scale", (1, 1, 1)))
    made[:3, 3] = node.get("translation", (0, 0, 0))
    return made


def gaps(
    model: Model, size: int = 420, turns: int = 12, pitch: float = 0.87
) -> tuple[float, float]:
    """Looks at a body from the height of the game's camera, all the way around. Gives how much of
    it, in percent, is a hole that one looks into, and where its inside comes through its outside.

    The game does not draw a surface from behind, so whatever is seen first there is a hole."""
    parts = model.json["meshes"][0]["primitives"][0]
    fields = parts["attributes"]
    points = model.read(fields["POSITION"]).astype(float)
    inside = model.read(fields["COLOR_0"])[:, 2] > 0.5
    faces = model.read(parts["indices"]).reshape(-1, 3).astype(np.int64)
    fine = 0.7 * size / np.ptp(points, axis=0).max()
    points = (points - (points.max(0) + points.min(0)) / 2) * fine
    seen = holes = through = 0
    for turn in np.arange(turns) * 2 * math.pi / turns:
        c, s = math.cos(turn), math.sin(turn)
        back = np.array([s * math.cos(pitch), math.sin(pitch), c * math.cos(pitch)])
        right = np.array([c, 0, -s])
        flat = np.stack([points @ right, points @ np.cross(back, right)], 1) + size / 2
        first, kind, outside = _drawn(flat, -(points @ back), inside, faces, size)
        seen += (kind > 0).sum()
        holes += (kind == 1).sum()
        through += ((kind == 2) & (outside - first < 0.02 * fine)).sum()
    return 100 * holes / seen, 100 * through / seen


@njit(cache=True)
def _drawn(flat, deep, inside, faces, size):  # type: ignore[no-untyped-def]
    """For each pixel: how far the first surface is, which side of it (1 from behind, 2 an inside,
    3 an outside), and how far the first outside is."""
    first, outside = np.full((size, size), 1e9), np.full((size, size), 1e9)
    kind = np.zeros((size, size), np.int8)
    for face in faces:
        (ax, ay), (bx, by), (cx, cy) = flat[face[0]], flat[face[1]], flat[face[2]]
        area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if abs(area) < 1e-9:
            continue
        side = 1 if area < 0 else 2 if inside[face[0]] else 3
        for i in range(math.ceil(min(ax, bx, cx)), int(max(ax, bx, cx)) + 1):
            for j in range(math.ceil(min(ay, by, cy)), int(max(ay, by, cy)) + 1):
                u = ((bx - i) * (cy - j) - (by - j) * (cx - i)) / area
                v = ((cx - i) * (ay - j) - (cy - j) * (ax - i)) / area
                if u < 0 or v < 0 or u + v > 1:
                    continue
                far = u * deep[face[0]] + v * deep[face[1]] + (1 - u - v) * deep[face[2]]
                if far < first[i, j]:
                    first[i, j], kind[i, j] = far, side
                if side == 3:
                    outside[i, j] = min(outside[i, j], far)
    return first, kind, outside
