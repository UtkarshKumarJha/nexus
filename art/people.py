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
from body import NAMES, Body, Clip, Mover, posed, turned
from figure import Film, drop_hidden, export, one_mesh, pack, painted, sky
from finish import save
from forge import mesh, noise, paint, smooth, studio, tube
from tailor import AHEAD, UP, Outfit, folds, normals, thinned, unit, unrolled

LEGS = tuple(f"{b}.{s}" for b in ("upperleg", "lowerleg", "foot", "toes") for s in "lr")
ARMS = tuple(f"{b}.{s}" for b in ("upperarm", "lowerarm", "hand") for s in "lr")
TRUNK = ("hips", "spine", "chest", "shoulder.l", "shoulder.r", "neck")
MACRO = "macrodetails/"
BRASS, STEEL, DARK = (0.80, 0.52, 0.22), (0.56, 0.58, 0.62), (0.16, 0.165, 0.18)

# Materials: a shader of paint.osl with its numbers, how deep its relief is, metal or not, its glow.
PAINTS = {
    "leather": ("hide", {}, 0.0015, 0, 0),
    "boots": (
        "hide",
        {"dark": (0.026, 0.018, 0.013), "bright": (0.105, 0.066, 0.042)},
        0.0015,
        0,
        0,
    ),
    "glove": (
        "hide",
        {"dark": (0.030, 0.021, 0.015), "bright": (0.12, 0.076, 0.048), "seam": 0.0},
        0.0015,
        0,
        0,
    ),
    "trousers": ("weave", {"thread": (0.075, 0.068, 0.060), "dye": 0.12}, 0.001, 0, 0),
    "shirt": ("weave", {"thread": (0.13, 0.12, 0.105), "dye": 0.15}, 0.001, 0, 0),
    "cloth": ("weave", {"band": 1.0}, 0.001, 0, 0),
    "scarf": ("weave", {}, 0.001, 0, 0),
    "brass": ("steel", {"tint": BRASS, "dirt": (0.07, 0.040, 0.016)}, 0.001, 1, 0),
    "steel": ("steel", {"tint": STEEL}, 0.001, 1, 0),
    "blackened": ("steel", {"tint": DARK, "worked": 0.6}, 0.001, 1, 0),
    "feather": ("plume", {}, 0.0006, 0, 0),
    "down": ("plume", {"tip": 0.55, "bars": 3.0}, 0.0006, 0, 0),
    "crest": ("plume", {"tip": 0.30, "bars": 4.0}, 0.0006, 0, 0),
    "flight": ("plume", {"tip": 0.70, "bars": 9.0}, 0.0006, 0, 0),
    "skin": ("flesh", {}, 0.0004, 0, 0),
    "eye": ("eyes", {}, 0, 0, 0),
    "wood": ("shaft", {}, 0.0008, 0, 0),
    "string": ("plain", {"one": (0.7, 0.66, 0.55), "two": (0.5, 0.46, 0.36)}, 0, 0, 0),
    "gem": ("gem", {}, 0, 0, 1),
}


def ring(turns: np.ndarray, axis: np.ndarray, size: float) -> np.ndarray:
    side = unit(np.cross(axis, AHEAD if abs(axis[2]) < 0.9 else UP))
    return size * (np.cos(turns)[:, None] * side + np.sin(turns)[:, None] * np.cross(axis, side))


def pipe(o: Outfit, coat: str, line, radius, bone=None, sides=8, **fields) -> None:
    line = np.asarray(line, dtype=float)
    points, faces, way = tube(line, np.broadcast_to(radius, len(line)), sides)
    flat = unrolled(points.reshape(len(line), sides, 3), ring=True)
    o.add(coat, points, faces, bone, uv=flat, cell=np.stack([way, way * 0, way * 0], 1), **fields)


