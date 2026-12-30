"""Bastion, the last mason of a fallen castle, who wears what is left of its walls."""

import math

import numpy as np
from body import NAMES
from tailor import AHEAD, UP, Outfit, folds, smooth, unit
from wardrobe import ARMS, ROUND, around, bare, boots, face, hair, pipe, scalp, tab


def frame(up: np.ndarray, ahead: np.ndarray = AHEAD) -> np.ndarray:
    """Three axes as columns: to the left, `up`, and ahead as far as `up` allows."""
    up = unit(np.asarray(up, dtype=float))
    left = unit(np.cross(up, ahead))
    return np.stack([left, up, np.cross(left, up)], 1)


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
    boots(o, "gun sabaton", 0.16, 0.022, strap="")
    for s in "lr":
        out = 1 if s == "l" else -1
        hip, knee, foot = j[f"upperleg.{s}"], j[f"lowerleg.{s}"], j[f"foot.{s}"]
        o.shell(  # the thigh
            "gunmetal",
            lambda p, a=hip, b=knee, x=out: np.minimum(
                np.minimum(p[:, 1] - b[1] - 0.085, a[1] - 0.10 - p[:, 1]),
                10 * (x * p[:, 0] - 0.03),
            ),
            0.034, 0.014, 2, "brass", 0.007, thin=0.35,
        )  # fmt: skip
        rim = [(0, 0.004), (0, 0.044), (0.08, 0.036), (0.45, 0.044), (0.9, 0.044), (1, 0.060),
               (1, 0.01)]  # fmt: skip
        start, end = knee + (foot - knee) * 0.90, knee + (foot - knee) * 0.12
        o.cuff("gunmetal", start, end, (f"lowerleg.{s}",), rim, 12, edge=0.03)
        for t in (0.80, 0.22):
            a = knee + (foot - knee) * t
            band = [(0, 0.03), (0, 0.054), (1, 0.054), (1, 0.03)]
            o.cuff("brass", a, a + (knee - foot) * 0.05, (f"lowerleg.{s}",), band, 12)
        front = knee + [0, 0.02, 0.05]
        o.shell(
            "burnished", lambda p, c=front: 0.098 - np.linalg.norm((p - c) * [1, 0.8, 1], axis=1),
            0.054, 0.016, 2, "brass", 0.008, thin=0.5,
        )  # fmt: skip
        elbow, wrist = j[f"lowerarm.{s}"], j[f"hand.{s}"]
        rim = [(0, 0.004), (0, 0.042), (0.15, 0.040), (0.75, 0.034), (1, 0.058), (1, 0.01)]
        start, end = elbow + (wrist - elbow) * 0.22, elbow + (wrist - elbow) * 1.0
        o.cuff("gunmetal", start, end, (f"lowerarm.{s}",), rim, 12, edge=0.03)
        a = elbow + (wrist - elbow) * 0.80
        band = [(0, 0.03), (0, 0.052), (1, 0.060), (1, 0.03)]
        o.cuff("brass", a, a + (wrist - elbow) * 0.10, (f"lowerarm.{s}",), band, 12)
        bare(o, "blackened", f"hand.{s}", 0.10, 0.009)
        shoulder(o, s, out)
    o.shell(
        "gunmetal",
        lambda p: np.minimum(-trunk(p) + 0.03, np.minimum(p[:, 1] - 1.05, 1.52 - p[:, 1])),
        0.050, 0.018, 4, "brass", 0.009, thin=0.3,
    )  # fmt: skip
    o.shell(  # a second plate over the belly
        "burnished",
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
    o.sheet("gunmetal", around(collar, np.linspace(*ROUND, 15)), "chest", back=0.012, edge=0.03)
    cut = lambda u: 1.06 - 0.20 * np.abs(u) ** 2.0  # noqa: E731
    tab(o, "violet", (-0.48, 0.48), 1.08, 0.66, 0.08, 6, 6, 0.074, cut)
    for s in (-1, 1):  # plates that hang from the belt
        for k, (a, long) in enumerate(((0.92, 0.30), (1.55, 0.33), (2.15, 0.30))):
            tab(
                o, "gunmetal", (s * (a - 0.34), s * (a + 0.34))[:: 1 if s > 0 else -1],
                1.075, long, 0.07, 5, 3, 0.056 + 0.008 * (k % 2),
            )  # fmt: skip
    belt = [(0, 0.03), (0, 0.074), (1, 0.074), (1, 0.03)]
    where = (0, 1.045, 0), (0, 1.115, 0), ("hips", "spine")
    o.cuff("leather", *where, belt, 20, bone="hips", edge=0.012)
    reach = o.hull(np.array([0, 1.08, 0]), UP, np.array([0.0]), ("hips", "spine"))[0][0]
    o.box("brass", np.array([0, 1.08, reach + 0.080]), (0.062, 0.050, 0.012), bone="hips")
    o.box("ember", np.array([0, 1.08, reach + 0.092]), (0.026, 0.022, 0.010), bone="hips")
    cape(o)
    head(o)
    gate(o)
    hammer(o)


def shoulder(o: Outfit, s: str, out: int) -> None:
    """A piece of the castle's wall on each shoulder, and plates below it."""
    bone = f"upperarm.{s}"
    top, elbow = o.joint[bone] + [0.050 * out, 0.045, 0.0], o.joint[f"lowerarm.{s}"]
    first = len(o.parts)
    o.shell(
        "highgate", lambda p: 0.158 - np.linalg.norm(p - top, axis=1),
        0.082, 0.030, 4, "brass", 0.012, thin=0.4,
    )  # fmt: skip
    for k, (angle, high) in enumerate(((-0.75, 0.036), (0.0, 0.052), (0.75, 0.036))):  # battlements
        lean = unit(np.array([0.80 * out, 1.0, 0.95 * math.sin(angle)]))
        o.box("highgate", top + lean * 0.116, (0.030, high, 0.046), frame(lean), bone, cut=0.2,
              tone=0.3 + 0.2 * k)  # fmt: skip
    for angle in (-0.42, 0.42):  # and embers between them
        lean = unit(np.array([0.80 * out, 1.0, 0.95 * math.sin(angle)]))
        o.box("ember", top + lean * 0.100, (0.018, 0.016, 0.020), frame(lean), bone)
    hold = np.zeros(len(NAMES))  # one piece, halfway between the shoulder and the arm
    hold[[NAMES.index(f"shoulder.{s}"), NAMES.index(bone)]] = 0.5
    for part in o.parts[first:]:
        part["weights"] = np.tile(hold, (len(part["points"]), 1))
    start, end = top + (elbow - top) * 0.54, top + (elbow - top) * 0.84
    rim = [(0, 0.02), (0, 0.066), (0.8, 0.056), (0.9, 0.064), (1, 0.060), (1, 0.02)]
    edge = np.repeat([0.03, 0.03, 0.03, 0.03, 0.0, 0.0], 12)
    o.cuff("burnished", start, end, (bone,), rim, 12, edge=edge)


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
    o.sheet("violet", net[:, ::-1], hold, 0.9 * s**1.4, back=0.012, edge=edge[:, ::-1])
    pipe(o, "brass", net[0, ::2] + [0, 0.004, 0], 0.016, "chest", 6)


def head(o: Outfit) -> None:
    """An old man with a beard that nobody has cut since the gate fell."""
    eye = face(o, "umber", 0.16)
    hair(  # cropped
        o, "silver", scalp(eye), lambda p: (0.6 * p[0], -0.25, -1.0), 44,
        lambda p: (0.058, 0.021), seed=2, lift=0.008,
    )  # fmt: skip

    def beard(p: np.ndarray) -> np.ndarray:
        low, side = eye[1] - 0.077 - p[:, 1], np.abs(p[:, 0])
        cheek = low + np.clip(side - 0.030, 0, 0.035) * 1.9  # up to the ears
        return np.minimum(np.minimum(cheek, p[:, 1] - 1.52), 3 * (p[:, 2] - 0.005))

    hair(
        o, "silver", beard, lambda p: (-0.5 * p[0], -1.0, 0.45 if p[2] > 0.06 else 0.25), 46,
        lambda p: (0.085 + 0.13 * max(1 - abs(p[0]) / 0.06, 0), 0.024), seed=6, lift=0.014,
    )  # fmt: skip
    for s in (-1, 1):
        lip = np.array([0.004 * s, eye[1] - 0.052, eye[2] + 0.026])
        o.feather("silver", lip, np.array([0.9 * s, -0.75, -0.15]), AHEAD, 0.085,
                  0.013, 0.10, "head",
                  rows=5, tone=0.8)  # fmt: skip
        # two braids with a ring at each end
        line = o.bend([(0.026 * s, eye[1] - 0.115, 0.100), (0.040 * s, 1.500, 0.165),
                       (0.046 * s, 1.400, 0.205), (0.040 * s, 1.300, 0.215)], 9)  # fmt: skip
        wide = 0.017 + 0.004 * np.cos(np.arange(9) * math.pi)
        wide[-1] = 0.004
        pipe(o, "silver", line, wide, "head", 6)
        pipe(o, "brass", [line[6] + UP * d for d in (0.013, 0.012, -0.012, -0.013)],
             [0.012, 0.022, 0.022, 0.012], "head", 8)  # fmt: skip


def castle(o: Outfit, middle, axes: np.ndarray, size: float, bone: str) -> None:
    """The sign of Bastion, raised: a tower with three battlements and a lit gate."""
    for paint, x, y, z, *half in (
        ("brass", 0, -0.02, 0, 0.055, 0.110, 0.012), ("brass", 0, 0.105, 0, 0.085, 0.030, 0.016),
        ("brass", -0.062, 0.155, 0, 0.021, 0.028, 0.016),
        ("brass", 0, 0.155, 0, 0.021, 0.028, 0.016),
        ("brass", 0.062, 0.155, 0, 0.021, 0.028, 0.016),
        ("ember", 0, -0.075, 0.010, 0.022, 0.050, 0.008),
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
    o.sheet("burnished", net, "handslot.l", back=0.026, edge=np.maximum(edge, 0) + 0.003, fine=1.4)
    rim = np.concatenate([net[0], net[1:-1, -1], net[-1, ::-1], net[-2:0:-1, 0]])
    o.wire("gunmetal", rim + flat * 0.013, 0.028, closed=True, bone="handslot.l", edge=0.02)
    axes = np.stack([-ahead, up, -flat], 1)
    for x in (-0.215, -0.072, 0.072, 0.215):
        lean = unit(-flat + 2.3 * x * ahead)
        turn = np.stack([np.cross(up, lean), up, lean], 1)
        o.box(
            "gunmetal", spot(np.float64(x), 0.555, 0.0), (0.046, 0.045, 0.024), turn, "handslot.l"
        )
    for y in (0.36, -0.36):
        xs = np.linspace(-0.30, 0.30, 7)
        band = np.array([spot(xs, y + d, 0.012) for d in (0.028, -0.028)])
        o.sheet("brass", band, "handslot.l", back=0.012, edge=0.02)
        for x in (-0.24, -0.12, 0.12, 0.24):
            o.box(
                "gunmetal", spot(np.float64(x), y, 0.018), (0.014, 0.014, 0.012), axes, "handslot.l"
            )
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
    o.box("highgate", head, (0.185, 0.105, 0.098), turn, "handslot.r", cut=0.22, fine=1.3)
    for x in (-0.150, 0.150):
        o.box("gunmetal", head + ahead * x, (0.024, 0.116, 0.109), turn, "handslot.r", cut=0.15)
    o.box("brass", head, (0.034, 0.117, 0.110), turn, "handslot.r", cut=0.15)
    for side in (-1, 1):
        for x in (-0.082, 0.082):
            o.box(
                "ember",
                head + ahead * x + flat * 0.096 * side,
                (0.024, 0.052, 0.007),
                turn,
                "handslot.r",
            )
    o.box("brass", head + up * 0.130, (0.030, 0.024, 0.030), turn, "handslot.r")
