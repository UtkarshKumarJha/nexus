"""The soldiers of a wave: a guard with sword and shield, and an acolyte with a staff."""

import math

import numpy as np
from body import NAMES, turned
from forge import squares, tube
from tailor import AHEAD, UP, Outfit, folds, unit, unrolled
from wardrobe import ARMS, above, bare, boots, hood, pipe, tab

ROUND = (-math.pi, math.pi)


def around(rows, turns: np.ndarray, sharp: float = 0.0, lift: float = 0.0) -> np.ndarray:
    """A net around the head. A row is: height, half its width, how far ahead, how far back."""
    net, turns = [], turns[::-1]  # so that its front looks outwards
    for y, wide, near, far in rows:
        c, s = np.cos(turns), np.sin(turns)
        deep = np.where(c > 0, near, far) + sharp * np.clip(c, 0, 1) ** 8
        net.append(np.stack([(wide + lift) * s, 0 * s + y, (deep + lift) * c], 1))
    return np.array(net)


def limbs(o: Outfit, coat: str) -> None:
    """Plates on forearms, gloves, boots."""
    j = o.joint
    boots(o, "boots", 0.26)
    for s in "lr":
        elbow, wrist = j[f"lowerarm.{s}"], j[f"hand.{s}"]
        rim = [(0, 0.004), (0, 0.040), (0.15, 0.028), (0.8, 0.020), (1, 0.034), (1, 0.004)]
        start, end = elbow + (wrist - elbow) * 0.15, elbow + (wrist - elbow) * 0.95
        o.cuff(coat, start, end, (f"lowerarm.{s}",), rim, 9, edge=0.03)
        bare(o, "glove", f"hand.{s}", 0.09, 0.004)


def guard(o: Outfit, _hands: dict) -> None:
    """Plate over mail, a closed helmet with a plume, a tall shield."""
    j = o.joint
    trunk = o.share(*ARMS)
    o.shell("trousers", lambda p: np.minimum(0.98 - p[:, 1], p[:, 1] - 0.22), 0.014, thin=0.22)
    sleeves = o.share("upperarm.l", "upperarm.r", "lowerarm.l", "lowerarm.r", size=0.2)
    o.shell(
        "mail",
        lambda p: np.minimum(sleeves(p) + 0.05, 0.42 - np.abs(p[:, 0])),
        lambda p: 0.016 + folds(p, 9, 0.006),
        thin=0.3,
    )
    tab(o, "mail", ROUND, 1.07, 0.36, 0.05, 15, 4, 0.024)
    limbs(o, "steel")
    for s in "lr":
        knee, foot = j[f"lowerleg.{s}"], j[f"foot.{s}"]
        rim = [(0, 0.004), (0, 0.030), (0.45, 0.034), (0.9, 0.030), (1, 0.042), (1, 0.01)]
        start, end = knee + (foot - knee) * 0.92, knee + (foot - knee) * 0.12
        o.cuff("steel", start, end, (f"lowerleg.{s}",), rim, 10, edge=0.03)
        front = knee + [0, 0.02, 0.05]
        o.shell(
            "steel", lambda p, c=front: 0.088 - np.linalg.norm((p - c) * [1, 0.8, 1], axis=1),
            0.036, 0.014, 2, "brass", 0.007, thin=0.5,
        )  # fmt: skip
        out = 1 if s == "l" else -1
        top = j[f"upperarm.{s}"] + [0.030 * out, 0.045, 0.0]
        o.shell(
            "plate", lambda p, c=top: 0.142 - np.linalg.norm(p - c, axis=1),
            0.060, 0.018, 4, "brass", 0.010, thin=0.4,
        )  # fmt: skip
        elbow = j[f"lowerarm.{s}"]
        start, end = top + (elbow - top) * 0.52, top + (elbow - top) * 0.80
        rim = [(0, 0.02), (0, 0.052), (1, 0.040), (1, 0.01)]
        o.cuff("steel", start, end, (f"upperarm.{s}",), rim, 10, edge=0.02)
    o.shell(
        "steel",
        lambda p: np.minimum(-trunk(p) + 0.02, np.minimum(p[:, 1] - 1.07, 1.50 - p[:, 1])),
        0.036, 0.016, 4, "brass", 0.008, thin=0.3,
    )  # fmt: skip
    collar = [
        (1.585, 0.078, 0.088, 0.088),
        (1.530, 0.088, 0.100, 0.100),
        (1.475, 0.135, 0.135, 0.130),
    ]
    o.sheet("steel", around(collar, np.linspace(*ROUND, 13)), "chest", back=0.010, edge=0.03)
    cut = lambda u: 1.12 - 0.40 * np.abs(u) ** 1.4  # noqa: E731
    tab(o, "cloth", (-0.52, 0.52), 1.08, 0.56, 0.07, 5, 5, 0.066, cut)
    tab(o, "cloth", (math.pi - 0.6, math.pi + 0.6), 1.08, 0.52, 0.07, 5, 4, 0.062, cut)
    belt = [(0, 0.03), (0, 0.062), (1, 0.062), (1, 0.03)]
    where = (0, 1.05, 0), (0, 1.105, 0), ("hips", "spine")
    o.cuff("leather", *where, belt, 16, bone="hips", edge=0.012)
    reach = o.hull(np.array([0, 1.075, 0]), UP, np.array([0.0]), ("hips", "spine"))[0][0]
    o.box("brass", np.array([0, 1.077, reach + 0.066]), (0.050, 0.042, 0.010), bone="hips")
    helmet(o)
    shield(o)
    sword(o)