def tab(o: Outfit, coat: str, sides, top, length, flare, columns, rows=5, lift=0.02, cut=None, **f):
    """A piece of a skirt between two angles: 0 is ahead, positive to the left."""
    angles = np.linspace(*sides, columns)
    net = []
    for s in np.linspace(0, 1, rows):
        long = length * (1.0 if cut is None else cut(np.linspace(-1, 1, columns)))
        y = top - length * s
        reach, front, side = o.hull(np.array([0, y, 0]), UP, angles, ("hips", "spine", *LEGS))
        first = reach if s == 0 else first  # noqa: F821
        reach = np.maximum(reach, first * 0.97) + lift + flare * s**1.3
        reach = reach + 0.012 * s * np.sin(angles * 9 + 1.3)
        row = np.cos(angles)[:, None] * front + np.sin(angles)[:, None] * side
        net.append(row * reach[:, None] + np.stack([0 * angles, top - long * s, 0 * angles], 1))
    net = np.array(net)
    x, s = net[..., 0].ravel(), np.repeat(np.linspace(0, 1, rows), columns)
    table = np.zeros((rows * columns, len(NAMES)))
    left, pull = smooth(-0.09, 0.09, x), 0.85 * smooth(0, 0.8, s)
    table[:, NAMES.index("hips")] = 1 - pull
    table[:, NAMES.index("upperleg.l")] = pull * left
    table[:, NAMES.index("upperleg.r")] = pull * (1 - left)
    across = np.abs(np.linspace(-1, 1, columns)) * abs(sides[1] - sides[0]) * 0.09
    border = np.minimum(
        abs(sides[1] - sides[0]) * 0.09 - across[None],
        (1 - np.linspace(0, 1, rows)[:, None]) * length,
    )
    o.sheet(coat, net, table, edge=border, **f)


def outline(points: np.ndarray) -> np.ndarray:
    """The hull of flat points, in order."""
    order = sorted(map(tuple, points.round(4)))

    def half(row):
        made = []
        for p in row:
            while len(made) > 1:
                (ax, ay), (bx, by) = np.subtract(made[-1], made[-2]), np.subtract(p, made[-2])
                if ax * by - ay * bx > 0:
                    break
                made.pop()
            made.append(p)
        return made[:-1]

    return np.array(half(order) + half(order[::-1]))


def bare(o: Outfit, coat: str, bone: str, share: float, lift: float = 0.0, keep=None) -> None:
    """A part of the body itself: a face, or hands in gloves."""
    lead = o.body.weights[:, NAMES.index(bone)] > 0.5
    faces = o.bare[lead[o.bare].any(1)]
    if keep is not None:
        faces = faces[keep(o.body.points)[faces].all(1)]
    points, corners = thinned(o.body.points, faces, share)
    points = points + normals(points, [corners]) * lift
    o.add(coat, points, corners, bone)


def boots(o: Outfit, coat: str, height: float, lift: float = 0.014) -> None:
    o.shell(
        coat,
        lambda p: height - p[:, 1],
        lambda p: lift + 0.6 * folds(p, 7, 0.006),
        soften=2,
        thin=0.6,
    )
    for side in "lr":
        lead = np.isin(o.leader, (f"foot.{side}", f"toes.{side}")) & (o.dense[:, 1] < 0.06)
        shape = outline(o.dense[lead][:, (0, 2)])
        middle = shape.mean(0)
        shape = (
            middle
            + (shape - middle) * (1 + 0.016 / np.linalg.norm(shape - middle, axis=1))[:, None]
        )
        n = len(shape)
        rings = [np.insert(shape, 1, y, 1) for y in (0.0, 0.022)]
        index = np.arange(n)
        band = np.stack([index, index + n, np.roll(index, -1) + n, np.roll(index, -1)], 1)
        ahead = shape[:, 1] > o.joint[f"toes.{side}"][2]
        table = np.zeros((2 * n, len(NAMES)))
        table[:, NAMES.index(f"foot.{side}")] = np.tile(~ahead, 2)
        table[:, NAMES.index(f"toes.{side}")] = np.tile(ahead, 2)
        o.add("boots", np.concatenate(rings), band, table)


