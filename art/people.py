"""The characters of NEXUS, dressed and armed. See README.md for the two free sources.

blender -b --python people.py -- BODY CLIPS look FOLDER NAME [CLIP:SECOND ...]     test pictures
blender -b --python people.py -- BODY CLIPS make FOLDER NAME [PIXELS SAMPLES]      for the game
"""

import math
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from bastion import bastion
from body import NAMES, Body, Clip, Mover, posed, turned
from creatures import mossback, warden
from figure import Film, drop_hidden, export, one_mesh, pack, painted, refilm, sky
from finish import save
from forge import mesh, paint, studio
from kestrel import kestrel
from minions import acolyte, bulwark, guard, veteran
from tailor import UP, Outfit, unit
from wardrobe import MACRO, PAINTS, dressed_as
from willow import willow

SHAPES = {
    "kestrel": {
        MACRO + "caucasian-male-young": 1.0,
        MACRO + "universal-male-young-averagemuscle-averageweight": 0.7,
        MACRO + "universal-male-young-maxmuscle-averageweight": 0.3,
    },
    "bastion": {
        MACRO + "caucasian-male-young": 1.0,
        MACRO + "universal-male-young-maxmuscle-averageweight": 0.6,
        MACRO + "universal-male-young-maxmuscle-maxweight": 0.4,
    },
    "willow": {
        MACRO + "caucasian-female-young": 1.0,
        MACRO + "universal-female-young-averagemuscle-averageweight": 1.0,
    },
    "mossback": {
        MACRO + "caucasian-male-young": 1.0,
        MACRO + "universal-male-young-maxmuscle-averageweight": 0.4,
        MACRO + "universal-male-young-maxmuscle-maxweight": 0.6,
    },
    "warden": {
        MACRO + "caucasian-male-young": 1.0,
        MACRO + "universal-male-young-maxmuscle-averageweight": 1.0,
    },
    "guard": {
        MACRO + "caucasian-male-young": 1.0,
        MACRO + "universal-male-young-maxmuscle-averageweight": 1.0,
    },
    "acolyte": {
        MACRO + "caucasian-male-young": 1.0,
        MACRO + "universal-male-young-averagemuscle-averageweight": 1.0,
    },
}
SHAPES["veteran"] = SHAPES["bulwark"] = SHAPES["guard"]
WHO = {
    "kestrel": kestrel, "bastion": bastion, "willow": willow, "guard": guard, "acolyte": acolyte,
    "mossback": mossback, "warden": warden, "veteran": veteran, "bulwark": bulwark,
}  # fmt: skip


