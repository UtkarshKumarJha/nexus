"""The soldiers of a wave: three who fight with shields, and an acolyte with a staff.
Both armies wear the same: the light below them says whose they are."""

import math

import numpy as np
from body import NAMES, turned
from forge import squares, tube
from tailor import AHEAD, UP, Outfit, folds, unit, unrolled
from wardrobe import ARMS, ROUND, above, around, bare, boots, hood, jewel, pipe, tab


def limbs(o: Outfit, coat: str) -> None:
    """Plates on forearms, gloves, boots."""
    j = o.joint
    boots(o, "sabaton", 0.26, strap="")
    for s in "lr":
        elbow, wrist = j[f"lowerarm.{s}"], j[f"hand.{s}"]
        rim = [(0, 0.004), (0, 0.040), (0.15, 0.028), (0.8, 0.020), (1, 0.034), (1, 0.004)]
        start, end = elbow + (wrist - elbow) * 0.15, elbow + (wrist - elbow) * 0.95
        o.cuff(coat, start, end, (f"lowerarm.{s}",), rim, 9, edge=0.03)
        bare(o, "glove", f"hand.{s}", 0.09, 0.004)


def guard(o: Outfit, _hands: dict) -> None:
    """A closed helmet with a plume, a tall shield with a point, a sword."""
    armour(o, "ochre")
    helmet(o)
    shield(o, "ochre shield", KITE, 1.5)
    sword(o)


def veteran(o: Outfit, _hands: dict) -> None:
    """An iron hat with a wide brim, a mantle on his shoulders, a round shield, an axe."""
    armour(o, "chestnut", shoulders=0.0)
    collar(o, "chestnut", 0.068)  # above the breastplate
    iron_hat(o)
    round_shield(o)
    axe(o)


def bulwark(o: Outfit, _hands: dict) -> None:
    """A helmet like a bucket with a crest from ear to ear, a shield like a door, a mace."""
    armour(o, "forest", shoulders=1.2)
    great_helm(o)
    shield(o, "forest shield", DOOR, 2.4)
    mace(o)


def armour(o: Outfit, coat: str, shoulders: float = 1.0) -> None:
    """Plate over mail. `shoulders` is how large the plates there are, 0 for none."""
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
    limbs(o, "iron")
    for s in "lr":
        knee, foot = j[f"lowerleg.{s}"], j[f"foot.{s}"]
        rim = [(0, 0.004), (0, 0.030), (0.45, 0.034), (0.9, 0.030), (1, 0.042), (1, 0.01)]
        start, end = knee + (foot - knee) * 0.92, knee + (foot - knee) * 0.12
        o.cuff("iron", start, end, (f"lowerleg.{s}",), rim, 10, edge=0.03)
        front = knee + [0, 0.02, 0.05]
        o.shell(
            "iron", lambda p, c=front: 0.088 - np.linalg.norm((p - c) * [1, 0.8, 1], axis=1),
            0.036, 0.014, 2, "brass", 0.007, thin=0.5,
        )  # fmt: skip
        out = 1 if s == "l" else -1
        top = j[f"upperarm.{s}"] + [0.030 * out, 0.045, 0.0]
        if shoulders:
            o.shell(
                "iron", lambda p, c=top: 0.142 * shoulders - np.linalg.norm(p - c, axis=1),
                0.060 * shoulders, 0.018, 4, "brass", 0.010, thin=0.4,
            )  # fmt: skip
        elbow = j[f"lowerarm.{s}"]
        start, end = top + (elbow - top) * 0.52, top + (elbow - top) * 0.80
        rim = [(0, 0.02), (0, 0.052), (1, 0.040), (1, 0.01)]
        o.cuff("iron", start, end, (f"upperarm.{s}",), rim, 10, edge=0.02)
    o.shell(
        "iron",
        lambda p: np.minimum(-trunk(p) + 0.02, np.minimum(p[:, 1] - 1.07, 1.50 - p[:, 1])),
        0.036, 0.016, 4, "brass", 0.008, thin=0.3,
    )  # fmt: skip
    collar = [
        (1.585, 0.078, 0.088, 0.088),
        (1.530, 0.088, 0.100, 0.100),
        (1.475, 0.135, 0.135, 0.130),
    ]
    o.sheet("iron", around(collar, np.linspace(*ROUND, 13)), "chest", back=0.010, edge=0.03)
    cut = lambda u: 1.12 - 0.40 * np.abs(u) ** 1.4  # noqa: E731
    tab(o, coat, (-0.52, 0.52), 1.08, 0.56, 0.07, 5, 5, 0.066, cut)
    tab(o, coat, (math.pi - 0.6, math.pi + 0.6), 1.08, 0.52, 0.07, 5, 4, 0.062, cut)
    belt = [(0, 0.03), (0, 0.062), (1, 0.062), (1, 0.03)]
    where = (0, 1.05, 0), (0, 1.105, 0), ("hips", "spine")
    o.cuff("leather", *where, belt, 16, bone="hips", edge=0.012)
    reach = o.hull(np.array([0, 1.075, 0]), UP, np.array([0.0]), ("hips", "spine"))[0][0]
    o.box("brass", np.array([0, 1.077, reach + 0.066]), (0.050, 0.042, 0.010), bone="hips")