def hood(o: Outfit, coat: str, rings, drop: float = -0.6, columns: int = 15) -> np.ndarray:
    """Cloth over the head. A ring is: height and depth of its top, half its width, height and
    depth of its lower ends."""
    turn = np.linspace(drop, math.pi - drop, columns)
    part = (np.sin(turn) - math.sin(drop)) / (1 - math.sin(drop))
    net = []
    for high, far, wide, low, near in rings:
        net.append(
            np.stack(
                [wide * np.cos(turn), low + (high - low) * part, near + (far - near) * part], 1
            )
        )
    net = np.array(net)
    flat = net.reshape(-1, 3)
    flat = flat + unit(flat - [0, 1.68, 0]) * (folds(flat, 8, 0.007, seed=3))[:, None]
    net = flat.reshape(net.shape)
    table = np.zeros((len(flat), len(NAMES)))
    head = smooth(1.50, 1.60, flat[:, 1])
    table[:, NAMES.index("head")] = head
    table[:, NAMES.index("chest")] = 1 - head
    rows = len(rings)
    edge = np.repeat(np.linspace(0, 0.25, rows), columns).reshape(rows, columns)
    o.sheet(coat, net[:, ::-1], table, edge=edge, back=0.007)
    rim = net[0] + [0, 0, 0.002]
    front = np.concatenate([rim, rim])
    front[columns:] = net[0] - unit(net[0] - [0, 1.68, net[0].mean(0)[2]]) * 0.007
    index = np.arange(columns - 1)
    band = np.stack([index, index + columns, index + columns + 1, index + 1], 1)
    o.add(
        coat,
        front,
        np.concatenate([band, band[:, ::-1]]),
        np.tile(table[:columns], (2, 1)),
        edge=0.0,
    )
    return net


def above(o: Outfit, x: float, z: float) -> float:
    """How high the shoulders are at this spot."""
    far = np.hypot(o.dense[:, 0] - x, o.dense[:, 2] - z)
    near = o.dense[(far < 0.045) & ~np.isin(o.leader, ("head", "neck"))]
    return float(near[:, 1].max()) if len(near) else 0.0


def mantle(o: Outfit, rows, coat: str = "down", seed: int = 1) -> None:
    """Feathers around the shoulders. A row is: distance from the neck, length, width, how many."""
    chance = np.random.default_rng(seed)
    for k, (near, length, width, many) in enumerate(rows):
        for i in range(many):
            a = 2 * math.pi * (i + 0.5 * (k % 2)) / many
            way = np.array([1.28 * math.sin(a), 0, 0.92 * math.cos(a)])
            root, tip = way * near, way * (near + length)
            root[1] = max(above(o, root[0], root[2]), 1.46) + 0.012 + 0.010 * k
            high = above(o, tip[0], tip[2])
            tip[1] = max(high + 0.022, root[1] - 0.85 * length)
            down = unit(tip - root)
            out = np.cross(np.cross(down, UP), down)
            o.feather(
                coat,
                root,
                down + chance.normal(0, 0.05, 3),
                out,
                length * chance.uniform(0.9, 1.12),
                width, 0.10, tone=chance.random(), rows=4,
            )  # fmt: skip


# --------------------------------------------------------------------------------------- weapons