AIM = -0.283  # the source shoots this far to the left
SMASH = -0.98  # and the hammer comes down there
# How far the legs swing in a run, against the source. Whoever covers much more ground with a stride
# than their own height seems to float, because the game sets the speed.
STEPS = {"kestrel": 0.72, "bastion": 0.7, "willow": 0.8, "mossback": 0.75}
# Hit, down on the knees and flat on the ground. The source takes over four seconds for that, but in
# the game a body sinks into the ground after two seconds of the clip.
KNEES = [("death-a", 0.1, 0.4, 0.2), ("death-a", 1.4, 2.3, 0.45), ("death-a", 3.0, 4.2, 0.65)]
# The clips of the game, see Film. idle, run, cheer and recall repeat. An attack begins right at
# its blow and ends with the arm drawn back, held for the next one a second later. Whoever has an
# attack_2 strikes in turns.
# An ultimate of Bastion begins with the leap and strikes when it lands.
SLASH = [("sword-regular-a", 0.0, 0.08, 0.37), ("sword-regular-a", 0.08, 0.10, 0.35)]
BACKHAND = [("sword-regular-b", 0.0, 0.08, 0.37), ("sword-regular-b", 0.08, 0.10, 0.35)]
CHOP = [("sword-attack", 0.05, 0.37, 0.37), ("sword-attack", 0.37, 0.39, 0.35)]
THROW = [("knife-throw", 0.0, 0.17, 0.37), ("knife-throw", 0.17, 0.19, 0.35)]
SWEEP = [("one-hand-slash-combo", 0.55, 0.75, 0.37), ("one-hand-slash-combo", 0.75, 0.78, 0.35)]
CLIPS = {
    "kestrel": {
        "idle": [("one-hand-weapon-idle", 0, None, None)],
        "run": [("polearm-run", 0, None, None)],
        "cheer": [("victory-fist-pump", 0, None, None)],
        "death": [("death-d", 0, 0.9, 0.45), ("death-d", 0.9, None, 1.1)],
        "hit": [("hit-chest", 0, None, None)],
        "attack": [
            ("bow-pull-hold", 0.5, 0.5, 0.05, AIM, (0, 9)),
            ("bow-release", 0, 0.2, 0.2, AIM),
            ("bow-pull", 0.28, 1.25, 0.5, AIM, (0.34, 9)),
            ("bow-pull-hold", 0.5, 0.52, 0.35, AIM, (0, 9)),
        ],
        "ability_1": [
            ("bow-pull-hold", 0.5, 0.5, 0.05, AIM, (0, 9)),
            ("bow-release", 0, 0.5, 0.5, AIM),
        ],
        "ability_2": [("roll", 0.1, 1.5, 0.5)],
        "ultimate": [("cheer-two-arms", 0.3, 1.2, 0.8)],
        "heal": [("spell-simple-shoot", 0.1, 0.9, 0.7)],
        "recall": [("levitate-idle", 0, None, None)],
    },
    "bastion": {
        "idle": [("idle-shield", 0, None, None)],
        "run": [("run-female", 0, None, None)],
        "cheer": [("victory-fist-pump", 0, None, None)],
        "death": [("death-c", 0, None, None)],
        "hit": [("hit-chest", 0, None, None)],
        "attack": [("sword-regular-a", 0.24, 0.42, 0.4), *BACKHAND],
        "attack_2": [("sword-regular-b", 0.24, 0.54, 0.4), *SLASH],
        "ability_1": [
            ("sword-attack", 0.62, 0.66, 0.2, SMASH),
            ("sword-attack", 0.66, 1.1, 0.55, SMASH),
        ],
        "ability_2": [("shield-dash-rm", 0.17, 0.6, 0.15), ("shield-dash-rm", 0.6, 1.08, 0.75)],
        "ultimate": [
            ("sword-attack", 0.2, 0.62, 0.6, SMASH),
            ("sword-attack", 0.62, 1.1, 0.55, SMASH),
        ],
        "heal": [("cheer-two-arms", 0.5, 1.2, 0.7)],
        "recall": [("levitate-idle", 0, None, None)],
    },
    "willow": {
        "idle": [("polearm-idle", 0, None, None)],
        "run": [("polearm-run", 0, None, None)],
        "cheer": [("cheer-one-arms", 0, None, None)],
        "death": [("death-b", 0, None, None)],
        "hit": [("hit-head", 0, None, None)],
        "attack": [
            ("knife-throw", 0.34, 0.85, 0.4),
            *SWEEP,
        ],
        "attack_2": [("one-hand-slash-combo", 0.95, 1.3, 0.4), *THROW],
        "ability_1": [("spear-thrust", 0.54, 0.58, 0.15), ("spear-thrust", 0.58, 1.1, 0.5)],
        "ability_2": [("cheer-two-arms", 0.5, 1.2, 0.8)],
        "ultimate": [("two-hand-blast", 0.2, 1.2, 0.8)],
        "heal": [("cheer-one-arms", 0.3, 1.0, 0.7)],
        "recall": [("levitate-idle", 0, None, None)],
    },
    "mossback": {
        "idle": [("idle-a", 0, None, None)],
        "run": [("run-female", 0, None, None)],
        "cheer": [("victory", 0, None, None)],
        "death": KNEES,
        "hit": [("hit-chest", 0, None, None)],
        "attack": [("sword-attack", 0.46, 1.0, 0.4), *SLASH],
        "attack_2": [("sword-regular-a", 0.24, 0.42, 0.4), *CHOP],
    },
    "warden": {
        "idle": [("polearm-idle", 0, None, None)],
        "run": [("walk", 0, None, None)],
        "cheer": [("victory", 0, None, None)],
        "death": [("death-c", 0, None, None)],
        "hit": [("hit-head", 0, None, None)],
        "attack": [("sword-regular-a", 0.24, 0.42, 0.4), *BACKHAND],
        "attack_2": [("sword-regular-b", 0.24, 0.54, 0.4), *SLASH],
    },
    "guard": {
        "idle": [("idle-shield", 0, None, None)],
        "run": [("run-female", 0, None, None)],
        "cheer": [("victory", 0, None, None)],
        "death": KNEES,
        "hit": [("hit-chest", 0, None, None)],
        "attack": [("sword-attack", 0.46, 1.0, 0.4), *SLASH],
        "attack_2": [("sword-regular-a", 0.24, 0.42, 0.4), *CHOP],
    },
    "acolyte": {
        "idle": [("polearm-idle", 0, None, None)],
        "run": [("polearm-run", 0, None, None)],
        "cheer": [("cheer-one-arms", 0, None, None)],
        "death": [("death-b", 0, None, None)],
        "hit": [("hit-head", 0, None, None)],
        "attack": [
            ("spear-throw", 0.66, 1.0, 0.33),
            ("spear-throw", 0.0, 0.33, 0.42),
            ("spear-throw", 0.33, 0.35, 0.35),
        ],
    },
}
# No two kinds of soldier fall alike.
CLIPS["veteran"] = CLIPS["guard"] | {"death": [("death-b", 0.15, 1.7, 1.45)]}
CLIPS["bulwark"] = CLIPS["guard"] | {"death": [("death-c", 0, None, None)]}