HELMET = [
    (1.900, 0.004, 0.004, 0.004), (1.892, 0.045, 0.045, 0.060), (1.850, 0.088, 0.100, 0.120),
    (1.780, 0.110, 0.136, 0.152), (1.690, 0.114, 0.150, 0.158), (1.600, 0.108, 0.148, 0.150),
    (1.520, 0.124, 0.158, 0.150),
]  # fmt: skip


def helmet(o: Outfit) -> None:
    turns = np.linspace(*ROUND, 17)
    net = around(HELMET, turns, 0.022)
    edge = np.minimum(np.array([row[0] for row in HELMET]) - 1.52, 1.0)[:, None] * np.ones(17)
    o.sheet("steel", net, "head", back=0.010, edge=edge, fine=1.3)
    rows = [[y, *np.array([np.interp(y, *zip(*[(r[0], r[k]) for r in HELMET[::-1]], strict=True))
             for k in (1, 2, 3)])] for y in (1.722, 1.703, 1.672, 1.655)]  # fmt: skip
    wide = np.linspace(-1.12, 1.12, 9)
    o.sheet("amber", around(rows[1:3], wide, 0.022, 0.004), "head", fine=1.5)  # eyes in the dark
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
                "swan", root, way + tilt, np.array([side, 0.3, 0.2]), 0.21 + 0.011 * k,
                0.050, 0.25 * side * (1 if side > 0 else -1), "head", rows=4, tone=0.1 * k,
            )  # fmt: skip


HAT = [
    (1.945, 0.004, 0.004, 0.004), (1.936, 0.040, 0.046, 0.052), (1.895, 0.092, 0.108, 0.118),
    (1.830, 0.120, 0.144, 0.156), (1.790, 0.128, 0.152, 0.164), (1.778, 0.170, 0.196, 0.206),
    (1.742, 0.222, 0.246, 0.254),
]  # fmt: skip


def iron_hat(o: Outfit) -> None:
    """The mail below it leaves nothing but two eyes."""
    turns = np.linspace(*ROUND, 17)
    o.sheet("mail", around(HELMET[3:], turns, 0.022, -0.004), "head", back=0.010, fine=1.3)
    for s in (-1, 1):
        a = 0.36 * s + np.linspace(-0.17, 0.17, 3)
        rows = [(1.699, 0.113, 0.145, 0.150), (1.678, 0.113, 0.149, 0.150)]
        o.sheet("amber", around(rows, a, 0.022, 0.006), "head", fine=1.5)
    edge = np.array([1, 1, 1, 1, 0.09, 0.07, 0.022])[:, None] * np.ones(17)
    o.sheet("iron", around(HAT, turns), "head", back=0.010, edge=edge, fine=1.3)
    band = [(y, *(w + 0.007 for w in HAT[4][1:])) for y in (1.822, 1.792)]
    o.sheet("brass", around(band, turns), "head", back=0.010, edge=0.02)
    o.wire("brass", around(HAT[-1:], turns)[0][:-1], 0.009, closed=True, bone="head")
    for a in (0, math.pi / 2, math.pi, -math.pi / 2):  # ribs up to the knob
        rows = [HAT[k] for k in (1, 2, 3, 4)]
        o.sheet("brass", around(rows, a + np.array([-0.09, 0.09]), 0, 0.007), "head", edge=0.02)
    knob = np.array([[0, y, 0] for y in (1.930, 1.952, 1.975, 1.992)])
    points, faces, _ = tube(knob, np.array([0.026, 0.024, 0.014, 0.001]), 6)
    o.add("brass", points, faces, "head", edge=0.02)


