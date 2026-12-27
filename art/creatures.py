"""Who lives between the lanes: the Mossback of the camps, and the Warden, a giant of stone."""

import math

import bmesh
import numpy as np
from bastion import frame
from body import NAMES
from forge import noise, squares
from mathutils.bvhtree import BVHTree
from tailor import AHEAD, UP, Outfit, folds, unit, unrolled
from wardrobe import ARMS, ROUND, bare, mantle, pipe
from willow import HIPS, frond, legs

GOLDEN = math.pi * (3 - math.sqrt(5))


def boulder(
    o: Outfit, coat: str, middle, half, turn=None, bone=None, seed: int = 0, many: int = 22
) -> None:
    """A block of stone with a few broad faces and worn edges, as if split off by hand."""
    chance = np.random.default_rng(seed)
    turns = np.arange(many) * GOLDEN + chance.normal(0, 0.35, many)
    high = 1 - 2 * (np.arange(many) + 0.5) / many
    flat = np.sqrt(1 - high**2)
    out = np.stack([flat * np.cos(turns), high, flat * np.sin(turns)], 1)
    out = unit(out + chance.normal(0, 0.14, out.shape))
    spots = out / np.abs(out).max(1, keepdims=True) ** 0.72  # between a ball and a box
    spots = spots * chance.uniform(0.86, 1.06, (many, 1)) * np.asarray(half, dtype=float)
    made = bmesh.new()
    for spot in spots:
        made.verts.new(spot)
    bmesh.ops.convex_hull(made, input=made.verts)
    made.normal_update()
    bmesh.ops.dissolve_limit(made, angle_limit=0.50, verts=made.verts, edges=made.edges)
    made.normal_update()
    points, quads, inner, edge = [], [], [], []
    for face in made.faces:  # each gets a smaller one inside, so that its edges can be worn
        corners = np.array([v.co for v in face.verts])
        round_ = np.linalg.norm(corners - np.roll(corners, 1, 0), axis=1).sum()
        reach = 2 * face.calc_area() / round_  # radius of the circle inside
        share = min(0.4, 0.014 / max(reach, 1e-6))
        n, m = len(points), len(corners)
        points += [*corners, *(corners + (corners.mean(0) - corners) * share)]
        edge += [0.0] * m + [share * reach] * m
        quads += [[n + k, n + (k + 1) % m, n + m + (k + 1) % m, n + m + k] for k in range(m)]
        inner += [[n + m, n + m + k, n + m + k + 1] for k in range(1, m - 1)]
    made.free()
    spots = np.array(points) @ (np.eye(3) if turn is None else turn).T + np.asarray(middle)
    where = {"cell": np.zeros((len(spots), 3)), "span": np.ones((len(spots), 3))}
    o.add(
        coat, spots, [np.array(inner), np.array(quads)], bone,
        edge=np.array(edge), tone=chance.random(), **where,
    )  # fmt: skip


def lump(o: Outfit, middle, half, bone=None, seed: int = 0, fine: int = 2) -> None:
    """A cushion of moss, with smaller ones in it."""
    made = bmesh.new()
    bmesh.ops.create_icosphere(made, subdivisions=fine, radius=1.0)
    out = np.array([v.co for v in made.verts])
    faces = np.array([[v.index for v in f.verts] for f in made.faces])
    made.free()
    x, y, z = out.T
    swell = 1 + 0.30 * noise(2.1 * x, 2.1 * y, 2.1 * z, seed=seed)
    swell += 0.12 * noise(5.2 * x, 5.2 * y, 5.2 * z, seed=seed + 1)
    spots = np.asarray(middle) + out * swell[:, None] * np.asarray(half, dtype=float)
    o.add("moss", spots, faces, bone, tone=(seed * 0.37) % 1)


