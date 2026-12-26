"""Builds the files in characters/ from the original packs: python characters.py PACKS [NAMES]

PACKS is a folder with the two KayKit character packs named in README.md. A character comes there in
9 to 15 parts and with up to 95 animations. Here it becomes one mesh with its weapon in its hand,
which the graphics card draws in one go, and only the animations that the client plays.

Those get names of our own and keep promises, so the client needs to know nothing about a clip:

idle, cheer, death     as they were made. The first two repeat
run                    repeats, and carries a body of size 1 exactly one unit per second
attack, ability_1, _2  begin just before the blow lands, because the server tells of it when it has
hit                    only how the pose changes, to be added to whatever the character is doing

The colour of each vertex is a note for figure.gdshader. Red: 1 minus the share of team colour that
this part gets, whatever its own colour. Green: 0 for eyes that glow. Blue: how much daylight gets
to this spot, which is less in folds and below a hood. Alpha: how freely it swings: 1 at the hem of
a cape, 0 where there is none.
"""

import json
import struct
import sys
from pathlib import Path

import numpy as np

HEROES = "KayKit-Character-Pack-Adventures-1.0/addons/kaykit_character_pack_adventures"
SKELETONS = "KayKit-Character-Pack-Skeletons-1.0/addons/kaykit_character_pack_skeletons"
HERO = {"idle": "Idle", "run": "Running_A", "death": "Death_A", "hit": "Hit_A", "cheer": "Cheer"}
UNDEAD = HERO | {"idle": "Idle_Combat", "run": "Running_C", "death": "Death_C_Skeletons"}
LEAD = 0.05  # seconds from the start of an attack to its blow
LONGEST = 0.75  # seconds that an attack may take

# target: pack, model, names of the parts to keep, weapons from other files, dye, clips. A clip with
# a number is played so many times faster, and starts just before its blow.
CHARACTERS = {
    "ranger": (
        HEROES,
        "Rogue_Hooded",
        ("Rogue_", "2H_Crossbow"),
        {},
        {},
        HERO
        | {
            "attack": ("2H_Ranged_Shoot", 1.5),
            "ability_1": ("2H_Ranged_Shoot", 1.0),
            "ability_2": "Dodge_Forward",
        },
    ),
    "knight": (
        HEROES,
        "Knight",
        ("Knight_", "1H_Sword", "Badge_Shield"),
        {},
        {"Knight_Body": 0.6, "Badge_Shield": 0.75, "Knight_Helmet": 0.18},
        HERO
        | {
            "attack": ("1H_Melee_Attack_Slice_Diagonal", 1.5),
            "ability_1": ("1H_Melee_Attack_Chop", 1.3),
            "ability_2": "Block",
        },
    ),
    "mage": (
        HEROES,
        "Mage",
        ("Mage_", "2H_Staff"),
        {},
        {},
        HERO
        | {
            "attack": ("Spellcast_Shoot", 1.6),
            "ability_1": ("Spellcast_Shoot", 1.2),
            "ability_2": ("Spellcast_Raise", 1.3),
        },
    ),
    "barbarian": (
        HEROES,
        "Barbarian",
        ("Barbarian_", "2H_Axe"),
        {},
        {},
        HERO | {"idle": "2H_Melee_Idle", "attack": ("2H_Melee_Attack_Chop", 1.4)},
    ),
    "skeleton": (
        SKELETONS,
        "Skeleton_Minion",
        ("Skeleton_",),
        {"handslot.r": "Skeleton_Blade", "handslot.l": "Skeleton_Shield_Small_A"},
        {"Skeleton_Minion_Cloak": 1.0, "Skeleton_Minion_Body": 0.35},
        UNDEAD | {"attack": ("1H_Melee_Attack_Chop", 1.4)},
    ),
    "skeleton_mage": (
        SKELETONS,
        "Skeleton_Mage",
        ("Skeleton_",),
        {"handslot.r": "Skeleton_Staff"},
        {},
        UNDEAD | {"attack": ("Spellcast_Shoot", 1.5)},
    ),
    "skeleton_warrior": (
        SKELETONS,
        "Skeleton_Warrior",
        ("Skeleton_",),
        {"handslot.r": "Skeleton_Axe"},
        {},
        UNDEAD | {"attack": ("2H_Melee_Attack_Slice", 1.2)},
    ),
}
DROP = ("1H_Sword_Offhand", "Barbarian_Round_Shield", "Skeleton_Mage_Hat")
TYPES = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