BUCKET = [
    (1.918, 0.004, 0.004, 0.004), (1.914, 0.088, 0.108, 0.114), (1.898, 0.112, 0.136, 0.144),
    (1.780, 0.124, 0.148, 0.158), (1.690, 0.127, 0.158, 0.160), (1.600, 0.124, 0.156, 0.154),
    (1.520, 0.118, 0.148, 0.146),
]  # fmt: skip


def great_helm(o: Outfit) -> None:
    turns = np.linspace(*ROUND, 17)
    edge = np.minimum(np.array([row[0] for row in BUCKET]) - 1.52, 1.0)[:, None] * np.ones(17)
    o.sheet("steel", around(BUCKET, turns, 0.030), "head", back=0.010, edge=edge, fine=1.3)
    rows = [(y, *(np.interp(y, *zip(*[(r[0], r[k]) for r in BUCKET[::-1]], strict=True))
                  for k in (1, 2, 3))) for y in (1.732, 1.704, 1.680, 1.652)]  # fmt: skip
    wide = np.linspace(-1.0, 1.0, 9)
    o.sheet("amber", around(rows[1:3], wide, 0.030, 0.004), "head", fine=1.5)
    for row in rows[:2], rows[2:]:
        o.sheet("brass", around(row, wide, 0.030, 0.012), "head", back=0.012, edge=0.02)
    keel = np.linspace(-0.12, 0.12, 3)
    o.sheet("brass", around(BUCKET[2:], keel, 0.030, 0.014), "head", back=0.014, edge=0.02)
    for row in BUCKET[2], BUCKET[-1]:
        line = around([row], turns, 0.030, 0.004)[0]
        o.wire("brass", line[:-1], 0.010, closed=True, bone="head")
    for k in range(9):  # the crest
        a = 0.36 * (k - 4)
        way = np.array([math.sin(a), math.cos(a), 0.0])
        root = np.array([0, 1.80, -0.02]) + way * [0.105, 0.105, 0]
        for side in (-1, 1):
            tilt = np.array([0, 0, 0.16 * side])
            o.feather(
                "rook", root, way + tilt, np.array([0, 0.2, side]), 0.26 - 0.010 * abs(k - 4),
                0.056, 0.10, "head", rows=4, tone=0.1 * abs(k - 4),
            )  # fmt: skip


# Shields: how high, and half as wide as there.
KITE = (
    np.array([0.36, 0.33, 0.20, 0.04, -0.14, -0.32, -0.48]),
    np.array([0.10, 0.215, 0.250, 0.250, 0.205, 0.120, 0.004]),
)
DOOR = (
    np.array([0.42, 0.40, 0.22, 0.02, -0.18, -0.40, -0.42]),
    np.array([0.200, 0.235, 0.245, 0.245, 0.245, 0.235, 0.200]),
)


def shield(o: Outfit, coat: str, shape: tuple[np.ndarray, np.ndarray], bent: float) -> None:
    ahead, up, flat = o.body.held["l"].T
    middle = o.joint["handslot.l"] - flat * 0.075 - ahead * 0.05
    high, half = shape
    across = np.linspace(-1, 1, 7)
    net = []
    for y, w in zip(high, half, strict=True):
        x = across * w
        deep = bent * x**2 + 0.10 * (y - 0.05) ** 2
        net.append(middle + np.outer(x, ahead) + up * y + np.outer(deep, flat))
    net = np.array(net)
    edge = half[:, None] * (1 - np.abs(across)) + 0.004
    o.sheet(coat, net, "handslot.l", back=0.022, edge=edge, fine=1.6)
    low = net[-1, 3:4] if half[-1] < 0.01 else net[-1, ::-1]
    rim = np.concatenate([net[0], net[1:-1, -1], low, net[-2:0:-1, 0]])
    o.wire("brass", rim + flat * 0.010, 0.018, closed=True, bone="handslot.l")
    boss(o, middle, flat, up)