def rind(o: Outfit, a, b, bones: tuple[str, str], lift: float, many: int, seed: int) -> None:
    """Bark around a limb: long plates that end where they like, and dark gaps between them.

    It hangs on the first of `bones`; the second meets it at the joint, where both have skin.
    """
    along = unit(np.asarray(b, dtype=float) - a)
    chance = np.random.default_rng(seed)
    for i in range(many):
        middle = 2 * math.pi * (i + chance.uniform(-0.15, 0.15)) / many
        half = math.pi / many * chance.uniform(0.95, 1.2)
        low, high = chance.uniform(-0.08, 0.12), chance.uniform(0.80, 0.97)
        far = lift * chance.uniform(0.75, 1.3)
        outline = [(low, -0.01), (low + 0.10, 0.9 * far), (0.5, 1.1 * far), (high - 0.12, far)]

        def curl(q, middle=middle, half=half, far=far):  # its long sides go down to the skin
            return -1.1 * far * np.abs((q[:, 1] - middle) / half) ** 3

        net = o.cuff(
            "rind", a, b, bones, [*outline, (high, -0.01)], 5, (middle - half, middle + half),
            ripple=curl, bone=bones[0], tone=chance.random(),
        )  # fmt: skip
        away = np.linalg.norm(np.cross(net - a, along), axis=-1).max()
        assert away < 0.26, f"bark {away:.2f} m away from {bones[0]}"


def shared(o: Outfit, first: int, **bones: float) -> None:
    """All parts from the number `first` on hang on several bones at once, each by its share."""
    hold = np.zeros(len(NAMES))
    for name, much in bones.items():
        hold[NAMES.index(name.replace("_", "."))] = much
    for part in o.parts[first:]:
        part["weights"] = np.tile(hold, (len(part["points"]), 1))