def dress(who: str, source: Path, clips: Path) -> tuple[Outfit, Mover]:
    body = Body(source, SHAPES[who])
    mover = Mover(clips / "rest-pose.glb", body)
    turns, places = mover.move(Clip(clips / "bow-pull-hold.glb"), np.array([0.5]))
    left, right = (NAMES.index(f"handslot.{s}") for s in "lr")
    way = unit(places[0, left] - places[0, right])
    side = unit(np.cross(way, UP + 0.25 * np.cross(way, UP)))
    frame = np.stack([way, np.cross(side, way), side], 1)
    outfit = Outfit(body)
    WHO[who](outfit, {"bow": turns[0, left].T @ frame})
    for part in outfit.parts:  # soles are thicker than feet
        part["points"][:, 1] = np.maximum(part["points"][:, 1], 0.0)
    return outfit, mover


def flat(p: np.ndarray) -> np.ndarray:
    """From the game's axes to Blender's."""
    return np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1)


def unflat(p: np.ndarray) -> np.ndarray:
    return np.stack([p[:, 0], p[:, 2], -p[:, 1]], 1)


COATS: dict[str, bpy.types.Material] = {}


def show(outfit: Outfit, points: list[np.ndarray], shift: np.ndarray) -> None:
    for part, spots in zip(outfit.parts, points, strict=True):
        name = part["paint"]
        mesh(name, flat(spots + shift), part["faces"], coat(name), **part["fields"])


def coat(name: str) -> bpy.types.Material:
    if name not in COATS:
        shader, numbers, bump, metal, glow = PAINTS[name]
        COATS[name] = paint(shader, bump=bump, metal=metal, glow=0.6 * glow, **numbers)
    return COATS[name]


def make(who: str, source: Path, clips: Path, folder: Path, pixels: int, samples: int) -> None:
    studio(8, samples)
    hero = dressed_as(who)
    outfit, mover = dress(hero, source, clips)
    for part in outfit.parts:
        coat(part["paint"])
    notes = {name: (PAINTS[name][3], PAINTS[name][4]) for name in COATS}
    thing = one_mesh(outfit.parts, COATS, notes, flat)
    many = drop_hidden(thing)
    pack(thing)
    sky()
    save(folder / f"{who}.webp", painted(thing, pixels, samples), 92)
    if who != hero:  # the body is the same, down to where each part is in the picture
        return
    films, string = filming(who, outfit, mover, clips)
    print(
        "made",
        export(thing, folder / f"{who}.glb", outfit.body.joints, films, unflat, string),
        many,
    )