def bow(o: Outfit, place: np.ndarray, turn: np.ndarray) -> None:
    """`turn` brings x to the target and y along the bow. The string hangs on handslot.r."""

    def at(p):
        return np.asarray(p, dtype=float) @ turn.T + place

    for s in (-1, 1):
        line = o.bend(
            [(0.0, 0, 0), (0.015, 0.10 * s, 0), (-0.02, 0.30 * s, 0), (-0.13, 0.52 * s, 0),
             (-0.20, 0.66 * s, 0), (-0.17, 0.76 * s, 0)], 13,
        )  # fmt: skip
        wide = np.interp(
            np.linspace(0, 1, 13), [0, 0.12, 0.3, 0.8, 1], [0.017, 0.020, 0.024, 0.013, 0.006]
        )
        points, faces, way = tube(line, wide, 6)
        spine = np.repeat(line, 6, 0)
        points = spine + (points - spine) * [1.0, 1.0, 0.55]
        o.add(
            "wood",
            at(points),
            faces,
            "handslot.l",
            cell=np.stack([way * 0.8, way * 0, way * 0], 1),
            tone=0.4,
        )
        for k, t in enumerate((3, 5, 7)):  # blades like the feathers of a wing
            root = line[t] + [0.012, 0, 0]
            net = []
            long = 0.20 - 0.035 * k
            for q in np.linspace(0, 1, 4):
                p = (
                    root
                    + np.array([0.052 * math.sin(q * 2.2), 0.72 * s * long * q, 0])
                    + [0.03 * q, 0, 0]
                )
                half = 0.030 * (1 - q**1.5) + 0.001
                net.append([p + [-half, 0, 0.0], p + [0, 0, 0.007 * (1 - q)], p + [half, 0, 0.0]])
            net = np.array(net)
            for z in (1, -1):
                sheet = at((net * [1, 1, z]).reshape(-1, 3)).reshape(net.shape)
                o.sheet(
                    "brass",
                    sheet if z * s > 0 else sheet[:, ::-1],
                    "handslot.l",
                    back=0.0005,
                    edge=0.02,
                )
        points, faces, _ = tube(
            line[-2:] + [[0, 0, 0], [0, 0.02 * s, 0]], np.array([0.012, 0.006]), 6
        )
        o.add("brass", at(points), faces, "handslot.l")
    points, faces, _ = tube(
        np.array([[0.0, y, 0] for y in (-0.055, -0.05, 0.05, 0.055)]),
        np.array([0.015, 0.022, 0.022, 0.015]),
        8,
    )
    o.add("glove", at(points), faces, "handslot.l")
    for s in (-1, 1):
        o.box("gem", at([0.030, 0.105 * s, 0]), (0.014, 0.022, 0.011), turn, "handslot.l")
    tips = [np.array([-0.185, 0.72 * s, 0]) for s in (-1, 1)]
    middle = np.array([-0.185, 0.0, 0])
    line = np.array([tips[0], middle + [0, -0.03, 0], middle + [0, 0.03, 0], tips[1]])
    points, faces, _ = tube(line, np.full(4, 0.0035), 4)
    table = np.zeros((16, len(NAMES)))
    table[:, NAMES.index("handslot.l")] = np.repeat([1, 0, 0, 1], 4)
    table[:, NAMES.index("handslot.r")] = np.repeat([0, 1, 1, 0], 4)
    o.add("string", at(points), faces, table)
    o.fingers = o.joint["handslot.r"]
    o.string = turn @ [1, 0, 0]
    o.body.joints[NAMES.index("handslot.r")] = at(middle)
    arrow(o, at(middle), turn @ [1, 0, 0], turn @ [0, 1, 0], "handslot.r")


def arrow(
    o: Outfit,
    nock: np.ndarray,
    way: np.ndarray,
    up: np.ndarray,
    bone: str,
    long: float = 0.96,
    head=True,
) -> None:
    pipe(o, "wood", [nock, nock + way * long], 0.0065, bone, 5)
    side = np.cross(way, up)
    for q in (up, -0.5 * up + 0.87 * side, -0.5 * up - 0.87 * side):
        net = np.array(
            [
                [nock + way * a + q * b for b in (0.004, w)]
                for a, w in ((0.02, 0.018), (0.06, 0.036), (0.17, 0.010))
            ]
        )
        o.sheet("crest", net, bone, back=0.001, tone=0.7)
    if head:
        points, faces, _ = tube(
            np.array([nock + way * (long + d) for d in (-0.02, 0.0, 0.03, 0.10)]),
            np.array([0.008, 0.010, 0.021, 0.001]),
            4,
        )
        o.add("steel", points, faces, bone, edge=0.01)


# -------------------------------------------------------------------------------------- characters