def round_shield(o: Outfit) -> None:
    ahead, up, flat = o.body.held["l"].T
    middle = o.joint["handslot.l"] - flat * 0.075 - ahead * 0.03
    turns = np.linspace(0, 2 * math.pi, 17)
    ring = np.outer(np.cos(turns), ahead) + np.outer(np.sin(turns), up)
    far = np.array([0.03, 0.13, 0.22, 0.30])
    net = middle + far[:, None, None] * ring + (1.1 * far**2)[:, None, None] * flat
    edge = (0.30 - far)[:, None] * np.ones(17)
    o.sheet("linen shield", net, "handslot.l", back=0.022, edge=edge, fine=1.6)
    o.wire("brass", net[-1, :-1] + flat * 0.010, 0.020, closed=True, bone="handslot.l")
    for k in range(0, 16, 4):  # bands of iron across it
        o.wire("steel", net[:, k + 2] - flat * 0.004, 0.010, bone="handslot.l")
    boss(o, middle - up * 0.045, flat, up)


def boss(o: Outfit, middle: np.ndarray, flat: np.ndarray, up: np.ndarray) -> None:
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


def axe(o: Outfit) -> None:
    turn = o.body.held["r"]
    ahead, up, flat = turn.T
    fist = o.joint["handslot.r"]
    pipe(o, "wood", [fist + up * y for y in (-0.18, 0.2, 0.74)], 0.018, "handslot.r", 6, tone=0.6)
    # Away from the handle: how far, from where, up to where, half as thick.
    blade = (0.0, 0.52, 0.66, 0.026), (0.09, 0.53, 0.67, 0.018), (0.17, 0.46, 0.74, 0.011)
    net = np.array(
        [
            [
                fist + ahead * x + way
                for way in (
                    up * (low + high) / 2 + flat * b,
                    up * high,
                    up * (low + high) / 2 - flat * b,
                    up * low,
                )
            ]
            for x, low, high, b in (*blade, (0.225, 0.40, 0.79, 0.0005))
        ]
    )
    faces = squares(*net.shape[:2], ring=True)[:, ::-1]
    o.add(
        "steel", net.reshape(-1, 3), faces, "handslot.r",
        uv=unrolled(net, ring=True)[:, ::-1], fine=1.3,
        edge=np.repeat([0.05, 0.05, 0.03, 0.002], 4),
    )  # fmt: skip
    spike = [fist + up * 0.60 - ahead * x for x in (0.0, 0.05, 0.13)]
    pipe(o, "steel", spike, [0.024, 0.018, 0.001], "handslot.r", 4, edge=0.02)
    for y in (0.50, 0.69, -0.17):
        ends = [fist + up * (y + d) for d in (-0.016, 0.016)]
        pipe(o, "brass", ends, 0.027, "handslot.r", 6, edge=0.01)


