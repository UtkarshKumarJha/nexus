"""A human body in numbers, and how it moves. Both come from free sources, see README.md.

Coordinates are the game's: x to the left of the person, y up, z ahead, and a grown man is about
1.8 high. He stands with his arms a little away from his body, and that is how he is dressed.
"""

import gzip
import json
import math
import struct
from functools import cached_property
from pathlib import Path

import numpy as np

Array = np.ndarray
# Our bones: what each hangs on, and the bones of the sources that it stands for. A bone begins at
# the joint of the first one.
BONES: dict[str, tuple[str, tuple[str, ...]]] = {
    "root": ("", ("Root",)),
    "hips": ("root", ("pelvis",)),
    "spine": ("hips", ("spine_01", "spine_02")),
    "chest": ("spine", ("spine_03",)),
    "neck": ("chest", ("neck_01",)),
    "head": ("neck", ("head",)),
}
for _s in "lr":
    BONES |= {
        f"shoulder.{_s}": ("chest", (f"clavicle_{_s}",)),
        f"upperarm.{_s}": (f"shoulder.{_s}", (f"upperarm_{_s}",)),
        f"lowerarm.{_s}": (f"upperarm.{_s}", (f"lowerarm_{_s}",)),
        f"hand.{_s}": (f"lowerarm.{_s}", (f"hand_{_s}",)),
        f"handslot.{_s}": (f"hand.{_s}", ()),
        f"upperleg.{_s}": ("hips", (f"thigh_{_s}",)),
        f"lowerleg.{_s}": (f"upperleg.{_s}", (f"calf_{_s}",)),
        f"foot.{_s}": (f"lowerleg.{_s}", (f"foot_{_s}",)),
        f"toes.{_s}": (f"foot.{_s}", (f"ball_{_s}",)),
    }
NAMES = list(BONES)
PARENT = [NAMES.index(p) if p else -1 for p, _ in BONES.values()]
FINGERS = "thumb", "index", "middle", "ring", "pinky"
# The bones whose direction must agree with the source at rest, and where each ends.
LIMBS = {"upperarm": "lowerarm", "lowerarm": "hand", "upperleg": "lowerleg", "lowerleg": "foot"}


def turned(axis: Array, angle: Array | float) -> Array:
    """The matrix that turns around an axis."""
    x, y, z = np.asarray(axis, dtype=float) / np.linalg.norm(axis)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + math.sin(angle) * k + (1 - math.cos(angle)) * k @ k


def towards(a: Array, b: Array) -> Array:
    """The shortest turn that brings direction a to b."""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    axis = np.cross(a, b)
    if np.linalg.norm(axis) < 1e-6:
        return np.eye(3)
    return turned(axis, math.acos(np.clip(a @ b, -1, 1)))