def kestrel(o: Outfit, hands: dict[str, np.ndarray]) -> None:
    """An archer dressed as the falcon whose name he has."""
    j = o.joint
    trunk = o.share(*ARMS)
    cloth = lambda deep: lambda p: 0.012 + folds(p, 8, deep)  # noqa: E731
    o.shell(
        "trousers", lambda p: np.minimum(1.06 - p[:, 1], p[:, 1] - 0.36), cloth(0.007), thin=0.55
    )
    sleeves = o.share("upperarm.l", "upperarm.r", "lowerarm.l", "lowerarm.r", size=0.2)
    o.shell(
        "shirt",
        lambda p: np.minimum(sleeves(p) + 0.04, 0.505 - np.abs(p[:, 0])),
        cloth(0.008),
        soften=1,
        thin=0.6,
    )
    boots(o, "boots", 0.47)
    for s in "lr":
        knee, foot = j[f"lowerleg.{s}"], j[f"foot.{s}"]
        low = knee + (foot - knee) * 0.22
        rim = [(0, 0.005), (0, 0.020), (0.5, 0.030), (1, 0.046), (1, 0.032), (0.6, 0.012)]
        o.cuff("leather", low, knee + (foot - knee) * 0.06, (f"lowerleg.{s}",), rim, 14, edge=0.02)
        for t in (0.42, 0.62):
            a = knee + (foot - knee) * t
            o.cuff(
                "leather",
                a,
                a + (knee - foot) * 0.035,
                (f"lowerleg.{s}",),
                [(0, 0.004), (0, 0.022), (1, 0.022), (1, 0.004)],
                12,
                edge=0.01,
            )
        front = knee + [0, 0.02, 0.05]
        o.shell(
            "blackened",
            lambda p, c=front: 0.082 - np.linalg.norm((p - c) * [1, 0.8, 1], axis=1),
            0.026,
            0.012,
            2,
            "brass",
            0.0055,
        )
        elbow, wrist = j[f"lowerarm.{s}"], j[f"hand.{s}"]
        along, across = unit(wrist - elbow), unit(np.cross(wrist - elbow, AHEAD))
        top, end = elbow + (wrist - elbow) * 0.30, elbow + (wrist - elbow) * 0.98
        rim = [(0, 0.004), (0, 0.022), (0.1, 0.020), (0.9, 0.014), (1, 0.018), (1, 0.002)]
        o.cuff("leather", top, end, (f"lowerarm.{s}",), rim, 12, edge=0.03)
        for t in (0.32, 0.92):
            a = elbow + (wrist - elbow) * t
            o.cuff(
                "brass",
                a,
                a + (wrist - elbow) * 0.05,
                (f"lowerarm.{s}",),
                [(0, 0.012), (0, 0.027), (1, 0.027), (1, 0.012)],
                12,
            )
        o.shell(
            "blackened",
            lambda p, a=elbow + (wrist - elbow) * 0.6, d=along, q=across: np.minimum(
                0.075 - np.abs((p - a) @ d),
                0.030 - np.abs((p - a) @ q) + 10 * np.minimum((p - a) @ -np.cross(d, q), 0),
            ),
            0.026,
            0.01,
            1,
            "brass",
            0.004,
        )
        bare(o, "glove", f"hand.{s}", 0.16, 0.003)
    # the trunk: a leather jerkin with a brass border, over cloth
    o.shell(
        "shirt",
        lambda p: np.minimum(-trunk(p) + 0.05, np.minimum(p[:, 1] - 1.0, 1.58 - p[:, 1])),
        0.012,
        thin=0.5,
    )
    neck = lambda p: 1.475 - p[:, 1] - 0.6 * np.clip(0.10 - np.abs(p[:, 0]), 0, 1) * (p[:, 2] > 0)  # noqa: E731
    o.shell(
        "leather",
        lambda p: np.minimum(-trunk(p) + 0.012, np.minimum(p[:, 1] - 1.03, neck(p))),
        0.026,
        0.014,
        2,
        "brass",
        0.0055,
        thin=0.6,
    )
    o.shell(
        "blackened",
        lambda p: np.minimum(
            np.minimum(p[:, 1] - 1.23 + 0.35 * np.abs(p[:, 0]), 1.42 - p[:, 1]),
            np.minimum(0.135 - np.abs(p[:, 0]), 10 * (p[:, 2] - 0.02)),
        ),
        0.040,
        0.012,
        3,
        "brass",
        0.005,
    )
    tab(
        o,
        "cloth",
        (-0.50, 0.50),
        1.06,
        0.50,
        0.05,
        7,
        6,
        0.030,
        lambda u: 1.12 - 0.42 * np.abs(u) ** 1.5,
    )
    tab(
        o,
        "cloth",
        (math.pi - 0.75, math.pi + 0.75),
        1.06,
        0.46,
        0.06,
        7,
        5,
        0.026,
        lambda u: 1.0 - 0.2 * np.abs(u),
    )
    for s in (-1, 1):
        for k, (a, long) in enumerate(((0.78, 0.30), (1.32, 0.34), (1.86, 0.32))):
            tab(
                o,
                "leather",
                (s * (a - 0.33), s * (a + 0.33))[:: 1 if s > 0 else -1],
                1.065,
                long,
                0.045,
                5,
                4,
                0.040 + 0.006 * (k % 2),
                lambda u: 1.0 - 0.35 * np.abs(u) ** 2,
            )
    belt = [(0, 0.02), (0, 0.044), (1, 0.044), (1, 0.02)]
    o.cuff(
        "leather",
        (0, 1.035, 0),
        (0, 1.085, 0),
        ("hips", "spine"),
        belt,
        22,
        bone="hips",
        edge=0.012,
    )
    reach = o.hull(np.array([0, 1.06, 0]), UP, np.array([0.0]), ("hips", "spine"))[0][0]
    o.box("brass", np.array([0, 1.06, reach + 0.048]), (0.036, 0.030, 0.008), bone="hips")
    o.box("gem", np.array([0, 1.06, reach + 0.056]), (0.015, 0.013, 0.008), bone="hips")
    for a in (-1.15, 1.0, 1.6):
        far, front, side = o.hull(
            np.array([0, 1.0, 0]), UP, np.array([a]), ("hips", "spine", *LEGS)
        )
        out = math.cos(a) * front + math.sin(a) * side
        o.box(
            "boots",
            out * (far[0] + 0.075) + [0, 1.0, 0],
            (0.036, 0.042, 0.022),
            np.stack([np.cross(UP, out), UP, out], 1),
            "hips",
            0.5,
        )
    tilt = unit(np.array([0.62, 1.0, 0.0]))
    o.cuff(
        "leather",
        np.array([0.0, 1.27, 0]) - tilt * 0.022,
        np.array([0.0, 1.27, 0]) + tilt * 0.022,
        ("hips", "spine", "chest", "shoulder.l", "shoulder.r"),
        [(0, 0.03), (0, 0.054), (1, 0.054), (1, 0.03)],
        22,
        edge=0.012,
    )
    # the head
    eye = np.mean(o.body.points[np.unique(np.ravel(o.body.groups["helper-l-eye"]))], 0)
    PAINTS["skin"][1]["eye"] = PAINTS["eye"][1]["eye"] = (eye[0], -eye[2], eye[1])
    bare(o, "skin", "head", 0.22, 0, lambda p: p[:, 2] > 0.015)
    for s in "lr":
        points, corners = thinned(o.body.points, o.body.group(f"helper-{s}-eye"), 0.5)
        o.add("eye", points, corners, "head")

    def mouth(p: np.ndarray) -> np.ndarray:
        low = np.minimum(p[:, 1] - 1.50, 10 * (p[:, 2] + 0.05))
        return np.minimum(eye[1] - 0.026 - p[:, 1] + 0.12 * np.abs(p[:, 0]), low)

    o.shell("scarf", mouth, 0.009, 0.006, 6, source=o.bare, thin=0.12)
    hood(o, "cloth", [
        (1.846, 0.150, 0.092, 1.555, 0.080), (1.876, 0.105, 0.108, 1.545, 0.062),
        (1.896, 0.030, 0.118, 1.53, 0.030), (1.890, -0.045, 0.117, 1.515, -0.015),
        (1.855, -0.110, 0.104, 1.50, -0.055), (1.79, -0.155, 0.084, 1.49, -0.085),
        (1.70, -0.178, 0.060, 1.48, -0.105), (1.60, -0.172, 0.030, 1.47, -0.115),
    ])  # fmt: skip
    brow(o)
    turns = np.linspace(0, 2 * math.pi, 18, endpoint=False)
    rows = [
        (1.60, 0.078, 0.088),
        (1.575, 0.112, 0.112),
        (1.54, 0.135, 0.125),
        (1.50, 0.165, 0.135),
        (1.47, 0.19, 0.14),
    ]
    net = np.array(
        [
            [
                (w * math.sin(a), y + 0.010 * math.sin(3 * a + 5 * y * 20), d * math.cos(a))
                for a in (*turns, 0.0)
            ]
            for y, w, d in rows
        ]
    )
    net += (
        unit(net * [1, 0, 1])
        * (0.012 * noise(net[..., 0] * 14, net[..., 1] * 22, net[..., 2] * 14))[..., None]
    )
    o.sheet("scarf", net, None, edge=0.05)
    mantle(o, [(0.155, 0.19, 0.036, 20), (0.115, 0.16, 0.034, 18), (0.080, 0.13, 0.030, 15)])
    wings(o)
    quiver(o)
    bow(o, j["handslot.l"], hands["bow"])


