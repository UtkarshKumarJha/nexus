"""Builds the files in characters/ from the original packs: python characters.py PACKS

PACKS is a folder with the two KayKit character packs named in README.md. A character comes there in
9 to 15 parts and with up to 95 animations. Here it becomes one mesh with its weapon in its hand,
which the graphics card draws in one go, and only the animations that the client plays.

The colour of each vertex is a note for figure.gdshader. Red: 1 minus the share of team colour that
this part gets, whatever its own colour. Green: 0 for eyes that glow.
"""

import json
import struct
import sys
from pathlib import Path

import numpy as np

HEROES = "KayKit-Character-Pack-Adventures-1.0/addons/kaykit_character_pack_adventures"
SKELETONS = "KayKit-Character-Pack-Skeletons-1.0/addons/kaykit_character_pack_skeletons"
MARCH = ("Idle_Combat", "Walking_D_Skeletons", "Death_C_Skeletons")
RUN = ("Idle", "Running_A", "Death_A")

# target: pack, model, names of the parts to keep, weapons from other files, dye, animations
CHARACTERS = {
    "ranger": (
        HEROES,
        "Rogue_Hooded",
        ("Rogue_", "2H_Crossbow"),
        {},
        {},
        (*RUN, "2H_Ranged_Shoot", "Throw", "Dodge_Forward"),
    ),
    "knight": (
        HEROES,
        "Knight",
        ("Knight_", "1H_Sword", "Badge_Shield"),
        {},
        {"Knight_Body": 0.6, "Badge_Shield": 0.75, "Knight_Helmet": 0.18},
        (*RUN, "1H_Melee_Attack_Slice_Diagonal", "1H_Melee_Attack_Chop", "Block"),
    ),
    "mage": (
        HEROES,
        "Mage",
        ("Mage_", "2H_Staff"),
        {},
        {},
        (*RUN, "Spellcast_Shoot", "Spellcast_Raise"),
    ),
    "barbarian": (
        HEROES,
        "Barbarian",
        ("Barbarian_", "2H_Axe"),
        {},
        {},
        ("2H_Melee_Idle", "Running_A", "Death_A", "2H_Melee_Attack_Chop"),
    ),
    "skeleton": (
        SKELETONS,
        "Skeleton_Minion",
        ("Skeleton_",),
        {"handslot.r": "Skeleton_Blade", "handslot.l": "Skeleton_Shield_Small_A"},
        {"Skeleton_Minion_Cloak": 1.0, "Skeleton_Minion_Body": 0.35},
        (*MARCH, "1H_Melee_Attack_Chop"),
    ),
    "skeleton_mage": (
        SKELETONS,
        "Skeleton_Mage",
        ("Skeleton_",),
        {"handslot.r": "Skeleton_Staff"},
        {},
        (*MARCH, "Spellcast_Shoot"),
    ),
    "skeleton_warrior": (
        SKELETONS,
        "Skeleton_Warrior",
        ("Skeleton_",),
        {"handslot.r": "Skeleton_Axe"},
        {},
        (*MARCH, "2H_Melee_Attack_Slice"),
    ),
}
DROP = ("1H_Sword_Offhand", "Barbarian_Round_Shield")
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


def build(packs: Path, target: Path) -> str:
    pack, name, keep, weapons, dye, animations = CHARACTERS[target.stem]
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
            note = np.tile([1 - share, 0.0 if shines else 1.0, 1.0, 1.0], (count, 1))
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
    for bone, weapon in weapons.items():
        add(
            Model(packs / pack / "Assets/gltf" / f"{weapon}.gltf"),
            0,
            (joints.index(bone), np.eye(4)),
            0.0,
        )

    whole = {key: np.concatenate(values) for key, values in parts.items()}
    # Many bones only helped the animators. Those that move nothing here would cost time in every
    # frame, so only bones with weight stay, and the ones they hang on.
    bones = {skin["joints"][j] for j in np.unique(whole["joint"][whole["weight"] > 0])}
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
    corners = np.concatenate(faces)
    piece = {
        "attributes": attributes,
        "material": 0,
        "indices": accessor(corners.reshape(-1, 1), "SCALAR", False, 34963),
    }
    films = []
    for film in old["animations"]:
        if film["name"] not in animations:
            continue
        kept = [c for c in film["channels"] if c["target"]["node"] in now]
        samplers = [film["samplers"][c["sampler"]] for c in kept]
        films.append(
            {
                "name": film["name"],
                "channels": [
                    {"sampler": i, "target": {**c["target"], "node": now[c["target"]["node"]]}}
                    for i, c in enumerate(kept)
                ],
                "samplers": [
                    {
                        **s,
                        "input": accessor(model.read(s["input"]), "SCALAR", True),
                        "output": accessor(
                            model.read(s["output"]), old["accessors"][s["output"]]["type"]
                        ),
                    }
                    for s in samplers
                ],
            }
        )
    assert len(films) == len(animations), (target.stem, [film["name"] for film in films])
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
    for who in CHARACTERS:
        print(build(Path(sys.argv[1]), Path(__file__).parent / "characters" / f"{who}.glb"))
