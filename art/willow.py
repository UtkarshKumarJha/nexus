"""Willow, a healer under a canopy of willow leaves, with a staff that is still alive."""

import math

import numpy as np
from body import NAMES
from tailor import UP, Outfit, folds, smooth, thinned, unit
from wardrobe import ARMS, PAINTS, ROUND, around, bare, boots, jewel, mantle, pipe, tab


def frond(
    o: Outfit,
    line,
    out,
    wide: float,
    bone,
    swing=(0.0, 0.0),
    leaves: int = 5,
    coat: str = "willow",
    **fields,
):
    """A twig with leaves on both sides that hangs along a line. `out` is where it looks to."""
    line = o.bend(line, 2 * leaves + 1)
    way = unit(np.gradient(line, axis=0))
    side = unit(np.cross(way, np.asarray(out, dtype=float)))
    face = np.cross(side, way)
    t = np.linspace(0, 1, len(line))
    half = wide * np.where(np.arange(len(line)) % 2, 1.0, 0.45) * (1 - 0.55 * t)
    half[0], half[-1] = 0.3 * wide, 0.002
    net = np.stack(
        [
            line + side * half[:, None] * s + face * (0.22 * half[:, None] * (s == 0))
            for s in (-1, 0, 1)
        ],
        1,
    )
    free = swing[0] + (swing[1] - swing[0]) * t[:, None] * np.ones(3)
    o.sheet(coat, net, bone, free, back=0.002, **fields)


def willow(o: Outfit, _hands: dict) -> None:
    trunk = o.share(*ARMS)
    tab(o, "gown", ROUND, 1.12, 1.03, 0.11, 21, 7, 0.022)
    o.shell(
        "gown",
        lambda p: np.minimum(-trunk(p) + 0.05, np.minimum(p[:, 1] - 1.06, 1.57 - p[:, 1])),
        lambda p: 0.016 + folds(p, 8, 0.007),
        thin=0.2, band=0.0,
    )  # fmt: skip
    o.shell(  # a bodice of bark
        "bark",
        lambda p: np.minimum(
            np.minimum(-trunk(p) + 0.01, p[:, 1] - 1.06), 1.33 + 0.35 * np.abs(p[:, 0]) - p[:, 1]
        ),
        0.028, 0.012, 3, "brass", 0.005, thin=0.3,
    )  # fmt: skip
    sleeves = o.share("upperarm.l", "upperarm.r", "lowerarm.l", "lowerarm.r", size=0.2)
    o.shell(
        "gown",
        lambda p: np.minimum(sleeves(p) + 0.05, 0.44 - np.abs(p[:, 0])),
        lambda p: 0.014 + folds(p, 9, 0.009),
        thin=0.25,
    )
    boots(o, "boots", 0.16)
    o.shell("trousers", lambda p: np.minimum(0.36 - p[:, 1], p[:, 1] - 0.12), 0.010, thin=0.15)
    for s in "lr":
        elbow, wrist = o.joint[f"lowerarm.{s}"], o.joint[f"hand.{s}"]
        who, along = (f"lowerarm.{s}",), wrist - elbow
        wide = [(0, 0.012), (0.35, 0.034), (0.75, 0.090), (0.75, 0.080), (0.4, 0.018)]
        o.cuff("gown", elbow - along * 0.05, elbow + along * 0.98, who, wide, 12, edge=0.05)
        band = [(0, 0.074), (0, 0.090), (1, 0.108), (1, 0.088), (0, 0.070)]
        o.cuff("cloth", elbow + along * 0.72, elbow + along * 0.95, who, band, 12, edge=0.05)
        bare(o, "face", f"hand.{s}", 0.09)
        for t in (0.55, 0.80):
            ends = elbow + along * t, elbow + along * (t + 0.10)
            o.cuff("bark", *ends, who, [(0, 0.002), (0, 0.012), (1, 0.012), (1, 0.002)], 10)
    cut = lambda u: 1.04 - 0.22 * np.abs(u) ** 1.5  # noqa: E731
    tab(o, "cloth", (-0.46, 0.46), 1.10, 0.88, 0.11, 5, 6, 0.050, cut)
    chance = np.random.default_rng(3)
    for row, (many, long, wide) in enumerate(((15, 0.62, 0.050), (14, 0.36, 0.046))):
        for i in range(many):  # a skirt of leaves, open in front
            a = 0.62 + (2 * math.pi - 1.24) * (i + 0.5 * (row % 2)) / (many - 1 + 0.5 * (row % 2))
            out = np.array([math.sin(a), 0, math.cos(a)])
            line = []
            for t in (0, 0.35, 0.7, 1.0):
                y = 1.10 - long * chance.uniform(0.92, 1.05) * t
                reach = o.hull(np.array([0, max(y, 0.62), 0]), UP, np.array([a]), HIPS)[0][0]
                line.append(out * (max(reach, 0.15) + 0.055 + 0.016 * row + 0.17 * t) + UP * y)
            frond(o, line, out, wide, legs(line, 9), leaves=4, tone=chance.random())
    belt = [(0, 0.03), (0, 0.062), (1, 0.062), (1, 0.03)]
    where = (0, 1.075, 0), (0, 1.125, 0), ("hips", "spine")
    o.cuff("leather", *where, belt, 18, bone="hips", edge=0.012)
    reach = o.hull(np.array([0, 1.10, 0]), UP, np.array([0.0]), ("hips", "spine"))[0][0]
    o.box("brass", np.array([0, 1.10, reach + 0.066]), (0.040, 0.034, 0.010), bone="hips")
    o.box("gem", np.array([0, 1.10, reach + 0.076]), (0.020, 0.017, 0.010), bone="hips")
    for a in (-1.05, -1.40, 1.15):  # small bottles
        out = np.array([math.sin(a), 0, math.cos(a)])
        far = o.hull(np.array([0, 1.08, 0]), UP, np.array([a]), ("hips", "spine"))[0][0]
        spot = out * (far + 0.085) + UP * 1.02
        line = [spot + UP * y for y in (-0.040, -0.036, 0.010, 0.028, 0.046)]
        pipe(o, "gem", line, [0.010, 0.024, 0.024, 0.010, 0.010], "hips", 6)
        pipe(o, "leather", [spot + UP * y for y in (0.046, 0.066)], 0.012, "hips", 6)
    head(o)
    canopy(o)
    mantle(o, [(0.150, 0.20, 0.040, 18), (0.100, 0.18, 0.038, 15)], "willow", 4)
    cloak(o)
    staff(o)