def filming(
    who: str, outfit: Outfit, mover: Mover, clips: Path
) -> tuple[dict[str, Film], tuple | None]:
    films = {title: Film(mover, clips, scenes) for title, scenes in CLIPS[who].items()}
    films["run"].close()
    films["run"].shorten(outfit.body.joints, STEPS.get(who, 1.0))
    films["run"].stride()
    for title in {"cheer", "recall"} & films.keys():
        films[title].loop()
    films["hit"].added = True
    return films, (outfit.string, outfit.fingers) if hasattr(outfit, "string") else None


def count(outfit: Outfit) -> dict[str, int]:
    """Triangles by material, the most first."""
    found: dict[str, int] = {}
    for part in outfit.parts:
        many = sum(len(f) * (f.shape[1] - 2) for f in part["faces"])
        found[part["paint"]] = found.get(part["paint"], 0) + many
    return {"all": sum(found.values())} | dict(sorted(found.items(), key=lambda x: -x[1]))


def look(who: str, source: Path, clips: Path, folder: Path, poses: list[str]) -> None:
    """Test pictures: how he was dressed from three sides, then poses, as the game sees them."""
    studio(5, 8)
    outfit, mover = dress(dressed_as(who), source, clips)
    print(who, count(outfit))
    where = 0.0
    for angle in (0.0, 0.9, 2.5):
        turn = turned(UP, angle)
        show(outfit, [p["points"] @ turn.T for p in outfit.parts], np.array([where, 0, 0]))
        where += 1.35
    for pose in poses:
        name, second = pose.split(":")
        turns, places = mover.move(Clip(clips / f"{name}.glb"), np.array([float(second)]))
        spots = [
            posed(p["points"], p["weights"], outfit.body.joints, turns[0], places[0])
            for p in outfit.parts
        ]
        turn = turned(UP, 0.6)
        show(outfit, [p @ turn.T for p in spots], np.array([where, 0, 0]))
        where += 1.35
    scene = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=60)
    floor = bpy.data.materials.new("floor")
    floor.use_nodes = True
    floor.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (
        0.16,
        0.16,
        0.15,
        1,
    )
    bpy.context.object.data.materials.append(floor)
    scene.world = bpy.data.worlds.new("sky")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.66, 0.85, 1)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.color, sun.data.angle = 3.6, (1.0, 0.9, 0.76), 0.05
    from mathutils import Vector

    sun.rotation_euler = Vector((-0.5, -0.65, 0.86)).to_track_quat("Z", "Y").to_euler()
    scene.collection.objects.link(sun)
    camera = scene.camera
    pitch = 0.62
    camera.rotation_euler = (math.pi / 2 - pitch, 0, 0)
    camera.location = Vector(
        ((where - 1.35) / 2, -40 * math.cos(pitch), 0.88 + 40 * math.sin(pitch))
    )
    wide, high = where + 0.1, 2.45
    camera.data.ortho_scale = max(wide, high)
    scene.render.resolution_x, scene.render.resolution_y = round(wide * 330), round(high * 330)
    scene.view_settings.view_transform = "AgX"
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(folder / f"{who}.png")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    source_, clips_, what, *rest = sys.argv[sys.argv.index("--") + 1 :]
    if what == "look":
        look(rest[1], Path(source_), Path(clips_), Path(rest[0]), rest[2:])
    elif what == "make":
        pixels_, samples_ = (int(n) for n in (rest[2:] or (1024, 48)))
        make(rest[1], Path(source_), Path(clips_), Path(rest[0]), pixels_, samples_)
    elif what == "move":  # only the movements, for bodies that are finished
        for who_ in rest[1:]:
            worn, way = dress(who_, Path(source_), Path(clips_))
            made = filming(who_, worn, way, Path(clips_))
            print("moved", refilm(Path(rest[0]) / f"{who_}.glb", worn.body.joints, *made))
