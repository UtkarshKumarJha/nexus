"""Bastion, a walking castle: plate, towers of stone on the shoulders, a shield like a gate."""

import math

import numpy as np
from body import NAMES
from forge import squares
from tailor import AHEAD, UP, Outfit, folds, smooth, unit, unrolled
from wardrobe import ARMS, ROUND, around, bare, boots, pipe, tab


def frame(up: np.ndarray, ahead: np.ndarray = AHEAD) -> np.ndarray:
    """Three axes as columns: to the left, `up`, and ahead as far as `up` allows."""
    up = unit(np.asarray(up, dtype=float))
    left = unit(np.cross(up, ahead))
    return np.stack([left, up, np.cross(left, up)], 1)


def turret(o: Outfit, coat: str, foot, up, radius: float, high: float, many: int, bone: str):
    """The top of a round tower, with battlements."""
    axes, foot = frame(up), np.asarray(foot, dtype=float)
    turns = np.linspace(0, 2 * math.pi, 14, endpoint=False)
    flat = np.stack([np.sin(turns), 0 * turns, np.cos(turns)], 1)
    rows = [(0.82, -0.55), (1.0, 0.0), (1.0, 1.0), (0.78, 1.0), (0.78, 0.45), (0.01, 0.40)]
    net = np.array([foot + (flat * r * radius + UP * y * high) @ axes.T for r, y in rows])
    faces = squares(len(rows), 14, ring=True)
    edge = np.repeat([0.05, 0.004, 0.004, 0.004, 0.03, 0.05], 14)
    o.add(coat, net.reshape(-1, 3), faces, bone, uv=unrolled(net, ring=True), edge=edge)
    o.wire("brass", net[1], 0.055 * radius, closed=True, bone=bone)
    for i in range(many):
        a = 2 * math.pi * (i + 0.5) / many
        out = np.array([math.sin(a), 0, math.cos(a)])
        turn = axes @ np.stack([np.cross(UP, out), UP, out], 1)
        half = (1.75 * radius / many, 0.42 * high, 0.125 * radius)
        middle = foot + axes @ (out * 0.89 * radius + UP * 1.40 * high)
        o.box(coat, middle, half, turn, bone, cut=0.2, tone=0.2 + 0.6 * ((i * 0.37) % 1))