HIPS = ("hips", "spine", "upperleg.l", "upperleg.r", "lowerleg.l", "lowerleg.r")


def legs(line, rows: int) -> np.ndarray:
    """The weights of something that hangs from the hips, for a net with three columns."""
    line = np.asarray(line)
    x = np.repeat(np.interp(np.linspace(0, 1, rows), np.linspace(0, 1, len(line)), line[:, 0]), 3)
    pull = 0.8 * smooth(0, 0.8, np.repeat(np.linspace(0, 1, rows), 3))
    left = smooth(-0.09, 0.09, x)
    table = np.zeros((3 * rows, len(NAMES)))
    table[:, NAMES.index("hips")] = 1 - pull
    table[:, NAMES.index("upperleg.l")] = pull * left
    table[:, NAMES.index("upperleg.r")] = pull * (1 - left)
    return table


def head(o: Outfit) -> None:
    eye = np.mean(o.body.points[np.unique(np.ravel(o.body.groups["helper-l-eye"]))], 0)
    PAINTS["face"][1]["eye"] = PAINTS["eye"][1]["eye"] = (eye[0], -eye[2], eye[1])
    bare(o, "face", "head", 0.125, 0, lambda p: p[:, 2] > -0.02)
    for s in "lr":
        points, corners = thinned(o.body.points, o.body.group(f"helper-{s}-eye"), 0.5)
        o.add("eye", points, corners, "head")
    # hair: over the head and down the back, parted in the middle
    rows = [
        (1.838, 0.004, 0.010, 0.004), (1.824, 0.070, 0.100, 0.085), (1.780, 0.098, 0.128, 0.125),
        (1.700, 0.104, 0.100, 0.135), (1.600, 0.100, 0.075, 0.135), (1.500, 0.115, 0.060, 0.150),
        (1.400, 0.130, 0.030, 0.185), (1.260, 0.110, 0.000, 0.215), (1.130, 0.060, -0.05, 0.225),
    ]  # fmt: skip
    parted = (0, 0, 0.30, 0.62, 0.62, 0.62, 0.62, 0.62, 0.62)
    net = np.concatenate([around([row], np.linspace(a, 2 * math.pi - a, 15))
                          for row, a in zip(rows, parted, strict=True)])  # fmt: skip
    net += unit(net * [1, 0, 1]) * (0.010 * np.sin(np.linspace(0, 40, 15)))[None, :, None]
    table = np.zeros((net.shape[0] * 15, len(NAMES)))
    hold = smooth(1.42, 1.62, net[..., 1]).ravel()
    table[:, NAMES.index("head")], table[:, NAMES.index("chest")] = hold, 1 - hold
    free = 0.5 * smooth(1.5, 1.13, net[..., 1])
    o.sheet("hair", net, table, free, back=0.006, tone=0.5)
    for s in (-1, 1):  # and in front of the shoulders
        line = [(0.070 * s, 1.800, 0.080), (0.100 * s, 1.690, 0.085), (0.105 * s, 1.560, 0.095),
                (0.110 * s, 1.440, 0.135), (0.100 * s, 1.300, 0.150)]  # fmt: skip
        line = o.bend(line, 8)
        table = np.zeros((8 * 6, len(NAMES)))
        hold = smooth(1.45, 1.60, np.repeat(line[:, 1], 6))
        table[:, NAMES.index("head")], table[:, NAMES.index("chest")] = hold, 1 - hold
        pipe(o, "hair", line, [0.020, 0.026, 0.028, 0.030, 0.030, 0.026, 0.020, 0.004], table, 6)
        ends = [line[5] + UP * d for d in (0.014, -0.014)]
        pipe(o, "brass", ends, 0.034, "chest", 6)