def limb(o: Outfit, coat: str, a, b, wide: float, bone: str, seed: int, over: float = 1.0) -> None:
    """A long stone from one joint to the next."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    long = np.linalg.norm(b - a) / 2
    turn = frame(a - b)
    boulder(o, coat, (a + b) / 2, (wide, long * over, wide * 0.92), turn, bone, seed)


def weeds(o: Outfit, root, out, long: float, wide: float, bone: str, seed: int, many=4) -> None:
    """What grew on it hangs down."""
    chance = np.random.default_rng(seed)
    root, out = np.asarray(root, dtype=float), unit(np.asarray(out, dtype=float))
    aside = unit(np.cross(out, UP))
    for i in range(many):
        at = root + aside * wide * (2 * (i + 0.5) / many - 1)
        far = long * chance.uniform(0.7, 1.15)
        line = [at, at + out * 0.05 - UP * 0.3 * far, at + out * 0.06 - UP * far]
        frond(o, line, out, 0.034, bone, (0.0, 0.35), leaves=3, coat="weed", tone=chance.random())


def warden(o: Outfit, _hands: dict) -> None:
    j = o.joint
    o.shell("wet", lambda p: 0 * p[:, 1] + 1.0, 0.012, thin=0.10)
    bare(o, "wet", "head", 0.05)
    for i, (coat, y, z, half, bone) in enumerate((
        ("river", 0.98, -0.01, (0.205, 0.115, 0.165), "hips"),
        ("wet", 1.12, 0.00, (0.165, 0.085, 0.140), "spine"),
        ("river", 1.36, -0.02, (0.300, 0.200, 0.215), "chest"),
        ("river", 1.27, 0.105, (0.190, 0.110, 0.095), "chest"),
    )):  # fmt: skip
        boulder(o, coat, (0, y, z), half, None, bone, 10 + i)
    heart = frame(unit([0, 1.0, -0.12]))
    rune(o, 0, (0, 1.315, 0.10), heart, 0.100, "chest", "gate")
    cracks(o, 0, (0, 1.315, 0.10), heart, 0.125, 0.290, 9, "chest", 1)
    for k, s in enumerate("lr"):
        out = 1 if s == "l" else -1
        hip, knee, foot = j[f"upperleg.{s}"], j[f"lowerleg.{s}"], j[f"foot.{s}"]
        limb(o, "river", hip - UP * 0.03, knee + UP * 0.03, 0.120, f"upperleg.{s}", 20 + k)
        limb(o, "river", knee - UP * 0.02, foot + UP * 0.02, 0.112, f"lowerleg.{s}", 22 + k, 1.05)
        boulder(o, "wet", knee + [0, 0, 0.06], (0.080, 0.075, 0.060), None, f"lowerleg.{s}", 24 + k)
        toes = j[f"toes.{s}"]
        middle = (foot + toes) / 2 * [1, 0, 1] + [0.01 * out, 0.066, 0.0]
        boulder(o, "river", middle, (0.105, 0.070, 0.175), None, f"foot.{s}", 26 + k)
        shoulder, elbow, wrist = j[f"upperarm.{s}"], j[f"lowerarm.{s}"], j[f"hand.{s}"]
        limb(o, "wet", shoulder, elbow, 0.090, f"upperarm.{s}", 30 + k)
        fore = len(o.parts)
        limb(o, "river", elbow + (elbow - wrist) * 0.12, wrist, 0.122, f"lowerarm.{s}", 32 + k, 1.1)
        fist = 0.45 * wrist + 0.55 * j[f"handslot.{s}"]
        boulder(o, "river", fist, (0.088, 0.092, 0.092), None, f"hand.{s}", 34 + k)
        first = len(o.parts)
        top = shoulder + [0.045 * out, 0.070, -0.01]
        lean = frame(np.array([0.35 * out, 1.0, 0.0]))
        boulder(o, "river", top, (0.190, 0.150, 0.185), lean, None, 36 + k)
        rune(o, first, top, frame(UP, unit([0.55 * out, 0.55, 1])), 0.095, None, "bird")
        spot = top + [0.055 * out, 0.175, -0.055]
        tilt = frame(np.array([0.30 * out, 1.0, -0.15]))
        boulder(o, "river", spot, (0.068, 0.150, 0.055), tilt, None, 38 + k)
        weeds(o, top + [0.10 * out, -0.05, 0.03], [out, 0, 0.3], 0.30, 0.13, "chest", 40 + k, 5)
        shared(o, first, **{f"shoulder_{s}": 0.5, f"upperarm_{s}": 0.5})
        weeds(o, (elbow + wrist) / 2 + [0.05 * out, -0.05, 0], [out, 0, 0], 0.24, 0.10,
              f"lowerarm.{s}", 44 + k)  # fmt: skip
        along = frame(elbow - wrist, unit([out, 0.4, 0.5]))
        rune(o, fore, (elbow + wrist) / 2, along, 0.070, f"lowerarm.{s}")
    for i in range(7):  # around the hips
        a = 2 * math.pi * (i + 0.5) / 7
        out = np.array([math.sin(a), 0, math.cos(a)])
        root = out * [0.215, 0, 0.175] + UP * 0.97
        weeds(o, root, out, 0.34, 0.07, "hips", 50 + i, 2)
    # Old stones stand on its back like the ring that it guards.
    for i, (x, high, lean) in enumerate(
        ((0.0, 0.36, 0.0), (0.165, 0.27, 0.32), (-0.170, 0.24, -0.38))
    ):
        turn = frame(np.array([lean, 1.0, -0.42]))
        spot = np.array([x, 1.46, -0.21]) + turn[:, 1] * high * 0.72
        first = len(o.parts)
        boulder(o, "river", spot, (0.092, high, 0.060), turn, "chest", 60 + i)
        sign = ("gate", "bird", "branch")[i]
        for look in (turn, turn * [-1, 1, -1]):  # to the front and to the back
            rune(o, first, spot + turn[:, 1] * 0.45 * high, look, 0.055, "chest", sign)
    face(o)
    blade(o)


SIGNS = {  # lines, for a sign that is 2 high
    "gate": [
        [(-0.62, -1), (-0.52, 0.55)], [(0.62, -1), (0.52, 0.55)], [(-0.85, 0.72), (0.85, 0.72)],
        [(0, 0.35), (0.16, 0), (0, -0.6), (-0.16, 0), (0, 0.35)],
    ],
    "branch": [[(0, -1), (0, 1)], [(0, 0.0), (0.5, 0.6)], [(0, -0.45), (-0.5, 0.15)]],
    "bird": [[(0, -1), (0, 0.4)], [(-0.6, 0.9), (0, 0.4), (0.6, 0.9)], [(-0.3, -0.5), (0.3, -0.5)]],
}  # fmt: skip


def carve(o: Outfit, first: int, middle, turn: np.ndarray, lines, wide: float, bone) -> None:
    """Lines of light in the stones from part `first` on. The third axis of `turn` looks out."""
    points, faces, many = [], [], 0
    for part in o.parts[first:]:
        if part["paint"] not in ("rune", "weed"):
            points += part["points"].tolist()
            faces += [[many + int(k) for k in face] for some in part["faces"] for face in some]
            many = len(points)
    stone, out = BVHTree.FromPolygons(points, faces), turn[:, 2]
    for line in lines:
        line = np.asarray(line, dtype=float)
        far = np.concatenate([[0], np.linalg.norm(np.diff(line, axis=0), axis=1).cumsum()])
        steps = np.unique(np.concatenate([np.arange(0, far[-1], 0.022), far]))
        path = np.stack([np.interp(steps, far, line[:, k]) for k in (0, 1)], 1)
        way = np.gradient(path, axis=0)
        aside = unit(np.stack([way[:, 1], -way[:, 0]], 1))
        half = wide * (0.25 + 0.75 * np.sin(np.pi * np.clip(steps / far[-1], 0, 1)) ** 0.5)
        net = []
        for at, side, w in zip(path, aside, half, strict=True):
            row = []
            for s in (-1, 1):
                spot = np.asarray(middle) + turn[:, :2] @ (at + side * w * s)
                hit, normal, *_ = stone.ray_cast((spot + out * 0.3).tolist(), (-out).tolist(), 0.6)
                if hit is not None:
                    row.append(np.array(hit) + np.array(normal) * 0.005)
            if len(row) == 2:
                net.append(row)
        if len(net) > 1:
            net = np.array(net)
            o.add("rune", net.reshape(-1, 3), squares(len(net), 2), bone, uv=unrolled(net))


def rune(o: Outfit, first: int, middle, turn: np.ndarray, size: float, bone, sign="branch") -> None:
    lines = [np.array(line) * size for line in SIGNS[sign]]
    carve(o, first, middle, turn, lines, 0.13 * size, bone)


def cracks(o: Outfit, first: int, middle, turn: np.ndarray, near, far, many, bone, seed) -> None:
    """What burns inside shows in cracks that run away from the middle."""
    chance, lines = np.random.default_rng(seed), []
    for i in range(many):
        a = 2 * math.pi * (i + chance.uniform(-0.25, 0.25)) / many
        reach = np.linspace(near, far * chance.uniform(0.75, 1.15), 5)
        turns = a + np.concatenate([[0], chance.normal(0, 0.24, 4)])
        lines.append(np.stack([reach * np.cos(turns), reach * np.sin(turns)], 1))
    carve(o, first, middle, turn, lines, 0.010, bone)


def face(o: Outfit) -> None:
    first = len(o.parts)
    boulder(o, "wet", (0, 1.690, 0.030), (0.135, 0.150, 0.135), None, "head", 70)
    skull = frame(unit([0, 1, -0.45]))  # one slab over forehead and crown
    boulder(o, "river", (0, 1.800, 0.035), (0.150, 0.080, 0.165), skull, "head", 71)
    rune(o, first, (0, 1.80, 0.05), frame(unit([0, 1, -1.1])), 0.052, "head", "bird")
    boulder(o, "river", (0, 1.590, 0.125), (0.090, 0.062, 0.075), None, "head", 72)  # the jaw
    boulder(o, "river", (0, 1.690, 0.165), (0.026, 0.065, 0.035), None, "head", 73)  # the nose
    for s in (-1, 1):
        boulder(o, "river", (0.098 * s, 1.645, 0.110), (0.048, 0.060, 0.050), None, "head", 74 + s)
        horn = frame(unit([0.75 * s, 1, -0.35]))
        spot = np.array([0.150 * s, 1.850, -0.010]) + horn[:, 1] * 0.05
        boulder(o, "wet", spot, (0.040, 0.135, 0.036), horn, "head", 80 + s)
    eyes = [[(0.030 * s, -0.004), (0.070 * s, 0.006), (0.118 * s, 0.026)] for s in (-1, 1)]
    carve(o, first, (0, 1.700, 0.03), frame(UP, AHEAD), eyes, 0.017, "head")
    for i, x in enumerate((-0.07, -0.035, 0.0, 0.035, 0.07)):  # a beard of weeds
        line = [[x, 1.585, 0.125], [1.1 * x, 1.49, 0.225 - abs(x)], [1.1 * x, 1.36 + abs(x), 0.235]]
        frond(o, line, AHEAD, 0.030, "head", (0, 0.3), leaves=3, coat="weed", tone=0.2 * i)


def blade(o: Outfit) -> None:
    """A pillar, broken off to a sword."""
    turn = o.body.held["r"]
    ahead, up, flat = turn.T
    fist = o.joint["handslot.r"]
    pipe(o, "bark", [fist + up * y for y in (-0.20, 0.0, 0.16)], 0.030, "handslot.r", 8, tone=0.3)
    boulder(o, "wet", fist + up * 0.19, (0.150, 0.045, 0.070), turn, "handslot.r", 90)
    first = len(o.parts)
    boulder(o, "river", fist + up * 0.70, (0.130, 0.560, 0.062), turn, "handslot.r", 91)
    boulder(o, "wet", fist - up * 0.22, (0.050, 0.045, 0.050), turn, "handslot.r", 92)
    for side in (-1, 1):
        look = np.stack([ahead * side, up, flat * side], 1)
        for y, sign in ((0.44, "branch"), (0.68, "gate"), (0.92, "bird")):
            rune(o, first, fist + up * y, look, 0.078, "handslot.r", sign)


# ----------------------------------------------------------------------------------- the Mossback


def mossback(o: Outfit, _hands: dict) -> None:
    j = o.joint
    trunk = o.share(*ARMS)
    o.shell("pelt", lambda p: 1.12 - p[:, 1], lambda p: 0.022 + folds(p, 14, 0.014), thin=0.22)
    o.shell("knag", lambda p: p[:, 1] - 1.06, lambda p: 0.018 + folds(p, 10, 0.012), thin=0.30)
    bare(o, "knag", "head", 0.05)
    o.shell(  # bark has grown over its belly
        "trunk",
        lambda p: np.minimum(
            np.minimum(-trunk(p) + 0.0, p[:, 1] - 1.0), 1.36 - 0.5 * np.abs(p[:, 0]) - p[:, 1]
        ),
        0.046, 0.02, 3, thin=0.25,
    )  # fmt: skip
    for k, s in enumerate("lr"):
        out = 1 if s == "l" else -1
        elbow, wrist = j[f"lowerarm.{s}"], j[f"hand.{s}"]
        fore = f"lowerarm.{s}", f"upperarm.{s}"
        rind(o, elbow - 0.06 * (wrist - elbow), wrist, fore, 0.056, 7, 20 + k)
        bare(o, "knag", f"hand.{s}", 0.10, 0.012)
        knee, foot = j[f"lowerleg.{s}"], j[f"foot.{s}"]
        rind(o, knee, foot, (f"lowerleg.{s}", f"upperleg.{s}"), 0.060, 8, 24 + k)
        toes = (foot + j[f"toes.{s}"]) / 2 * [1, 0, 1]
        boulder(
            o, "trunk", toes + [0.01 * out, 0.052, 0], (0.080, 0.056, 0.155), None, f"foot.{s}", k
        )
        for i, x in enumerate((-0.045, 0.0, 0.045)):  # claws
            tip = toes + [x + 0.01 * out, 0.030, 0.175]
            boulder(o, "bone", tip, (0.017, 0.019, 0.045), None, f"toes.{s}", 4 + i)
        first = len(o.parts)
        top = j[f"upperarm.{s}"] + [0.030 * out, 0.055, -0.015]
        lump(o, top, (0.138, 0.104, 0.138), None, 6 + k, 3)
        weeds(o, top + [0.08 * out, -0.02, 0.0], [out, 0, 0.1], 0.24, 0.11, "chest", 8 + k, 5)
        shared(o, first, **{f"shoulder_{s}": 0.5, f"upperarm_{s}": 0.5})
    # A hill grows on its back, with mushrooms that shine at night.
    for i, (x, y, z, *half) in enumerate((
        (0.0, 1.475, -0.165, 0.185, 0.125, 0.120), (0.125, 1.345, -0.195, 0.120, 0.120, 0.085),
        (-0.130, 1.330, -0.190, 0.115, 0.125, 0.085), (0.0, 1.235, -0.185, 0.120, 0.100, 0.070),
    )):  # fmt: skip
        lump(o, (x, y, z), half, "chest", 12 + i, 3 if i == 0 else 2)
    mantle(o, [(0.165, 0.20, 0.044, 16), (0.115, 0.17, 0.040, 13)], "weed", 5)
    for x, y, z, size in (
        (0.05, 1.605, -0.170, 1.3), (-0.045, 1.600, -0.205, 0.9), (0.155, 1.470, -0.215, 1.1),
        (-0.165, 1.460, -0.205, 1.2), (-0.10, 1.585, -0.130, 0.7), (0.10, 1.40, -0.27, 0.8),
    ):  # fmt: skip
        root, up = np.array([x, y - 0.03, z]), unit([0.6 * x, 1.0, -0.35])
        pipe(o, "bone", [root, root + up * 0.055 * size], 0.010 * size, "chest", 5)
        cap = [root + up * h * size for h in (0.048, 0.050, 0.068, 0.084)]
        pipe(o, "lantern", cap, [0.012, 0.040 * size, 0.030 * size, 0.004], "chest", 8)
    chance = np.random.default_rng(6)
    for row, (many, long, wide) in enumerate(((13, 0.44, 0.052), (12, 0.27, 0.048))):
        for i in range(many):  # a skirt of leaves
            a = 2 * math.pi * (i + 0.5 * row) / many
            out = np.array([math.sin(a), 0, math.cos(a)])
            line = []
            for t in (0, 0.35, 0.7, 1.0):
                y = 1.07 - long * chance.uniform(0.9, 1.1) * t
                reach = o.hull(np.array([0, y, 0]), UP, np.array([a]), HIPS)[0][0]
                line.append(out * (max(reach, 0.15) + 0.050 + 0.018 * row + 0.08 * t) + UP * y)
            frond(o, line, out, wide, legs(line, 9), leaves=4, coat="weed", tone=chance.random())
    rope = [(0, 0.03), (0.2, 0.066), (0.8, 0.066), (1, 0.03)]
    o.cuff(
        "trunk", (0, 1.045, 0), (0, 1.105, 0), ("hips", "spine"), rope, 16, bone="hips", edge=0.012
    )
    skull(o)
    club(o)


def skull(o: Outfit) -> None:
    """The skull of a stag for a mask. Something looks out of it."""
    rows = [  # from the crown to the nose: height, ahead, half its width, half its thickness
        (1.815, -0.050, 0.070, 0.050), (1.835, 0.030, 0.098, 0.060), (1.790, 0.105, 0.104, 0.064),
        (1.720, 0.160, 0.088, 0.058), (1.645, 0.205, 0.060, 0.046), (1.570, 0.240, 0.046, 0.036),
        (1.525, 0.255, 0.034, 0.020),
    ]  # fmt: skip
    turns = np.linspace(*ROUND, 11)[::-1]
    line = np.array([[0, y, z] for y, z, *_ in rows])
    way = unit(np.gradient(line, axis=0))
    net = []
    for at, along, (_, _, wide, deep) in zip(line, way, rows, strict=True):
        out = unit(np.cross([1.0, 0, 0], along))
        pull = np.cos(turns)[:, None] * deep * out + np.sin(turns)[:, None] * wide * np.array(
            [1.0, 0, 0]
        )
        net.append(at + pull)
    net = np.array(net)
    if np.cross(net[3, 6] - net[3, 5], net[4, 5] - net[3, 5]) @ (net[3, 5] - line[3]) > 0:
        net = net[:, ::-1]
    o.sheet("bone", net, "head", back=0.008, edge=0.05, tone=0.6)
    for s in (-1, 1):
        o.box("void", (0.066 * s, 1.742, 0.182), (0.030, 0.024, 0.018), None, "head", cut=0.5)
        o.box("lantern", (0.066 * s, 1.742, 0.196), (0.015, 0.013, 0.010), None, "head", cut=0.5)
        o.box("void", (0.020 * s, 1.560, 0.280), (0.009, 0.020, 0.010), None, "head", cut=0.4)
        root = np.array([0.060 * s, 1.850, 0.010])
        beam = o.bend(
            [root, root + [0.11 * s, 0.09, -0.05], root + [0.25 * s, 0.19, -0.05],
             root + [0.31 * s, 0.34, 0.02], root + [0.25 * s, 0.46, 0.08]], 11,
        )  # fmt: skip
        pipe(o, "horn", beam, np.linspace(0.026, 0.006, 11), "head", 6)
        for i, (k, x, y, z) in enumerate((
            (2, 0.02, 0.10, 0.13), (4, 0.14, 0.04, 0.06), (6, 0.12, 0.13, -0.03),
            (8, -0.10, 0.12, 0.02),
        )):  # fmt: skip
            tine = [beam[k], beam[k] + [0.6 * x * s, 0.45 * y, 0.6 * z], beam[k] + [x * s, y, z]]
            pipe(o, "horn", tine, [0.017, 0.012, 0.003], "head", 5, tone=0.2 * i)
        hang = [beam[5], beam[5] + [0.01 * s, -0.10, 0.0], beam[5] + [0.0, -0.21, 0.01]]
        frond(o, hang, [s, 0, 0.6], 0.026, "head", (0, 0.4), leaves=3, coat="weed", tone=0.4)
    for i in range(7):  # a mane
        x = -0.12 + 0.04 * i
        line = [[x, 1.77, -0.075], [1.2 * x, 1.66, -0.165], [1.3 * x, 1.50, -0.19]]
        frond(o, line, -AHEAD, 0.036, "head", (0, 0.2), leaves=3, coat="weed", tone=0.14 * i)


def club(o: Outfit) -> None:
    """A root with the stone that it grew around."""
    turn = o.body.held["r"]
    ahead, up, flat = turn.T
    fist = o.joint["handslot.r"]
    line = [
        fist + up * y + ahead * x for y, x in ((-0.24, 0.0), (0, 0), (0.28, 0.015), (0.52, 0.0))
    ]
    pipe(o, "horn", line, [0.022, 0.026, 0.038, 0.060], "handslot.r", 8, tone=0.3)
    head = fist + up * 0.66
    lump(o, head, (0.125, 0.150, 0.125), "handslot.r", 3)
    for i in range(5):  # its fingers hold the stone
        a = 2 * math.pi * i / 5 + 0.3
        out = ahead * math.cos(a) + flat * math.sin(a)
        grip = [fist + up * 0.44 + out * 0.03, head - up * 0.08 + out * 0.128,
                head + up * 0.05 + out * 0.135, head + up * 0.15 + out * 0.070]  # fmt: skip
        pipe(
            o, "horn", o.bend(grip, 7), np.linspace(0.026, 0.010, 7), "handslot.r", 5, tone=0.2 * i
        )