class Model:
    """A glTF file, either as one .glb or as .gltf next to its .bin."""

    def __init__(self, path: Path) -> None:
        data = path.read_bytes()
        if path.suffix == ".glb":
            size = struct.unpack("<I", data[12:16])[0]
            self.json, self.bin = json.loads(data[20 : 20 + size]), data[28 + size :]
        else:
            self.json = json.loads(data)
            self.bin = (path.parent / self.json["buffers"][0]["uri"]).read_bytes()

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

    def cut(self, start: float, end: float, pace: float) -> None:
        end = min(end, self.length)
        for track, (times, _) in self.tracks.items():
            kept = np.unique(
                np.concatenate([[start], times[(times > start) & (times < end)], [end]])
            )
            values = self.at(track, kept).astype(np.float32)
            self.tracks[track] = ((kept - start) / pace).astype(np.float32), values
        self.length = (end - start) / pace

    def only_changes(self) -> None:
        """What is left is the resting pose plus the difference to the first moment."""
        for (node, path), (times, values) in self.tracks.items():
            rest = np.array(self.nodes[node].get(path, REST[path]))
            if path == "rotation":
                back = values[0] * (-1, -1, -1, 1)
                values = np.array([turn(rest, turn(back, now)) for now in values])
            elif path == "scale":
                values = rest * values / values[0]
            else:
                values = rest + values - values[0]
            self.tracks[node, path] = times, values.astype(np.float32)


REST = {"translation": (0, 0, 0), "rotation": (0, 0, 0, 1), "scale": (1, 1, 1)}