def bastion(o: Outfit, _hands: dict) -> None:
    j = o.joint
    trunk = o.share(*ARMS)
    o.shell("trousers", lambda p: np.minimum(1.0 - p[:, 1], p[:, 1] - 0.42), 0.014, thin=0.22)
    sleeves = o.share("upperarm.l", "upperarm.r", "lowerarm.l", "lowerarm.r", size=0.2)
    o.shell(
        "mail",
        lambda p: np.minimum(sleeves(p) + 0.05, 0.50 - np.abs(p[:, 0])),
        lambda p: 0.016 + folds(p, 9, 0.006),
        thin=0.3,
    )
    tab(o, "mail", ROUND, 1.07, 0.42, 0.06, 17, 4, 0.026)
    boots(o, "iron", 0.16, 0.022)
    for s in "lr":
        out = 1 if s == "l" else -1
        hip, knee, foot = j[f"upperleg.{s}"], j[f"lowerleg.{s}"], j[f"foot.{s}"]
        o.shell(  # the thigh
            "iron",
            lambda p, a=hip, b=knee, x=out: np.minimum(
                np.minimum(p[:, 1] - b[1] - 0.085, a[1] - 0.10 - p[:, 1]),
                10 * (x * p[:, 0] - 0.03),
            ),
            0.034, 0.014, 2, "brass", 0.007, thin=0.35,
        )  # fmt: skip
        rim = [(0, 0.004), (0, 0.044), (0.08, 0.036), (0.45, 0.044), (0.9, 0.044), (1, 0.060),
               (1, 0.01)]  # fmt: skip
        start, end = knee + (foot - knee) * 0.90, knee + (foot - knee) * 0.12
        o.cuff("iron", start, end, (f"lowerleg.{s}",), rim, 12, edge=0.03)
        for t in (0.80, 0.22):
            a = knee + (foot - knee) * t
            band = [(0, 0.03), (0, 0.054), (1, 0.054), (1, 0.03)]
            o.cuff("brass", a, a + (knee - foot) * 0.05, (f"lowerleg.{s}",), band, 12)
        front = knee + [0, 0.02, 0.05]
        o.shell(
            "plate", lambda p, c=front: 0.098 - np.linalg.norm((p - c) * [1, 0.8, 1], axis=1),
            0.054, 0.016, 2, "brass", 0.008, thin=0.5,
        )  # fmt: skip
        elbow, wrist = j[f"lowerarm.{s}"], j[f"hand.{s}"]
        rim = [(0, 0.004), (0, 0.042), (0.15, 0.040), (0.75, 0.034), (1, 0.058), (1, 0.01)]
        start, end = elbow + (wrist - elbow) * 0.22, elbow + (wrist - elbow) * 1.0
        o.cuff("iron", start, end, (f"lowerarm.{s}",), rim, 12, edge=0.03)
        a = elbow + (wrist - elbow) * 0.80
        band = [(0, 0.03), (0, 0.052), (1, 0.060), (1, 0.03)]
        o.cuff("brass", a, a + (wrist - elbow) * 0.10, (f"lowerarm.{s}",), band, 12)
        bare(o, "blackened", f"hand.{s}", 0.10, 0.009)
        shoulder(o, s, out)
    o.shell(
        "iron",
        lambda p: np.minimum(-trunk(p) + 0.03, np.minimum(p[:, 1] - 1.05, 1.52 - p[:, 1])),
        0.050, 0.018, 4, "brass", 0.009, thin=0.3,
    )  # fmt: skip
    o.shell(  # a second plate over the belly
        "plate",
        lambda p: np.minimum(
            np.minimum(p[:, 1] - 1.08, 1.34 - 0.55 * np.abs(p[:, 0]) - p[:, 1]),
            np.minimum(0.17 - np.abs(p[:, 0]), 10 * (p[:, 2] - 0.02)),
        ),
        0.066, 0.016, 3, "brass", 0.008, thin=0.5,
    )  # fmt: skip
    chest = o.hull(np.array([0, 1.375, 0]), UP, np.array([0.0]), ("chest", "spine"))[0][0]
    castle(o, np.array([0, 1.36, chest + 0.058]), frame(UP), 0.62, "chest")
    collar = [
        (1.620, 0.100, 0.115, 0.110),
        (1.560, 0.108, 0.122, 0.120),
        (1.490, 0.170, 0.165, 0.160),
    ]
    o.sheet("iron", around(collar, np.linspace(*ROUND, 15)), "chest", back=0.012, edge=0.03)
    cut = lambda u: 1.06 - 0.20 * np.abs(u) ** 2.0  # noqa: E731
    tab(o, "cloth", (-0.48, 0.48), 1.08, 0.66, 0.08, 6, 6, 0.074, cut)
    for s in (-1, 1):  # plates that hang from the belt
        for k, (a, long) in enumerate(((0.92, 0.30), (1.55, 0.33), (2.15, 0.30))):
            tab(
                o, "iron", (s * (a - 0.34), s * (a + 0.34))[:: 1 if s > 0 else -1],
                1.075, long, 0.07, 5, 3, 0.056 + 0.008 * (k % 2),
            )  # fmt: skip
    belt = [(0, 0.03), (0, 0.074), (1, 0.074), (1, 0.03)]
    where = (0, 1.045, 0), (0, 1.115, 0), ("hips", "spine")
    o.cuff("leather", *where, belt, 20, bone="hips", edge=0.012)
    reach = o.hull(np.array([0, 1.08, 0]), UP, np.array([0.0]), ("hips", "spine"))[0][0]
    o.box("brass", np.array([0, 1.08, reach + 0.080]), (0.062, 0.050, 0.012), bone="hips")
    o.box("gem", np.array([0, 1.08, reach + 0.092]), (0.026, 0.022, 0.010), bone="hips")
    cape(o)
    helm(o)
    gate(o)
    hammer(o)


def shoulder(o: Outfit, s: str, out: int) -> None:
    """A tower on each shoulder, and plates below it."""
    bone = f"upperarm.{s}"
    top, elbow = o.joint[bone] + [0.050 * out, 0.045, 0.0], o.joint[f"lowerarm.{s}"]
    first = len(o.parts)
    o.shell(
        "stone", lambda p: 0.158 - np.linalg.norm(p - top, axis=1),
        0.082, 0.030, 4, "brass", 0.012, thin=0.4,
    )  # fmt: skip
    up = np.array([0.62 * out, 1.0, 0.0])
    turret(o, "stone", top + unit(up) * 0.098, up, 0.150, 0.050, 8, bone)
    o.box("gem", top + unit(up) * 0.124, (0.046, 0.014, 0.046), frame(up), bone)
    hold = np.zeros(len(NAMES))  # one piece, halfway between the shoulder and the arm
    hold[[NAMES.index(f"shoulder.{s}"), NAMES.index(bone)]] = 0.5
    for part in o.parts[first:]:
        part["weights"] = np.tile(hold, (len(part["points"]), 1))
    start, end = top + (elbow - top) * 0.54, top + (elbow - top) * 0.84
    rim = [(0, 0.02), (0, 0.066), (0.8, 0.056), (0.9, 0.064), (1, 0.060), (1, 0.02)]
    edge = np.repeat([0.03, 0.03, 0.03, 0.03, 0.0, 0.0], 12)
    o.cuff("plate", start, end, (bone,), rim, 12, edge=edge)