HELMET = [
    (1.900, 0.004, 0.004, 0.004), (1.892, 0.045, 0.045, 0.060), (1.850, 0.088, 0.100, 0.120),
    (1.780, 0.110, 0.136, 0.152), (1.690, 0.114, 0.150, 0.158), (1.600, 0.108, 0.148, 0.150),
    (1.520, 0.124, 0.158, 0.150),
]  # fmt: skip


def helmet(o: Outfit) -> None:
    turns = np.linspace(*ROUND, 17)
    net = around(HELMET, turns, 0.022)
    edge = np.minimum(np.array([row[0] for row in HELMET]) - 1.52, 1.0)[:, None] * np.ones(17)
    o.sheet("plate", net, "head", back=0.010, edge=edge, fine=1.3)
    rows = [[y, *np.array([np.interp(y, *zip(*[(r[0], r[k]) for r in HELMET[::-1]], strict=True))
             for k in (1, 2, 3)])] for y in (1.722, 1.703, 1.672, 1.655)]  # fmt: skip
    wide = np.linspace(-1.12, 1.12, 9)
    o.sheet("gem", around(rows[1:3], wide, 0.022, 0.004), "head", fine=1.5)  # eyes in the dark
    for row in rows[:2], rows[2:]:
        o.sheet("brass", around(row, wide, 0.022, 0.012), "head", back=0.012, edge=0.02)
    keel = np.linspace(-0.13, 0.13, 3)
    rows = [HELMET[k] for k in (1, 2, 3, 4, 5, 6)]
    o.sheet("brass", around(rows, keel, 0.022, 0.014), "head", back=0.014, edge=0.02)
    low = around(HELMET[-1:], turns, 0.022, 0.004)[0]
    o.wire("brass", low[:-1], 0.010, closed=True, bone="head")
    for k in range(10):  # the plume
        a = -0.35 + 0.255 * k
        root = np.array([0, 1.745 + 0.150 * math.cos(a), -0.150 * math.sin(a) - 0.01])
        way = np.array([0, math.cos(a - 0.1), -math.sin(a - 0.1) - 0.75])
        for side in (-1, 1):
            tilt = np.array([0.30 * side, 0, 0])
            o.feather(
                "plume", root, way + tilt, np.array([side, 0.3, 0.2]), 0.21 + 0.011 * k,
                0.050, 0.25 * side * (1 if side > 0 else -1), "head", rows=4, tone=0.1 * k,
            )  # fmt: skip


def shield(o: Outfit) -> None:
    ahead, up, flat = o.body.held["l"].T
    middle = o.joint["handslot.l"] - flat * 0.075 - ahead * 0.05
    high = np.array([0.36, 0.33, 0.20, 0.04, -0.14, -0.32, -0.48])
    half = np.array([0.10, 0.215, 0.250, 0.250, 0.205, 0.120, 0.004])
    across = np.linspace(-1, 1, 7)
    net = []
    for y, w in zip(high, half, strict=True):
        x = across * w
        deep = 1.5 * x**2 + 0.10 * (y - 0.05) ** 2
        net.append(middle + np.outer(x, ahead) + up * y + np.outer(deep, flat))
    net = np.array(net)
    edge = half[:, None] * (1 - np.abs(across)) + 0.004
    o.sheet("enamel", net, "handslot.l", back=0.022, edge=edge, fine=1.6)
    rim = np.concatenate([net[0], net[1:-1, -1], net[-1, 3:4], net[-2:0:-1, 0]])
    o.wire("brass", rim - flat * 0.004, 0.016, closed=True, bone="handslot.l")
    knob = np.array([middle - flat * d + up * 0.045 for d in (-0.01, 0.018, 0.045, 0.060)])
    points, faces, _ = tube(knob, np.array([0.060, 0.056, 0.034, 0.004]), 8)
    o.add("brass", points, faces, "handslot.l", edge=0.02)


