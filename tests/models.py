"""Reads the finished models of the client, to check what their clips promise."""

import json
import struct
from pathlib import Path
from typing import Any

import numpy as np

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