def cape(o: Outfit) -> None:
    """Heavy cloth from both shoulders down to the ankles."""
    rows, columns = 10, 13
    s, u = np.meshgrid(np.linspace(0, 1, rows), np.linspace(1, -1, columns), indexing="ij")
    wide = 0.215 + 0.21 * s**0.8
    x = u * wide
    y = 1.525 - 1.27 * s - 0.05 * np.abs(u) ** 2 * (1 - s)
    crease = np.sin(u * 9.5 + 0.7) + 0.4 * np.sin(u * 17 + 2.0)
    y -= 0.03 * s * np.sin(u * 9.5 + 0.7)
    z = -0.165 - 0.05 * smooth(0, 0.12, s) - 0.15 * s**1.3 + (0.07 + 0.08 * s) * np.abs(u) ** 2.2
    z -= 0.034 * smooth(0.05, 0.6, s) * crease
    net = np.stack([x, y, z], -1)
    edge = np.minimum((1 - np.abs(u)) * wide, (1 - s) * 1.27) + 0.001
    hold = np.zeros((rows * columns, len(NAMES)))  # it hangs down when he bends over
    low = smooth(0.08, 0.75, s).ravel()
    hold[:, NAMES.index("chest")], hold[:, NAMES.index("hips")] = 1 - low, low
    o.sheet("cloth", net[:, ::-1], hold, 0.9 * s**1.4, back=0.012, edge=edge[:, ::-1])
    pipe(o, "brass", net[0, ::2] + [0, 0.004, 0], 0.016, "chest", 6)


HELM = [
    (1.870, 0.108, 0.126, 0.128), (1.790, 0.120, 0.148, 0.150), (1.690, 0.128, 0.166, 0.160),
    (1.600, 0.120, 0.160, 0.154), (1.500, 0.146, 0.182, 0.162),
]  # fmt: skip


def helm(o: Outfit) -> None:
    """A closed helmet with the top of a tower."""

    def row(y: float) -> tuple[float, ...]:
        high, *sizes = zip(*HELM[::-1], strict=True)
        return (y, *(float(np.interp(y, high, size)) for size in sizes))

    turns = np.linspace(*ROUND, 17)
    edge = np.minimum(np.array([r[0] for r in HELM]) - 1.50, 1.0)[:, None] * np.ones(17)
    o.sheet("plate", around(HELM, turns, 0.020), "head", back=0.010, edge=edge, fine=1.3)
    wide = np.linspace(-1.05, 1.05, 9)
    o.sheet("gem", around((row(1.712), row(1.688)), wide, 0.020, 0.004), "head", fine=1.5)
    for high, low in ((1.738, 1.714), (1.686, 1.662)):
        net = around((row(high), row(low)), wide, 0.020, 0.014)
        o.sheet("brass", net, "head", back=0.014, edge=0.02)
    keel = np.linspace(-0.15, 0.15, 3)
    low = around([row(y) for y in (1.662, 1.600, 1.500)], keel, 0.020, 0.014)
    o.sheet("brass", low, "head", back=0.014, edge=0.02)
    high = around([row(y) for y in (1.850, 1.790, 1.738)], keel, 0.020, 0.014)
    o.sheet("brass", high, "head", back=0.014, edge=0.02)
    o.wire("brass", around(HELM[-1:], turns, 0.020, 0.004)[0][:-1], 0.012, True, "head")
    turret(o, "stone", [0, 1.862, -0.002], UP, 0.146, 0.036, 8, "head")