def canopy(o: Outfit) -> None:
    """A crown of twigs, and leaves that hang from it around her like the branches of a tree."""
    chance = np.random.default_rng(8)
    turns = np.linspace(0, 2 * math.pi, 19)
    for k, (high, size) in enumerate(((1.800, 0.128), (1.822, 0.122))):
        wave = 0.012 * np.sin(5 * turns + 2.5 * k)
        ring = np.stack([size * np.sin(turns), high + wave, 1.12 * size * np.cos(turns) - 0.008], 1)
        pipe(o, "bark", ring, 0.013, "head", 5)
    for s in (-1, 1):  # branches that grow like antlers
        main = [(0.085 * s, 1.815, 0.060), (0.150 * s, 1.900, 0.070), (0.205 * s, 2.010, 0.030),
                (0.200 * s, 2.130, -0.030)]  # fmt: skip
        arms = [
            [(0.165 * s, 1.925, 0.066), (0.235 * s, 1.965, 0.110), (0.275 * s, 2.040, 0.120)],
            [(0.206 * s, 2.030, 0.020), (0.270 * s, 2.075, -0.010), (0.310 * s, 2.150, -0.020)],
            [(0.135 * s, 1.885, 0.070), (0.125 * s, 1.970, 0.110), (0.140 * s, 2.040, 0.130)],
        ]
        pipe(o, "bark", o.bend(main, 8), np.linspace(0.018, 0.006, 8), "head", 5)
        for line in arms:
            pipe(o, "bark", o.bend(line, 5), np.linspace(0.011, 0.004, 5), "head", 5)
        for line in (main, *arms):
            tip, way = np.array(line[-1]), unit(np.subtract(line[-1], line[-2]))
            jewel(o, tip + way * 0.016, way, 0.014, 0.030, "head")
        for t, x in ((0.4, 1), (0.6, -1), (0.8, 1), (0.95, -1)):
            root = o.bend(main, 21)[round(20 * t)]
            way = np.array([0.7 * s * x, 0.5, 0.4 * x])
            o.feather("willow", root, way, np.array([0, 0.6, 1.0]), 0.085, 0.017, 0.1, "head",
                      rows=4, tone=chance.random())  # fmt: skip
    for i in range(9):  # short ones over the crown
        a = 0.9 + (2 * math.pi - 1.8) * i / 8
        out = np.array([math.sin(a), 0, math.cos(a)])
        root = UP * (1.846 + 0.004 * (i % 2)) + out * 0.004
        o.feather("willow", root, out - 0.02 * UP, out * 0.2 + UP, 0.135, 0.040, 0.12, "head",
                  rows=4, tone=chance.random())  # fmt: skip
    for row, (many, low, far) in enumerate(((15, 1.36, 0.235), (12, 1.56, 0.200))):
        for i in range(many):
            a = 0.70 + (2 * math.pi - 1.40) * i / (many - 1)
            out = np.array([math.sin(a), 0, math.cos(a)])
            reach, down = far * chance.uniform(0.92, 1.06), low + chance.uniform(-0.05, 0.05)
            line = [out * 0.090 + UP * (1.825 + 0.012 * row), out * 0.75 * reach + UP * 1.835,
                    out * reach + UP * (1.835 + down) / 2,
                    out * reach * 0.98 + UP * down]  # fmt: skip
            frond(o, line, out + 0.6 * UP, 0.040, "head", (0.0, 0.6), 4, tone=chance.random())