class Body:
    """Points, faces by group, joints and weights of a body.

    `shape` maps files of the source's folder `targets` to how much of each is wanted.
    """

    def __init__(self, source: Path, shape: dict[str, float], height: float = 1.8, grip=1.0):
        data = source / "data"
        points: list[list[float]] = []
        self.groups: dict[str, list[list[int]]] = {}
        for line in (data / "3dobjs/base.obj").read_text().splitlines():
            word, _, rest = line.partition(" ")
            if word == "v":
                points.append([float(x) for x in rest.split()[:3]])
            elif word == "g":
                group = self.groups.setdefault(rest.strip(), [])
            elif word == "f":
                group.append([int(p.split("/")[0]) - 1 for p in rest.split()])
        self.points = np.array(points)
        for name, share in shape.items():
            for line in gzip.open(data / f"targets/{name}.target.gz", "rt"):
                if line.strip() and not line.startswith("#"):
                    i, *way = line.split()
                    self.points[int(i)] += share * np.array([float(w) for w in way])
        rig = json.loads((data / "rigs/standard/rig.game_engine.json").read_text())
        rig = rig.get("bones", rig)
        self.ends = {
            bone: (self._joint(about["head"]), self._joint(about["tail"]))
            for bone, about in rig.items()
        }
        weights = json.loads((data / "rigs/standard/weights.game_engine.json").read_text())
        self._source_weights = {k: np.array(v) for k, v in weights["weights"].items() if v}
        self._grip(grip)
        body = np.unique(np.concatenate([np.ravel(f) for f in self.groups["body"]]))
        low, high = self.points[body, 1].min(), self.points[body, 1].max()
        size = height / (high - low)
        shift = np.array([0, low, self.ends["pelvis"][0][2]])
        self.points = (self.points - shift) * size
        self.ends = {b: tuple((p - shift) * size for p in ends) for b, ends in self.ends.items()}
        self.fist = {side: (p - shift) * size for side, p in self.fist.items()}

    def _joint(self, about: dict) -> Array:
        if about["strategy"] == "CUBE":
            cube = np.unique(np.ravel(self.groups[about["cube_name"]]))
            return self.points[cube].mean(0)
        if about["strategy"] == "MEAN":
            return self.points[about["vertex_indices"]].mean(0)
        return self.points[about["vertex_index"]].copy()

    def _grip(self, share: float) -> None:
        """Closes the fingers around something, for good. Hands have no other bones."""
        self.fist, self.held = {}, {}
        for side in "lr":
            fist = []
            hand = self.ends[f"hand_{side}"][0]
            knuckles = [self.ends[f"{f}_01_{side}"][0] for f in FINGERS[1:]]
            ahead = np.mean(knuckles, 0) - hand
            across = knuckles[0] - knuckles[3]
            palm = np.cross(ahead, across) * (1 if side == "l" else -1)
            for finger in FINGERS:
                bones = [f"{finger}_0{i}_{side}" for i in (1, 2, 3)]
                axis = np.cross(palm, ahead)
                bends = np.array([0.95, 1.25, 0.75]) * share
                if finger == "thumb":
                    axis, bends = np.cross(ahead + 0.4 * palm, palm), np.array([0.1, 0.5, 0.6])
                whole, turn = np.zeros(3), np.eye(3)
                moved = np.zeros_like(self.points)
                rest = np.ones(len(self.points))
                for bone, bend in zip(bones, bends, strict=True):
                    pivot = turn @ self.ends[bone][0] + whole
                    step = turned(turn @ axis, bend)
                    turn = step @ turn
                    whole = pivot + step @ (whole - pivot)
                    found = self._source_weights[bone]
                    index, share_here = found[:, 0].astype(int), found[:, 1]
                    moved[index] += share_here[:, None] * (self.points[index] @ turn.T + whole)
                    rest[index] -= share_here
                self.points = moved + np.clip(rest, 0, 1)[:, None] * self.points
                if finger != "thumb":
                    fist.append(turn @ self.ends[bones[2]][0] + whole)
            # How a sword lies in the fist: its edge ahead, itself to the thumb, its flat side.
            up = across - ahead * (across @ ahead) / (ahead @ ahead)
            frame = [v / np.linalg.norm(v) for v in (ahead, up, np.cross(ahead, up))]
            self.held[side] = np.stack(frame, 1)
            self.fist[side] = 0.5 * np.mean(fist, 0) + 0.5 * np.mean(knuckles, 0)

    @cached_property
    def joints(self) -> Array:
        """Where each of our bones begins."""
        found = []
        for name, (_, sources) in BONES.items():
            if name == "root":
                found.append(np.zeros(3))
            elif name.startswith("handslot"):
                found.append(self.fist[name[-1]])
            else:
                found.append(self.ends[sources[0]][0])
        return np.array(found)

    @cached_property
    def weights(self) -> Array:
        """How much each point follows each of our bones."""
        table = np.zeros((len(self.points), len(NAMES)))
        for i, (_, sources) in enumerate(BONES.values()):
            extra = ()
            if NAMES[i].startswith("hand."):
                extra = tuple(f"{f}_0{k}_{NAMES[i][-1]}" for f in FINGERS for k in (1, 2, 3))
            for source in sources + extra:
                if source in self._source_weights:
                    found = self._source_weights[source]
                    table[found[:, 0].astype(int), i] += found[:, 1]
        # Half of the middle of the back belongs to the chest.
        found = self._source_weights["spine_02"]
        index = found[:, 0].astype(int)
        table[index, NAMES.index("spine")] -= 0.5 * found[:, 1]
        table[index, NAMES.index("chest")] += 0.5 * found[:, 1]
        return table / np.maximum(table.sum(1, keepdims=True), 1e-9)

    def group(self, name: str) -> Array:
        """The faces of a part of the source."""
        return np.array(self.groups[name])


def posed(points: Array, weights: Array, joints: Array, turns: Array, places: Array) -> Array:
    """The points after each bone has turned (global) and moved to its place."""
    moved = (
        np.einsum("bij,pj->bpi", turns, points)
        + (places - np.einsum("bij,bj->bi", turns, joints))[:, None]
    )
    return np.einsum("pb,bpi->pi", weights, moved)


# ----------------------------------------------------------------------------------------- motion

WIDTHS = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}


def _matrix(q: Array) -> Array:
    x, y, z, w = np.moveaxis(q / np.linalg.norm(q, axis=-1, keepdims=True), -1, 0)
    return np.stack(
        [
            np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
            np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
            np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1),
        ],
        -2,
    )