def sword(o: Outfit) -> None:
    turn = o.body.held["r"]
    edge, up, flat = turn.T
    fist = o.joint["handslot.r"]
    line = [(0.09, 0.040), (0.30, 0.036), (0.70, 0.034), (0.84, 0.026), (0.95, 0.001)]
    ways = (edge, None), (None, flat), (-edge, None), (None, -flat)
    net = np.array(
        [
            [fist + up * y + (a * w if a is not None else b * 0.010) for a, b in ways]
            for y, w in line
        ]
    )
    rows, sides = net.shape[:2]
    faces = squares(rows, sides, ring=True)[:, ::-1]
    o.add(
        "steel", net.reshape(-1, 3), faces, "handslot.r",
        uv=unrolled(net, ring=True)[:, ::-1], fine=1.3,
        edge=np.tile([0.002, 0.03, 0.002, 0.03], rows),
    )  # fmt: skip
    o.box("brass", fist + up * 0.085, (0.105, 0.016, 0.018), turn, "handslot.r")
    pipe(o, "leather", [fist - up * 0.085, fist + up * 0.08], 0.017, "handslot.r", 6)
    o.box("brass", fist - up * 0.105, (0.026, 0.026, 0.020), turn, "handslot.r")


def acolyte(o: Outfit, _hands: dict) -> None:
    """A long robe, nothing but two lights under the hood, and a crystal on a staff."""
    trunk = o.share(*ARMS)
    tab(o, "robe", ROUND, 1.10, 1.04, 0.13, 19, 7, 0.026)
    o.shell(
        "robe",
        lambda p: np.minimum(-trunk(p) + 0.05, np.minimum(p[:, 1] - 1.05, 1.56 - p[:, 1])),
        lambda p: 0.022 + folds(p, 8, 0.010),
        thin=0.25,
    )
    sleeves = o.share("upperarm.l", "upperarm.r", "lowerarm.l", "lowerarm.r", size=0.2)
    o.shell(
        "robe",
        lambda p: np.minimum(sleeves(p) + 0.05, 0.46 - np.abs(p[:, 0])),
        lambda p: 0.020 + folds(p, 9, 0.012),
        thin=0.3,
    )
    boots(o, "boots", 0.14)
    # Only what shows below the robe: a knee inside would come through it.
    o.shell("trousers", lambda p: np.minimum(0.36 - p[:, 1], p[:, 1] - 0.10), 0.010, thin=0.15)
    for s in "lr":
        elbow, wrist = o.joint[f"lowerarm.{s}"], o.joint[f"hand.{s}"]
        who = (f"lowerarm.{s}",)
        end = elbow + (wrist - elbow) * 1.02
        wide = [(0, 0.012), (0.35, 0.040), (0.8, 0.092), (0.8, 0.080), (0.4, 0.020)]
        o.cuff("robe", elbow - (wrist - elbow) * 0.05, end, who, wide, 12, edge=0.05)
        band = [(0, 0.080), (0, 0.096), (1, 0.112), (1, 0.090), (0, 0.075)]
        o.cuff("cloth", elbow + (wrist - elbow) * 0.80, end, who, band, 12, edge=0.05)
        bare(o, "glove", f"hand.{s}", 0.09, 0.003)
    cut = lambda u: 1.04 - 0.16 * np.abs(u) ** 1.5  # noqa: E731
    tab(o, "cloth", (-0.44, 0.44), 1.10, 0.90, 0.13, 5, 6, 0.052, cut)
    tab(o, "cloth", (math.pi - 0.5, math.pi + 0.5), 1.10, 0.90, 0.14, 5, 5, 0.050, cut)
    belt = [(0, 0.03), (0, 0.064), (1, 0.064), (1, 0.03)]
    where = (0, 1.075, 0), (0, 1.125, 0), ("hips", "spine")
    o.cuff("leather", *where, belt, 16, bone="hips", edge=0.012)
    reach = o.hull(np.array([0, 1.10, 0]), UP, np.array([0.0]), ("hips", "spine"))[0][0]
    o.box("brass", np.array([0, 1.10, reach + 0.068]), (0.044, 0.044, 0.010), bone="hips")
    o.box("gem", np.array([0, 1.10, reach + 0.078]), (0.020, 0.020, 0.010), bone="hips")
    out = unit(np.array([1.0, 0, 0.45]))
    frame = np.stack([np.cross(UP, out), UP, out], 1)
    book = out * 0.255 + UP * 0.97
    o.box("leather", book, (0.075, 0.095, 0.028), frame, "hips", edge=0.01)
    o.box("brass", book + out * 0.026, (0.030, 0.034, 0.008), frame, "hips")
    collar(o)
    hood(o, "cloth", [
        (1.862, 0.178, 0.104, 1.530, 0.098), (1.902, 0.120, 0.120, 1.520, 0.070),
        (1.918, 0.030, 0.128, 1.51, 0.030), (1.905, -0.055, 0.126, 1.50, -0.020),
        (1.850, -0.130, 0.110, 1.49, -0.065), (1.76, -0.180, 0.084, 1.48, -0.095),
        (1.62, -0.185, 0.040, 1.47, -0.115),
    ], columns=11)  # fmt: skip
    turns = np.linspace(0, 2 * math.pi, 9)
    face = np.array(
        [[(r * 0.105 * math.sin(a), 1.675 + r * 0.15 * math.cos(a), 0.055 + 0.03 * r) for a in turns
         ] for r in (0.02, 1.0)]
    )  # fmt: skip
    o.sheet("void", face, "head", fine=0.3)
    for s in (-1, 1):
        tilt = turned(AHEAD, s * 0.35)
        o.box("gem", np.array([s * 0.040, 1.700, 0.098]), (0.021, 0.0095, 0.010), tilt, "head")
    turns = np.linspace(-0.55, math.pi + 0.55, 14)  # a crescent behind the head
    line = np.stack([0.205 * np.cos(turns), 1.760 + 0.205 * np.sin(turns), 0 * turns - 0.115], 1)
    wide = 0.004 + 0.018 * np.sin(np.linspace(0, math.pi, 14)) ** 0.7
    pipe(o, "brass", line, wide, "head", 5, edge=0.02)
    for a in (0.5, math.pi / 2, math.pi - 0.5):
        way = np.array([math.cos(a), math.sin(a), 0])
        jewel(o, [0, 1.760, -0.115] + way * 0.235, way, 0.022, 0.05, "head")
    staff(o)