def cloak(o: Outfit) -> None:
    """Long branches from the shoulders to the calves."""
    chance = np.random.default_rng(11)
    for row, (many, long, wide) in enumerate(((11, 1.12, 0.066), (9, 0.72, 0.062))):
        for i in range(many):
            u = 2 * i / (many - 1) - 1
            top = np.array([0.175 * u, 1.475 - 0.03 * u * u, -0.135 + 0.055 * abs(u) - 0.016 * row])
            drop = long * chance.uniform(0.9, 1.05)
            line = [top + np.array([0.13 * u * t, -drop * t, -0.10 * t**0.6 - 0.10 * t]) for t in
                    (0, 0.3, 0.65, 1.0)]  # fmt: skip
            hold = np.zeros((33, len(NAMES)))
            low = np.repeat(smooth(0.1, 0.8, np.linspace(0, 1, 11)), 3)
            hold[:, NAMES.index("chest")], hold[:, NAMES.index("hips")] = 1 - low, low
            out = np.array([0.35 * u, 0.1, -1.0])
            frond(o, line, out, wide, hold, (0.05, 0.9), 5, tone=chance.random())


def staff(o: Outfit) -> None:
    """A young tree without its roots: its top bends around a light."""
    side, up, flat = o.body.held["r"].T
    fist = o.joint["handslot.r"]

    def at(points):
        return np.array([fist + side * x + up * y + flat * z for x, y, z in points])

    stem = at([(0.02, -0.92, 0), (-0.012, -0.60, 0.008), (0.010, -0.25, -0.006), (0, 0, 0),
               (-0.010, 0.25, 0.006), (0.006, 0.52, 0)])  # fmt: skip
    line = o.bend(stem, 13)
    pipe(o, "bark", line, np.linspace(0.013, 0.023, 13), "handslot.r", 7)
    turns = np.linspace(0, 9 * math.pi, 34)  # a second stem winds around it
    spine = np.stack(
        [np.interp(np.linspace(0, 1, 34), np.linspace(0, 1, 13), c) for c in line.T], 1
    )
    twine = spine + 0.024 * (np.cos(turns)[:, None] * side + np.sin(turns)[:, None] * flat)
    pipe(o, "wood", twine[4:], 0.0075, "handslot.r", 4, tone=0.6)
    hook = o.bend(at([(0.006, 0.52, 0), (-0.075, 0.66, 0), (-0.070, 0.84, 0), (0.050, 0.93, 0),
                      (0.150, 0.86, 0), (0.150, 0.74, 0), (0.090, 0.70, 0)]), 17)  # fmt: skip
    pipe(o, "bark", hook, np.linspace(0.023, 0.006, 17), "handslot.r", 7)
    spike = o.bend(at([(-0.075, 0.80, 0), (-0.150, 0.90, 0.02), (-0.165, 1.02, 0)]), 5)
    pipe(o, "bark", spike, np.linspace(0.014, 0.003, 5), "handslot.r", 5)
    jewel(o, at([(0.040, 0.775, 0)])[0], up, 0.052, 0.095, "handslot.r")
    for k in range(5):  # a flower around the light
        a = 2 * math.pi * k / 5
        out = math.cos(a) * side + math.sin(a) * flat
        o.feather("cloth", at([(0.040, 0.690, 0)])[0], out * 0.55 + up, out, 0.12, 0.034, 0.25,
                  "handslot.r", rows=4, tone=0.6)  # fmt: skip
    chance = np.random.default_rng(2)
    for t in (3, 7, 10, 13):
        for way in (-1, 1):
            root = hook[t]
            lean = side * chance.uniform(-0.5, 0.5) + flat * way * 0.8 - up * 0.7
            line = [root, root + lean * 0.05, root + lean * 0.08 - up * 0.12]
            frond(
                o, line, flat * way + 0.3 * up, 0.022, "handslot.r", leaves=3, tone=chance.random()
            )