def brow(o: Outfit) -> None:
    """The mask of a falcon on the front of the hood: a hooked beak, and feathers of brass."""
    line = o.bend(
        [
            (0, 1.742, 0.205),
            (0, 1.80, 0.203),
            (0, 1.862, 0.155),
            (0, 1.905, 0.07),
            (0, 1.912, -0.02),
            (0, 1.885, -0.10),
        ],
        11,
    )
    wide = np.interp(
        np.linspace(0, 1, 11), [0, 0.12, 0.35, 0.6, 1.0], [0.002, 0.020, 0.062, 0.046, 0.010]
    )
    drop = np.interp(
        np.linspace(0, 1, 11), [0, 0.12, 0.35, 0.6, 1.0], [0.0, 0.020, 0.048, 0.022, 0.004]
    )
    back = np.interp(np.linspace(0, 1, 11), [0, 0.12, 0.35, 1.0], [0.0, 0.022, 0.040, 0.0])
    net = np.array(
        [
            [p + [s * w, -(abs(s) ** 1.6) * d, -abs(s) * b] for s in (-1, -0.5, 0, 0.5, 1)]
            for p, w, d, b in zip(line, wide, drop, back, strict=True)
        ]
    )
    edge = np.minimum(wide[:, None] * (1 - np.abs([-1, -0.5, 0, 0.5, 1]))[None], 0.05)
    o.sheet("brass", net, "head", back=0.008, edge=edge, fine=1.4)
    for s in (-1, 1):
        for k in range(4):
            root = np.array([s * (0.066 + 0.013 * k), 1.835 - 0.020 * k, 0.105 - 0.022 * k])
            way = np.array([s * (0.26 + 0.12 * k), 0.36 - 0.14 * k, -1.0])
            o.feather(
                "crest" if k % 2 else "brass",
                root,
                way,
                np.array([s, 0.55, 0.0]),
                0.20 - 0.018 * k,
                0.020,
                -0.12,
                "head",
                tone=0.3 + 0.2 * k,
            )
        o.box(
            "gem",
            np.array([s * 0.040, 1.838, 0.158]),
            (0.012, 0.007, 0.007),
            turned(UP, s * 0.5) @ turned(AHEAD, -s * 0.5),
            "head",
        )