def collar(o: Outfit) -> None:
    """A short cape that lies on the shoulders."""
    turns = np.linspace(*ROUND, 19)[::-1]
    net, last = [], np.full(19, 1.56)
    for near in (0.075, 0.115, 0.155, 0.195, 0.225, 0.245):
        x, z = 1.30 * near * np.sin(turns), 0.95 * near * np.cos(turns) - 0.01
        y = np.array([above(o, a, b) for a, b in zip(x, z, strict=True)]) + 0.030
        y = np.where(y > 1.35, np.minimum(y, last), last - 0.062)
        y[1:-1] = 0.5 * y[1:-1] + 0.25 * (y[:-2] + y[2:])
        y[0] = y[-1] = y[[0, 1, -2]].mean()
        net.append(np.stack([x, y, z], 1))
        last = y
    net = np.array(net)
    edge = np.linspace(0.20, 0.0, len(net))[:, None] * np.ones(19)
    o.sheet("cloth", net, None, back=0.010, edge=edge)
    o.wire("brass", net[-1, :-1], 0.007, closed=True)


def jewel(o: Outfit, middle, way: np.ndarray, wide: float, long: float, bone: str) -> None:
    """A cut crystal with a point at each end."""
    middle = np.asarray(middle, dtype=float)
    line = np.array([middle + way * d for d in (-long, -0.25 * long, 0.35 * long, long)])
    points, faces, _ = tube(line, np.array([0.001, wide, wide * 0.92, 0.001]), 6)
    o.add("gem", points, faces, bone)


def staff(o: Outfit) -> None:
    turn = o.body.held["r"]
    side, up, flat = turn.T
    fist = o.joint["handslot.r"]
    line = fist + np.outer([-0.86, -0.4, 0.0, 0.4, 0.66], up)
    line = line + np.outer([0.0, 0.010, 0.0, -0.012, 0.0], side)
    pipe(o, "wood", line, [0.013, 0.016, 0.018, 0.019, 0.022], "handslot.r", 6, tone=0.6)
    for y, r in ((-0.86, 0.020), (-0.10, 0.025), (0.11, 0.025), (0.63, 0.032)):
        ends = [fist + up * (y + d) for d in (-0.022, 0.022)]
        pipe(o, "brass", ends, r, "handslot.r", 6, edge=0.01)
    for k in range(4):
        a = math.pi / 2 * k + 0.4
        out = math.cos(a) * side + math.sin(a) * flat
        spots = [(0.012, 0.62), (0.085, 0.70), (0.105, 0.82), (0.045, 0.95), (0.055, 1.00)]
        claw = o.bend([fist + out * x + up * y for x, y in spots], 7)
        pipe(o, "brass", claw, np.linspace(0.016, 0.004, 7), "handslot.r", 5, edge=0.02)
    jewel(o, fist + up * 0.83, up, 0.062, 0.150, "handslot.r")


__all__ = ["NAMES", "acolyte", "guard"]