def mace(o: Outfit) -> None:
    turn = o.body.held["r"]
    ahead, up, flat = turn.T
    fist = o.joint["handslot.r"]
    pipe(o, "leather", [fist - up * 0.11, fist + up * 0.10], 0.018, "handslot.r", 6)
    pipe(o, "steel", [fist + up * 0.10, fist + up * 0.62], 0.015, "handslot.r", 6)
    o.box("brass", fist - up * 0.125, (0.026, 0.022, 0.026), turn, "handslot.r")
    pipe(o, "brass", [fist + up * 0.10, fist + up * 0.125], 0.028, "handslot.r", 6, edge=0.01)
    for k in range(6):  # blades around its head
        a = math.pi / 3 * k
        out, side = (
            math.cos(a) * ahead + math.sin(a) * flat,
            math.cos(a) * flat - math.sin(a) * ahead,
        )
        frame = np.stack([out, up, side], 1)
        middle = fist + up * 0.56 + out * 0.045
        o.box("steel", middle, (0.052, 0.088, 0.010), frame, "handslot.r", cut=1.0, edge=0.01)
    tip = [fist + up * y for y in (0.62, 0.66, 0.73)]
    pipe(o, "brass", tip, [0.034, 0.028, 0.001], "handslot.r", 6, edge=0.02)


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
    boots(o, "boots", 0.14, strap="")  # a robe hides them
    # Only what shows below the robe: a knee inside would come through it.
    o.shell("trousers", lambda p: np.minimum(0.36 - p[:, 1], p[:, 1] - 0.10), 0.010, thin=0.15)
    for s in "lr":
        elbow, wrist = o.joint[f"lowerarm.{s}"], o.joint[f"hand.{s}"]
        who = (f"lowerarm.{s}",)
        end = elbow + (wrist - elbow) * 1.02
        wide = [(0, 0.012), (0.35, 0.040), (0.8, 0.092), (0.8, 0.080), (0.4, 0.020)]
        o.cuff("robe", elbow - (wrist - elbow) * 0.05, end, who, wide, 12, edge=0.05)
        band = [(0, 0.080), (0, 0.096), (1, 0.112), (1, 0.090), (0, 0.075)]
        o.cuff("linen", elbow + (wrist - elbow) * 0.80, end, who, band, 12, edge=0.05)
        bare(o, "glove", f"hand.{s}", 0.09, 0.003)
    cut = lambda u: 1.04 - 0.16 * np.abs(u) ** 1.5  # noqa: E731
    tab(o, "linen", (-0.44, 0.44), 1.10, 0.90, 0.13, 5, 6, 0.052, cut)
    tab(o, "linen", (math.pi - 0.5, math.pi + 0.5), 1.10, 0.90, 0.14, 5, 5, 0.050, cut)
    belt = [(0, 0.03), (0, 0.064), (1, 0.064), (1, 0.03)]
    where = (0, 1.075, 0), (0, 1.125, 0), ("hips", "spine")
    o.cuff("leather", *where, belt, 16, bone="hips", edge=0.012)
    reach = o.hull(np.array([0, 1.10, 0]), UP, np.array([0.0]), ("hips", "spine"))[0][0]
    o.box("brass", np.array([0, 1.10, reach + 0.068]), (0.044, 0.044, 0.010), bone="hips")
    o.box("amber", np.array([0, 1.10, reach + 0.078]), (0.020, 0.020, 0.010), bone="hips")
    out = unit(np.array([1.0, 0, 0.45]))
    frame = np.stack([np.cross(UP, out), UP, out], 1)
    book = out * 0.255 + UP * 0.97
    o.box("leather", book, (0.075, 0.095, 0.028), frame, "hips", edge=0.01)
    o.box("brass", book + out * 0.026, (0.030, 0.034, 0.008), frame, "hips")
    collar(o, "linen")
    hood(o, "linen", [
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
        o.box("amber", np.array([s * 0.040, 1.700, 0.098]), (0.021, 0.0095, 0.010), tilt, "head")
    turns = np.linspace(-0.55, math.pi + 0.55, 14)  # a crescent behind the head
    line = np.stack([0.205 * np.cos(turns), 1.760 + 0.205 * np.sin(turns), 0 * turns - 0.115], 1)
    wide = 0.004 + 0.018 * np.sin(np.linspace(0, math.pi, 14)) ** 0.7
    pipe(o, "brass", line, wide, "head", 5, edge=0.02)
    for a in (0.5, math.pi / 2, math.pi - 0.5):
        way = np.array([math.cos(a), math.sin(a), 0])
        jewel(o, [0, 1.760, -0.115] + way * 0.235, way, 0.022, 0.05, "head", "amber")
    staff(o)


def collar(o: Outfit, coat: str, lift: float = 0.030) -> None:
    """A short cape that lies on the shoulders, so far above the skin."""
    turns = np.linspace(*ROUND, 19)[::-1]
    net, last = [], np.full(19, 1.56)
    for near in (0.075, 0.115, 0.155, 0.195, 0.225, 0.245):
        x, z = 1.30 * near * np.sin(turns), 0.95 * near * np.cos(turns) - 0.01
        y = np.array([above(o, a, b) for a, b in zip(x, z, strict=True)]) + lift
        y = np.where(y > 1.35, np.minimum(y, last), last - 0.062)
        y[1:-1] = 0.5 * y[1:-1] + 0.25 * (y[:-2] + y[2:])
        y[0] = y[-1] = y[[0, 1, -2]].mean()
        net.append(np.stack([x, y, z], 1))
        last = y
    net = np.array(net)
    edge = np.linspace(0.20, 0.0, len(net))[:, None] * np.ones(19)
    o.sheet(coat, net, None, back=0.010, edge=edge)
    o.wire("brass", net[-1, :-1], 0.007, closed=True)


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
    jewel(o, fist + up * 0.83, up, 0.062, 0.150, "handslot.r", "amber")


__all__ = ["NAMES", "acolyte", "bulwark", "guard", "veteran"]