def wings(o: Outfit) -> None:
    """The cape: two folded wings."""
    chance = np.random.default_rng(5)
    for s in (-1, 1):
        for row, (many, y, long, short, wide, coat) in enumerate((
            (8, 1.40, 0.92, 0.52, 0.050, "flight"),
            (7, 1.42, 0.44, 0.30, 0.046, "feather"),
            (6, 1.445, 0.25, 0.20, 0.042, "down"),
        )):  # fmt: skip
            for i in range(many):
                t = i / (many - 1)
                root = np.array(
                    [
                        s * (0.030 + 0.20 * t),
                        y - 0.03 * t,
                        -0.150 + 0.055 * t - 0.012 * row - 0.004 * (many - i),
                    ]
                )
                way = np.array([s * (0.03 + 0.42 * t**1.4), -1.0, -0.16 + 0.05 * row])
                length = long + (short - long) * t**1.2
                out = np.array([s * 0.25 * t, 0.12, -1.0])
                o.feather(
                    coat,
                    root,
                    way,
                    out,
                    length * chance.uniform(0.95, 1.05),
                    wide,
                    -0.05,
                    "chest",
                    (0.1 + 0.05 * row, 1.0 if row == 0 else 0.5),
                    6 if row == 0 else 4,
                    chance.random(),
                )