def turn(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Two rotations, one after the other."""
    axis = a[3] * b[:3] + b[3] * a[:3] + np.cross(a[:3], b[:3])
    return np.append(axis, a[3] * b[3] - a[:3] @ b[:3])


def filmed(model: Model, name: str, clip: str | tuple[str, float]) -> Film:
    """A clip of the pack, made to keep the promises at the top of this file."""
    film = Film(model, clip if isinstance(clip, str) else clip[0])
    if name == "run":
        film.cut(0, film.length, 1 / film.stride())
    elif name == "hit":
        film.only_changes()
    elif isinstance(clip, tuple):
        start = max(film.blow() - LEAD * clip[1], 0.0)
        film.cut(start, start + LONGEST * clip[1], clip[1])
    return film


def matrix(node: dict) -> np.ndarray:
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


def daylight(points: np.ndarray, normals: np.ndarray, corners: np.ndarray) -> np.ndarray:
    """For each point, how much of the light from all around gets there past the parts near it."""
    many, reach = 96, 0.45
    y = 1 - 2 * (np.arange(many) + 0.5) / many
    turns, flat = np.arange(many) * 2.399963, np.sqrt(1 - y * y)
    rays = np.stack([flat * np.cos(turns), y, flat * np.sin(turns)], axis=1)
    a, b, c = (points[corners[:, i]] for i in range(3))
    middle = (a + b + c) / 3
    size = np.max([np.linalg.norm(corner - middle, axis=1) for corner in (a, b, c)], axis=0)
    free = np.ones(len(points))
    for i, (point, normal) in enumerate(zip(points, normals, strict=True)):
        start = point + normal * 0.004
        facing = rays @ normal
        ways, facing = rays[facing > 0.05], facing[facing > 0.05]
        near = np.linalg.norm(middle - start, axis=1) < reach + size
        e1, e2, s = b[near] - a[near], c[near] - a[near], start - a[near]
        # Where each ray meets the plane of each triangle, and whether that is inside of it.
        p = np.cross(ways[:, None], e2[None])
        det = (p * e1).sum(2)
        det[np.abs(det) < 1e-9] = np.inf
        q = np.cross(s, e1)
        u, v, far = (p * s).sum(2) / det, ways @ q.T / det, (q * e2).sum(1) / det
        met = (u >= 0) & (v >= 0) & (u + v <= 1) & (far > 1e-4) & (far < reach)
        first = np.where(met, far, reach).min(axis=1, initial=reach)
        free[i] = facing @ (first / reach) / facing.sum()
    return free


def cape(points: np.ndarray, bones: np.ndarray) -> np.ndarray:
    """How freely each point swings. What a hero has behind the back and below the shoulders is a
    cape, and what hangs on it."""
    behind = np.clip((-0.22 - points[:, 2]) / 0.15, 0, 1)
    below = np.clip((1.15 - points[:, 1]) / 0.85, 0, 1)
    return behind * below * np.isin(bones, ("chest", "spine", "hips"))


def own_parts(who: str) -> list[tuple[str, np.ndarray, np.ndarray]]:
    """What parts.py modelled for this character: a bone, its corners, and its triangles."""
    with np.load(Path(__file__).parent / "parts.npz") as store:
        many = len({name.split("/")[1] for name in store if name.startswith(f"{who}/")})
        return [
            (str(store[f"{who}/{i}/bone"]), store[f"{who}/{i}/rows"], store[f"{who}/{i}/faces"])
            for i in range(many)
        ]


def build(packs: Path, target: Path) -> str:
    pack, name, keep, weapons, dye, clips = CHARACTERS[target.stem]
    model = Model(packs / pack / "Characters/gltf" / f"{name}.glb")
    old = model.json
    nodes, skin = old["nodes"], old["skins"][0]
    joints = [nodes[j]["name"] for j in skin["joints"]]
    unbind = model.read(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
    parent = {child: i for i, node in enumerate(nodes) for child in node.get("children", ())}
    glow = {i for i, m in enumerate(old["materials"]) if m["name"] == "Glow"}
    parts: dict[str, list[np.ndarray]] = {
        key: [] for key in "position normal uv joint weight note".split()
    }
    faces, used = [], 0

    def add(source: Model, mesh: int, hand: tuple[int, np.ndarray] | None, share: float) -> None:
        """Take over a mesh. What is held in a hand moves with that one bone."""
        nonlocal used
        for piece in source.json["meshes"][mesh]["primitives"]:
            get = {k: source.read(v) for k, v in piece["attributes"].items()}
            place, normal = get["POSITION"].astype(float), get["NORMAL"].astype(float)
            count = len(place)
            if hand is None:
                joint, weight = get["JOINTS_0"], get["WEIGHTS_0"]
            else:
                bone, local = hand
                whole = np.linalg.inv(unbind[bone]) @ local
                place = place @ whole[:3, :3].T + whole[:3, 3]
                normal = normal @ np.linalg.inv(whole[:3, :3])
                normal /= np.linalg.norm(normal, axis=1, keepdims=True)
                joint, weight = np.zeros((count, 4), int), np.zeros((count, 4))
                joint[:, 0], weight[:, 0] = bone, 1.0
            shines = source is model and piece.get("material") in glow
            note = np.tile([1 - share, 0.0 if shines else 1.0, 1.0, 0.0], (count, 1))
            for key, values in zip(
                parts, (place, normal, get["TEXCOORD_0"], joint, weight, note), strict=True
            ):
                parts[key].append(values)
            faces.append(source.read(piece["indices"]).ravel().astype(np.uint32) + used)
            used += count

    for i, node in enumerate(nodes):
        title = node.get("name", "")
        if "mesh" not in node or not title.startswith(keep) or title in DROP:
            continue
        hand = None
        if "skin" not in node:
            hand = joints.index(nodes[parent[i]]["name"]), matrix(node)
        add(model, node["mesh"], hand, dye.get(title, 0.0))
    for bone, rows, corners in own_parts(target.stem):
        note = np.tile([1.0, 1.0, 1.0, 0.0], (len(rows), 1))
        note[:, 0] = rows[:, 8]
        joint, weight = np.zeros((len(rows), 4), int), np.zeros((len(rows), 4))
        joint[:, 0], weight[:, 0] = joints.index(bone), 1.0
        fields = (rows[:, :3], rows[:, 3:6], rows[:, 6:8], joint, weight, note)
        for key, values in zip(parts, fields, strict=True):
            parts[key].append(values)
        faces.append(corners + used)
        used += len(rows)
    for bone, weapon in weapons.items():
        add(
            Model(packs / pack / "Assets/gltf" / f"{weapon}.gltf"),
            0,
            (joints.index(bone), np.eye(4)),
            0.0,
        )

    whole = {key: np.concatenate(values) for key, values in parts.items()}
    corners = np.concatenate(faces)
    whole["note"][:, 2] = daylight(whole["position"], whole["normal"], corners.reshape(-1, 3))
    if pack == HEROES:
        hold = whole["joint"][np.arange(len(whole["joint"])), whole["weight"].argmax(1)]
        whole["note"][:, 3] = cape(whole["position"], np.array(joints)[hold])
    # Many bones only helped the animators. Those that move nothing here would cost time in every
    # frame, so only bones with weight stay, and the ones they hang on. Hands stay for later items.
    bones = {skin["joints"][j] for j in np.unique(whole["joint"][whole["weight"] > 0])}
    bones |= {skin["joints"][joints.index(f"handslot.{side}")] for side in "lr"}
    for bone in list(bones):
        while (bone := parent.get(bone, -1)) in skin["joints"]:
            bones.add(bone)
    kept_joints = [i for i, j in enumerate(skin["joints"]) if j in bones]
    number = np.zeros(len(joints), int)
    number[kept_joints] = np.arange(len(kept_joints))
    whole["joint"] = number[whole["joint"]] * (whole["weight"] > 0)

    # Everything else that was drawn goes as well.
    idle = set(skin["joints"]) - bones
    left = [i for i, node in enumerate(nodes) if "mesh" not in node and i not in idle]
    now = {old_index: i for i, old_index in enumerate(left)}
    fresh = []
    for i in left:
        node = {k: v for k, v in nodes[i].items() if k != "children"}
        children = [now[c] for c in nodes[i].get("children", ()) if c in now]
        fresh.append(node | ({"children": children} if children else {}))
    fresh.append({"name": "Body", "mesh": 0, "skin": 0})
    rig = now[next(i for i, node in enumerate(nodes) if node.get("name") == "Rig")]
    fresh[rig]["children"] = [*fresh[rig].get("children", ()), len(fresh) - 1]

    out, views, accessors = bytearray(), [], []

    def store(values: bytes, target_kind: int | None = None) -> int:
        out.extend(b"\0" * (-len(out) % 4))
        view = {"buffer": 0, "byteOffset": len(out), "byteLength": len(values)}
        views.append(view | ({"target": target_kind} if target_kind else {}))
        out.extend(values)
        return len(views) - 1

    def accessor(
        values: np.ndarray, shape: str, limits: bool = False, target_kind: int | None = None
    ) -> int:
        code = next(code for code, kind in TYPES.items() if kind == values.dtype)
        made = {
            "bufferView": store(values.tobytes(), target_kind),
            "componentType": code,
            "count": len(values),
            "type": shape,
        }
        if limits:
            made |= {"min": values.min(0).tolist(), "max": values.max(0).tolist()}
        accessors.append(made)
        return len(accessors) - 1

    f32 = np.float32
    attributes = {
        "POSITION": accessor(whole["position"].astype(f32), "VEC3", True, 34962),
        "NORMAL": accessor(whole["normal"].astype(f32), "VEC3", False, 34962),
        "TEXCOORD_0": accessor(whole["uv"].astype(f32), "VEC2", False, 34962),
        "JOINTS_0": accessor(whole["joint"].astype(np.uint8), "VEC4", False, 34962),
        "WEIGHTS_0": accessor(whole["weight"].astype(f32), "VEC4", False, 34962),
        "COLOR_0": accessor(whole["note"].astype(f32), "VEC4", False, 34962),
    }
    piece = {
        "attributes": attributes,
        "material": 0,
        "indices": accessor(corners.reshape(-1, 1), "SCALAR", False, 34963),
    }
    films = []
    for title, clip in clips.items():
        tracks = {t: v for t, v in filmed(model, title, clip).tracks.items() if t[0] in now}
        films.append(
            {
                "name": title,
                "channels": [
                    {"sampler": i, "target": {"node": now[node], "path": path}}
                    for i, (node, path) in enumerate(tracks)
                ],
                "samplers": [
                    {
                        "input": accessor(times.reshape(-1, 1), "SCALAR", True),
                        "output": accessor(values, "VEC4" if path == "rotation" else "VEC3"),
                    }
                    for (_, path), (times, values) in tracks.items()
                ],
            }
        )
    material = next(m for i, m in enumerate(old["materials"]) if i not in glow)
    image = old["images"][
        old["textures"][material["pbrMetallicRoughness"]["baseColorTexture"]["index"]]["source"]
    ]
    made = {
        "asset": {"version": "2.0", "generator": "NEXUS characters.py, from KayKit (CC0)"},
        "scene": 0,
        "scenes": [{"nodes": [now[n] for n in old["scenes"][0]["nodes"] if n in now]}],
        "nodes": fresh,
        "meshes": [{"name": target.stem, "primitives": [piece]}],
        "skins": [
            {
                "joints": [now[skin["joints"][j]] for j in kept_joints],
                "inverseBindMatrices": accessor(
                    model.read(skin["inverseBindMatrices"])[kept_joints], "MAT4"
                ),
            }
        ],
        "materials": [
            {
                "name": "skin",
                "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0},
            }
        ],
        "textures": [{"source": 0}],
        "images": [
            {
                "name": "skin",
                "mimeType": image["mimeType"],
                "bufferView": store(model.view(image["bufferView"])),
            }
        ],
        "animations": films,
        "accessors": accessors,
        "bufferViews": views,
    }
    out.extend(b"\0" * (-len(out) % 4))
    made["buffers"] = [{"byteLength": len(out)}]
    text = json.dumps(made, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    target.write_bytes(
        struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(out))
        + struct.pack("<II", len(text), 0x4E4F534A)
        + text
        + struct.pack("<II", len(out), 0x004E4942)
        + bytes(out)
    )
    return (
        f"{target.name}: {len(corners) // 3} triangles, {len(bones)} bones, {len(out) // 1000} kB"
    )


if __name__ == "__main__":
    for who in sys.argv[2:] or CHARACTERS:
        print(build(Path(sys.argv[1]), Path(__file__).parent / "characters" / f"{who}.glb"))