def unpacked(data: bytes, count: int, size: int, special: str | None) -> bytes:
    """Undoes EXT_meshopt_compression: columns of bytes, each the difference to the one above."""
    assert data[0] == 0xA0
    made = np.zeros((count, size), np.uint8)
    last = np.frombuffer(data[-size:], np.uint8)
    at, block = 1, min((8192 // size) & ~15, 256)
    for start in range(0, count, block):
        many = min(block, count - start)
        groups = (many + 15) // 16
        for column in range(size):
            head = at
            at += (groups + 3) // 4
            steps: list[int] = []
            for g in range(groups):
                bits = (0, 2, 4, 8)[(data[head + g // 4] >> (g % 4 * 2)) & 3]
                if bits == 8:
                    steps += data[at : at + 16]
                    at += 16
                    continue
                packed = int.from_bytes(data[at : at + 2 * bits], "big")
                at += 2 * bits
                for i in range(16):
                    value = packed >> (bits * (15 - i)) & (1 << bits) - 1
                    if bits and value == (1 << bits) - 1:  # too large: it stands behind
                        value = data[at]
                        at += 1
                    steps.append(value)
            step = np.array(steps[:many])
            step = np.where(step & 1, -(step >> 1) - 1, step >> 1)
            made[start : start + many, column] = (last[column] + np.cumsum(step)) & 255
        last = made[start + many - 1].copy()
    if special == "QUATERNION":  # the largest of the four numbers is left out
        q = made.view(np.int16).astype(float)
        largest = made.view(np.int16)[:, 3] & 3
        three = q[:, :3] / (made.view(np.int16)[:, 3:] | 3) / math.sqrt(2)
        full = np.sqrt(np.clip(1 - (three**2).sum(1), 0, None))
        whole = np.zeros((count, 4), np.int16)
        for i, value in enumerate((full, *three.T)):
            whole[np.arange(count), (largest + i) & 3] = np.round(value * 32767)
        return whole.tobytes()
    if special == "EXPONENTIAL":
        v = made.view(np.int32)
        return np.ldexp((v << 8 >> 8).astype(np.float32), v >> 24).astype(np.float32).tobytes()
    assert special in (None, "NONE")
    return made.tobytes()


def quaternion(m: Array) -> Array:
    """x, y, z, w of rotation matrices, along a path without jumps of sign."""
    m = m.reshape(-1, 3, 3)
    found = np.empty((len(m), 4))
    for i, r in enumerate(m):
        t = np.array([r[0, 0], r[1, 1], r[2, 2], r.trace()])
        k = t.argmax()
        if k == 3:
            q = np.array([r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1], 1 + t[3]])
        else:
            a, b, c = k, (k + 1) % 3, (k + 2) % 3
            q = np.empty(4)
            q[a], q[b], q[c] = 1 + r[a, a] - r[b, b] - r[c, c], r[b, a] + r[a, b], r[c, a] + r[a, c]
            q[3] = r[c, b] - r[b, c]
        found[i] = q / np.linalg.norm(q)
        if i and found[i] @ found[i - 1] < 0:
            found[i] *= -1
    return found


class Clip:
    """A movement of the source, on a skeleton with the same names as in `BONES`."""

    def __init__(self, path: Path) -> None:
        data = path.read_bytes()
        size = struct.unpack_from("<I", data, 12)[0]
        self.json, self.bin = json.loads(data[20 : 20 + size]), data[28 + size :]
        self.nodes = self.json["nodes"]
        self.parent = {c: i for i, n in enumerate(self.nodes) for c in n.get("children", ())}
        self.tracks = {}
        film = self.json["animations"][0]
        for channel in film["channels"]:
            sampler = film["samplers"][channel["sampler"]]
            times, values = self._read(sampler["input"])[:, 0], self._read(sampler["output"])
            still = sampler.get("interpolation") == "STEP"
            self.tracks[channel["target"]["node"], channel["target"]["path"]] = times, values, still
        self.length = max(times[-1] for times, _, _ in self.tracks.values())

    def _read(self, index: int) -> Array:
        what = self.json["accessors"][index]
        view = self.json["bufferViews"][what["bufferView"]]
        kind, most = {5126: (np.float32, 1), 5122: (np.int16, 32767)}[what["componentType"]]
        width, start = WIDTHS[what["type"]], what.get("byteOffset", 0)
        packed = view["extensions"]["EXT_meshopt_compression"]
        step, first = packed["byteStride"], packed.get("byteOffset", 0)
        data = self.bin[first : first + packed["byteLength"]]
        data = unpacked(data, packed["count"], step, packed.get("filter"))
        shape, steps = (what["count"], width), (step, np.dtype(kind).itemsize)
        return np.ndarray(shape, kind, data, start, steps).astype(float) / most

    def _track(self, node: int, path: str, times: Array, rest: tuple[float, ...]) -> Array:
        if (node, path) not in self.tracks:
            value = np.array(self.nodes[node].get(path, rest), dtype=float)
            return np.broadcast_to(value, (len(times), len(rest)))
        known, values, still = self.tracks[node, path]
        values = values.copy()
        if path == "rotation":
            for i in range(1, len(values)):
                values[i] *= 1 if values[i] @ values[i - 1] >= 0 else -1
        if still:
            return values[np.clip(np.searchsorted(known, times, "right") - 1, 0, len(known) - 1)]
        return np.stack([np.interp(times, known, column) for column in values.T], 1)

    def frames(self, times: Array) -> dict[str, tuple[Array, Array]]:
        """For each bone of the source, how it is turned and where it is, at these times."""
        found: dict[int, tuple[Array, Array]] = {}

        def of(node: int) -> tuple[Array, Array]:
            if node not in found:
                turn = _matrix(self._track(node, "rotation", times, (0, 0, 0, 1)))
                place = self._track(node, "translation", times, (0, 0, 0))
                if node in self.parent:
                    above, origin = of(self.parent[node])
                    place = origin + np.einsum("tij,tj->ti", above, place)
                    turn = above @ turn
                found[node] = turn, place
            return found[node]

        return {n["name"]: of(i) for i, n in enumerate(self.nodes) if "name" in n}


class Mover:
    """Brings clips of the source to our bones on a body of ours."""

    def __init__(self, rest: Path, body: Body, twist: dict[str, float] | None = None) -> None:
        still = Clip(rest)
        self.rest = {k: (t[0], p[0]) for k, (t, p) in still.frames(np.zeros(1)).items()}
        self.joints = body.joints
        self.align = np.tile(np.eye(3), (len(NAMES), 1, 1))
        for i, name in enumerate(NAMES):
            kind, _, side = name.partition(".")
            if kind in LIMBS:
                end = NAMES.index(f"{LIMBS[kind]}.{side}")
                ours = self.joints[end] - self.joints[i]
                theirs = self._source(NAMES[end])[1] - self._source(name)[1]
                self.align[i] = towards(ours, theirs)
                if twist and kind in twist:
                    angle = twist[kind] * (1 if side == "l" else -1)
                    self.align[i] = turned(theirs, angle) @ self.align[i]
        for side in "lr":  # a hand goes on from its arm
            arm = NAMES.index(f"lowerarm.{side}")
            self.align[NAMES.index(f"hand.{side}")] = self.align[arm]
        legs = [NAMES.index(n) for n in ("upperleg.l", "foot.l")]
        ours = np.linalg.norm(self.joints[legs[0]] - self.joints[legs[1]])
        theirs = np.linalg.norm(self._source("upperleg.l")[1] - self._source("foot.l")[1])
        self.size = ours / theirs

    def _source(self, name: str) -> tuple[Array, Array]:
        return self.rest[BONES[name][1][0]]

    def move(self, clip: Clip, times: Array, stay: bool = True) -> tuple[Array, Array]:
        """Turns (time, bone, 3, 3) and places (time, bone, 3), in the space of the person.

        `stay`: it does not travel, whatever its feet do.
        """
        frames = clip.frames(times)
        turns = np.tile(np.eye(3), (len(times), len(NAMES), 1, 1))
        places = np.tile(self.joints, (len(times), 1, 1))
        for i, (name, (_, sources)) in enumerate(BONES.items()):
            if name.startswith("handslot"):
                turns[:, i] = turns[:, PARENT[i]]
            elif i:
                source = sources[-1]  # the higher half of the back leads
                turns[:, i] = frames[source][0] @ self.rest[source][0].T @ self.align[i]
        for i in range(1, len(NAMES)):
            if NAMES[i] == "hips":
                way = (frames["pelvis"][1] - self.rest["pelvis"][1]) * self.size
                if stay:
                    drift = np.linspace(0, 1, len(times))[:, None] * (way[-1] - way[0])
                    way[:, (0, 2)] -= drift[:, (0, 2)]
                places[:, i] = self.joints[i] + way
            else:
                p = PARENT[i]
                offset = self.joints[i] - self.joints[p]
                places[:, i] = places[:, p] + np.einsum("tij,j->ti", turns[:, p], offset)
        return turns, places