def quiver(o: Outfit) -> None:
    top, low = np.array([-0.165, 1.50, -0.235]), np.array([0.105, 1.03, -0.255])
    way = unit(top - low)
    pipe(
        o,
        "leather",
        [low, low + way * 0.01, low + way * 0.2, top],
        [0.030, 0.046, 0.050, 0.056],
        "chest",
        10,
        edge=0.03,
    )
    for t in (0.03, 0.30, 0.62, 0.97):
        a = low + (top - low) * t
        size = 0.046 + 0.010 * t
        pipe(
            o,
            "brass",
            [a - way * 0.012, a - way * 0.012, a + way * 0.012, a + way * 0.012],
            [size - 0.01, size + 0.006, size + 0.006, size - 0.01],
            "chest",
            10,
        )
    turn = np.linspace(0, 2 * math.pi, 5, endpoint=False)
    for i, off in enumerate(ring(turn, way, 0.028)):
        long = 0.20 + 0.03 * math.sin(2.1 * i)
        arrow(
            o,
            top + off + way * (long - 0.02),
            -way,
            unit(np.cross(way, off)),
            "chest",
            long,
            head=False,
        )


SHAPES = {
    "kestrel": {
        MACRO + "caucasian-male-young": 1.0,
        MACRO + "universal-male-young-averagemuscle-averageweight": 0.45,
        MACRO + "universal-male-young-maxmuscle-averageweight": 0.55,
    },
}
WHO = {"kestrel": kestrel}


AIM = -0.283  # the source shoots this far to the left
# The clips of the game, see Film. idle, run and cheer repeat. An attack begins right at its blow.
CLIPS = {
    "kestrel": {
        "idle": [("one-hand-weapon-idle", 0, None, None)],
        "run": [("run-female", 0, None, None)],
        "cheer": [("victory-fist-pump", 0, None, None)],
        "death": [("death-d", 0, None, None)],
        "hit": [("hit-chest", 0, None, None)],
        "attack": [
            ("bow-pull-hold", 0.5, 0.5, 0.05, AIM, (0, 9)),
            ("bow-release", 0, 0.2, 0.2, AIM),
            ("bow-pull", 0.28, 1.25, 0.5, AIM, (0.34, 9)),
        ],
        "ability_1": [
            ("bow-pull-hold", 0.5, 0.5, 0.05, AIM, (0, 9)),
            ("bow-release", 0, 0.5, 0.5, AIM),
        ],
        "ability_2": [("roll", 0.1, 1.5, 0.5)],
    },
}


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
        COATS[name] = paint(shader, bump=bump, metal=metal, glow=3.0 * glow, **numbers)
    return COATS[name]


def make(who: str, source: Path, clips: Path, folder: Path, pixels: int, samples: int) -> None:
    studio(8, samples)
    outfit, mover = dress(who, source, clips)
    for part in outfit.parts:
        coat(part["paint"])
    notes = {name: (PAINTS[name][3], PAINTS[name][4]) for name in COATS}
    thing = one_mesh(outfit.parts, COATS, notes, flat)
    many = drop_hidden(thing)
    pack(thing)
    sky()
    save(folder / f"{who}.webp", painted(thing, pixels, samples), 92)
    films = {title: Film(mover, clips, scenes) for title, scenes in CLIPS[who].items()}
    films["run"].stride()
    films["cheer"].loop()
    films["hit"].added = True
    string = (outfit.string, outfit.fingers) if hasattr(outfit, "string") else None
    print(
        "made",
        export(thing, folder / f"{who}.glb", outfit.body.joints, films, unflat, string),
        many,
    )


def count(outfit: Outfit) -> dict[str, int]:
    """Triangles by material, the most first."""
    found: dict[str, int] = {}
    for part in outfit.parts:
        many = sum(len(f) * (f.shape[1] - 2) for f in part["faces"])
        found[part["paint"]] = found.get(part["paint"], 0) + many
    return {"all": sum(found.values())} | dict(sorted(found.items(), key=lambda x: -x[1]))


def look(who: str, source: Path, clips: Path, folder: Path, poses: list[str]) -> None:
    """Test pictures: how he was dressed from three sides, then poses, as the game sees them."""
    studio(6, 24)
    outfit, mover = dress(who, source, clips)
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