def castle(o: Outfit, middle, axes: np.ndarray, size: float, bone: str) -> None:
    """The sign of Bastion, raised: a tower with three battlements and a lit gate."""
    for paint, x, y, z, *half in (
        ("brass", 0, -0.02, 0, 0.055, 0.110, 0.012), ("brass", 0, 0.105, 0, 0.085, 0.030, 0.016),
        ("brass", -0.062, 0.155, 0, 0.021, 0.028, 0.016),
        ("brass", 0, 0.155, 0, 0.021, 0.028, 0.016),
        ("brass", 0.062, 0.155, 0, 0.021, 0.028, 0.016),
        ("gem", 0, -0.075, 0.010, 0.022, 0.050, 0.008),
        ("brass", 0, -0.140, 0, 0.080, 0.018, 0.016),
    ):  # fmt: skip
        spot = np.asarray(middle) + axes @ (np.array([x, y, z]) * size)
        o.box(paint, spot, np.array(half) * size, axes, bone)


def gate(o: Outfit) -> None:
    """A shield as tall as a door, with battlements."""
    ahead, up, flat = o.body.held["l"].T
    middle = o.joint["handslot.l"] - flat * 0.085 - ahead * 0.04 - up * 0.02
    high = np.array([0.50, 0.44, 0.15, -0.15, -0.42, -0.54])
    half = np.array([0.285, 0.305, 0.310, 0.310, 0.300, 0.215])
    across = np.linspace(-1, 1, 7)

    def spot(x, y, lift=0.0):
        return (
            middle
            + np.multiply.outer(x, ahead)
            + up * y
            + np.multiply.outer(1.15 * x**2 - lift, flat)
        )

    net = np.array([spot(across * w, y) for y, w in zip(high, half, strict=True)])
    edge = np.minimum(
        half[:, None] * (1 - np.abs(across)), np.minimum(0.5 - high, high + 0.54)[:, None]
    )
    o.sheet("plate", net, "handslot.l", back=0.026, edge=np.maximum(edge, 0) + 0.003, fine=1.4)
    rim = np.concatenate([net[0], net[1:-1, -1], net[-1, ::-1], net[-2:0:-1, 0]])
    o.wire("iron", rim + flat * 0.013, 0.028, closed=True, bone="handslot.l", edge=0.02)
    axes = np.stack([-ahead, up, -flat], 1)
    for x in (-0.215, -0.072, 0.072, 0.215):
        lean = unit(-flat + 2.3 * x * ahead)
        turn = np.stack([np.cross(up, lean), up, lean], 1)
        o.box("iron", spot(np.float64(x), 0.555, 0.0), (0.046, 0.045, 0.024), turn, "handslot.l")
    for y in (0.36, -0.36):
        xs = np.linspace(-0.30, 0.30, 7)
        band = np.array([spot(xs, y + d, 0.012) for d in (0.028, -0.028)])
        o.sheet("brass", band, "handslot.l", back=0.012, edge=0.02)
        for x in (-0.24, -0.12, 0.12, 0.24):
            o.box("iron", spot(np.float64(x), y, 0.018), (0.014, 0.014, 0.012), axes, "handslot.l")
    castle(o, spot(np.float64(0), -0.01, 0.016), axes, 1.55, "handslot.l")


def hammer(o: Outfit) -> None:
    """A block of the castle's wall on a shaft."""
    turn = o.body.held["r"]
    ahead, up, flat = turn.T
    fist = o.joint["handslot.r"]
    pipe(
        o,
        "wood",
        [fist + up * y for y in (-0.30, 0.0, 0.40, 0.80)],
        0.021,
        "handslot.r",
        8,
        tone=0.3,
    )
    grip = [fist + up * y for y in (-0.12, -0.11, 0.11, 0.12)]
    pipe(o, "glove", grip, [0.02, 0.026, 0.026, 0.02], "handslot.r", 8)
    for y, r in ((-0.30, 0.034), (0.50, 0.032)):
        pipe(o, "brass", [fist + up * (y + d) for d in (-0.03, -0.028, 0.028, 0.03)],
             [0.015, r, r, 0.015], "handslot.r", 8)  # fmt: skip
    head = fist + up * 0.69
    o.box("stone", head, (0.185, 0.105, 0.098), turn, "handslot.r", cut=0.22, fine=1.3)
    for x in (-0.150, 0.150):
        o.box("iron", head + ahead * x, (0.024, 0.116, 0.109), turn, "handslot.r", cut=0.15)
    o.box("brass", head, (0.034, 0.117, 0.110), turn, "handslot.r", cut=0.15)
    for side in (-1, 1):
        for x in (-0.082, 0.082):
            o.box(
                "gem",
                head + ahead * x + flat * 0.096 * side,
                (0.024, 0.052, 0.007),
                turn,
                "handslot.r",
            )
    o.box("brass", head + up * 0.130, (0.030, 0.024, 0.030), turn, "handslot.r")
