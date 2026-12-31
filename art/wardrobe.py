"""What characters have in common: materials, and pieces such as skirts, boots and hoods."""

import math

import numpy as np
from body import NAMES
from forge import smooth, tube
from tailor import AHEAD, UP, Outfit, folds, normals, thinned, unit, unrolled

LEGS = tuple(f"{b}.{s}" for b in ("upperleg", "lowerleg", "foot", "toes") for s in "lr")
ARMS = tuple(f"{b}.{s}" for b in ("upperarm", "lowerarm", "hand") for s in "lr")
TRUNK = ("hips", "spine", "chest", "shoulder.l", "shoulder.r", "neck")
MACRO = "macrodetails/"
ROUND = (-math.pi, math.pi)
BRASS, STEEL, DARK = (0.80, 0.52, 0.22), (0.56, 0.58, 0.62), (0.16, 0.165, 0.18)
LINEN = (0.33, 0.265, 0.165)

# Materials: a shader of paint.osl with its numbers, how deep its relief is, metal or not, its glow.
PAINTS = {
    "leather": ("hide", {}, 0.0015, 0, 0),
    "boots": (
        "hide",
        {"dark": (0.030, 0.019, 0.012), "bright": (0.165, 0.098, 0.056), "crease": 1.0},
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
    "trousers": ("weave", {"thread": (0.120, 0.102, 0.080), "crease": 1.0}, 0.001, 0, 0),
    "brass": ("steel", {"tint": BRASS, "dirt": (0.07, 0.040, 0.016)}, 0.001, 1, 0),
    "steel": ("steel", {"tint": STEEL}, 0.001, 1, 0),
    "sabaton": ("steel", {"tint": (0.37, 0.38, 0.41), "lames": 0.036}, 0.001, 1, 0),
    "iron": ("steel", {"tint": (0.37, 0.38, 0.41)}, 0.001, 1, 0),
    "blackened": ("steel", {"tint": DARK, "worked": 0.6}, 0.001, 1, 0),
    "eye": ("eyes", {}, 0, 0, 0),
    "wood": ("shaft", {}, 0.0008, 0, 0),
    "string": ("plain", {"one": (0.7, 0.66, 0.55), "two": (0.5, 0.46, 0.36)}, 0, 0, 0),
    "mail": ("steel", {"tint": (0.27, 0.275, 0.29), "worked": 1.0}, 0.002, 1, 0),
    "robe": ("weave", {"thread": (0.105, 0.070, 0.046), "crease": 0.5}, 0.001, 0, 0),
    "hair": ("shaft", {"dark": (0.050, 0.028, 0.016), "bright": (0.22, 0.125, 0.062)}, 0.001, 0, 0),
    "bark": ("shaft", {"dark": (0.035, 0.026, 0.019), "bright": (0.20, 0.150, 0.105)}, 0.003, 0, 0),
    # The soldiers: what the same mills and smiths made for both armies
    "ochre": ("weave", {"thread": (0.36, 0.185, 0.030), "second": LINEN, "band": 1.0}, 0.001, 0, 0),
    "linen": ("weave", {"thread": LINEN, "second": (0.13, 0.065, 0.03), "band": 1.0}, 0.001, 0, 0),
    "chestnut": (
        "weave",
        {"thread": (0.15, 0.066, 0.028), "second": LINEN, "band": 1.0},
        0.001,
        0,
        0,
    ),
    "forest": ("weave", {"thread": (0.030, 0.075, 0.035), "band": 1.0}, 0.001, 0, 0),
    "ochre shield": ("enamel", {"field_": (0.36, 0.185, 0.030), "sign": LINEN}, 0.0015, 0, 0),
    "linen shield": ("enamel", {"field_": LINEN, "sign": (0.13, 0.065, 0.03)}, 0.0015, 0, 0),
    "forest shield": ("enamel", {"field_": (0.030, 0.075, 0.035)}, 0.0015, 0, 0),
    "swan": ("plume", {"vane": LINEN, "bar": (0.16, 0.09, 0.04), "bars": 2.0}, 0.0006, 0, 0),
    "rook": ("plume", {"vane": (0.05, 0.05, 0.055), "rim": (0.20, 0.19, 0.18)}, 0.0006, 0, 0),
    "amber": ("gem", {"hue": (1.0, 0.60, 0.16)}, 0, 0, 1),
    # Kestrel: the coat of a falcon, and the green-blue of mountain lakes
    "petrol": ("weave", {"thread": (0.012, 0.125, 0.130), "band": 1.0}, 0.001, 0, 0),
    "saffron": ("weave", {"thread": (0.56, 0.215, 0.022)}, 0.001, 0, 0),
    # Three large fields that can be told apart from far away: cream, rust, and a back of slate.
    "falcon": (
        "plume",
        {
            "vane": (0.50, 0.40, 0.26),
            "bar": (0.32, 0.18, 0.08),
            "rim": (0.62, 0.53, 0.39),
            "bars": 1.0,
        },
        0.0006,
        0,
        0,
    ),
    "covert": (
        "plume",
        {
            "vane": (0.40, 0.130, 0.032),
            "bar": (0.24, 0.066, 0.016),
            "rim": (0.52, 0.22, 0.070),
            "bars": 1.0,
            "tip": (0.070, 0.030, 0.016),
            "tips": 0.8,
        },
        0.0006,
        0,
        0,
    ),
    "pinion": (
        "plume",
        {
            "vane": (0.036, 0.110, 0.180),
            "bar": (0.020, 0.062, 0.110),
            "rim": (0.060, 0.160, 0.240),
            "bars": 2.0,
            "tip": (0.46, 0.41, 0.31),
            "tips": 0.8,
        },
        0.0006,
        0,
        0,
    ),
    "fletch": (
        "plume",
        {"vane": (0.62, 0.56, 0.44), "bar": (0.30, 0.10, 0.02), "bars": 3.0},
        0.0006,
        0,
        0,
    ),
    "tan": (
        "flesh",
        {
            "pale": (0.40, 0.205, 0.120),
            "flush": (0.36, 0.115, 0.070),
            "beard": 0.25,
            "hair": (0.016, 0.011, 0.009),
            "marks": 0.92,
        },
        0.0004,
        0,
        0,
    ),
    "raven": (
        "shaft",
        {"dark": (0.010, 0.007, 0.006), "bright": (0.085, 0.052, 0.034)},
        0.001,
        0,
        0,
    ),
    "turquoise": ("gem", {"hue": (0.02, 0.55, 0.50)}, 0, 0, 1),
    # Bastion: grey stone, dark steel, violet of the old kings, and embers
    "violet": ("weave", {"thread": (0.105, 0.026, 0.150), "band": 1.0}, 0.001, 0, 0),
    "burnished": ("steel", {"tint": (0.40, 0.385, 0.36)}, 0.001, 1, 0),
    "gunmetal": ("steel", {"tint": (0.19, 0.20, 0.225)}, 0.001, 1, 0),
    "gun sabaton": ("steel", {"tint": (0.24, 0.25, 0.28), "lames": 0.042}, 0.001, 1, 0),
    "highgate": (
        "granite",
        {"dark": (0.030, 0.030, 0.034), "bright": (0.150, 0.148, 0.152)},
        0.003,
        0,
        0,
    ),
    "umber": (
        "flesh",
        {
            "pale": (0.155, 0.074, 0.043),
            "flush": (0.130, 0.042, 0.028),
            "beard": 0.0,
            "hair": (0.46, 0.44, 0.41),
        },
        0.0004,
        0,
        0,
    ),
    "silver": ("shaft", {"dark": (0.15, 0.145, 0.14), "bright": (0.52, 0.505, 0.475)}, 0.001, 0, 0),
    "ember": ("gem", {"hue": (1.0, 0.24, 0.02)}, 0, 0, 1),
    # Willow: leaves, wool as white as cherry blossom, and hair like copper
    "wool": ("weave", {"thread": (0.70, 0.64, 0.50), "band": 1.0}, 0.001, 0, 0),
    "emerald": ("weave", {"thread": (0.018, 0.120, 0.050), "band": 1.0}, 0.001, 0, 0),
    "leaf": (
        "plume",
        {
            "vane": (0.030, 0.130, 0.032),
            "bar": (0.012, 0.062, 0.020),
            "rim": (0.070, 0.210, 0.050),
            "bars": 1.0,
            "tip": (0.17, 0.27, 0.045),
            "tips": 0.8,
        },
        0.0006,
        0,
        0,
    ),
    "petal": (
        "plume",
        {
            "vane": (0.78, 0.42, 0.46),
            "bar": (0.60, 0.14, 0.24),
            "rim": (0.88, 0.74, 0.72),
            "bars": 0.0,
        },
        0.0006,
        0,
        0,
    ),
    "copper": (
        "shaft",
        {"dark": (0.130, 0.026, 0.008), "bright": (0.56, 0.150, 0.034)},
        0.001,
        0,
        0,
    ),
    "fair": (
        "flesh",
        {
            "pale": (0.58, 0.355, 0.255),
            "beard": 0.0,
            "hair": (0.17, 0.055, 0.022),
            "freckles": 0.45,
        },
        0.0004,
        0,
        0,
    ),
    "dew": ("gem", {"hue": (0.08, 0.75, 0.20)}, 0, 0, 1),
    # the creatures
    "river": (
        "granite",
        {"dark": (0.022, 0.028, 0.034), "bright": (0.135, 0.152, 0.165), "moss": 0.10, "lush": 1.3},
        0.008,
        0,
        0,
    ),
    "wet": (
        "granite",
        {
            "dark": (0.014, 0.017, 0.018),
            "bright": (0.070, 0.078, 0.078),
            "moss": -0.05,
            "lush": 1.2,
        },
        0.008,
        0,
        0,
    ),
    "moss": ("moss", {}, 0.010, 0, 0),
    "rind": ("rind", {}, 0.008, 0, 0),
    "trunk": (
        "bark",
        {"dark": (0.022, 0.016, 0.011), "bright": (0.150, 0.108, 0.072), "moss": 0.12, "fine": 5.0},
        0.008,
        0,
        0,
    ),
    "rune": (
        "plain",
        {"one": (0.0005, 0.50, 0.36), "two": (0.0005, 0.34, 0.46), "shine": 0.16},
        0,
        0,
        4,
    ),
    "lantern": (
        "plain",
        {"one": (0.60, 0.115, 0.001), "two": (0.60, 0.070, 0.001), "shine": 0.16},
        0,
        0,
        2,
    ),
    "weed": (
        "plume",
        {
            "vane": (0.050, 0.110, 0.026),
            "bar": (0.016, 0.042, 0.014),
            "rim": (0.17, 0.24, 0.07),
            "bars": 1.0,
        },
        0.0006,
        0,
        0,
    ),
    "bone": ("shaft", {"dark": (0.24, 0.205, 0.150), "bright": (0.68, 0.61, 0.47)}, 0.001, 0, 0),
    "horn": (
        "shaft",
        {"dark": (0.050, 0.034, 0.022), "bright": (0.235, 0.165, 0.105)},
        0.003,
        0,
        0,
    ),
    "knag": (
        "shaft",
        {"dark": (0.040, 0.036, 0.026), "bright": (0.165, 0.150, 0.105)},
        0.004,
        0,
        0,
    ),
    "pelt": (
        "shaft",
        {"dark": (0.022, 0.017, 0.012), "bright": (0.110, 0.080, 0.052)},
        0.003,
        0,
        0,
    ),
    "void": ("plain", {"one": (0.004, 0.004, 0.006), "two": (0.002, 0.002, 0.003)}, 0, 0, 0),
}

# The second costume of each hero: the same clothes in other colours. The Nexus remembers its people
# in every year of their lives, see docs/STORY.md. Only what is different is listed.
WHITE = (0.60, 0.585, 0.55)
COSTUMES = {
    "kestrel": {  # in the long winter: a falcon of the snow
        "falcon": {"vane": WHITE, "bar": (0.36, 0.37, 0.40), "rim": (0.78, 0.77, 0.74)},
        "covert": {
            "vane": (0.30, 0.33, 0.38),
            "bar": (0.18, 0.20, 0.24),
            "rim": (0.44, 0.47, 0.52),
            "tip": (0.050, 0.055, 0.070),
        },
        "pinion": {
            "vane": (0.66, 0.67, 0.69),
            "bar": (0.50, 0.52, 0.56),
            "rim": (0.80, 0.80, 0.80),
            "tip": (0.050, 0.055, 0.070),
        },
        "fletch": {"vane": (0.70, 0.69, 0.66), "bar": (0.080, 0.085, 0.100)},
        "petrol": {"thread": (0.052, 0.058, 0.078), "second": WHITE},
        "saffron": {"thread": (0.34, 0.012, 0.045)},
        "brass": {"tint": (0.60, 0.60, 0.60), "dirt": (0.045, 0.050, 0.060)},
        "leather": {"dark": (0.040, 0.036, 0.034), "bright": (0.135, 0.120, 0.112)},
        "boots": {"dark": (0.024, 0.021, 0.020), "bright": (0.110, 0.096, 0.088)},
        "turquoise": {"hue": (0.22, 0.60, 0.85)},
    },
    "bastion": {  # on the day when Highgate was finished
        "violet": {"thread": (0.47, 0.41, 0.29), "second": (0.40, 0.155, 0.018)},
        "gunmetal": {"tint": (0.42, 0.255, 0.115), "dirt": (0.040, 0.075, 0.060)},
        "gun sabaton": {"tint": (0.46, 0.285, 0.130), "dirt": (0.040, 0.075, 0.060)},
        "burnished": {"tint": (0.70, 0.50, 0.24), "dirt": (0.060, 0.090, 0.070)},
        "blackened": {"tint": (0.24, 0.140, 0.065)},
        "highgate": {"dark": (0.150, 0.138, 0.115), "bright": (0.42, 0.390, 0.325), "moss": -0.2},
        "silver": {"dark": (0.020, 0.013, 0.009), "bright": (0.135, 0.090, 0.058)},
        "umber": {"hair": (0.040, 0.026, 0.018)},
        "ember": {"hue": (1.0, 0.66, 0.14)},
    },
    "willow": {  # in the last autumn, when the tree let go
        "leaf": {
            "vane": (0.40, 0.095, 0.010),
            "bar": (0.17, 0.022, 0.008),
            "rim": (0.52, 0.16, 0.020),
            "tip": (0.80, 0.46, 0.060),
        },
        "petal": {
            "vane": (0.52, 0.035, 0.012),
            "bar": (0.30, 0.010, 0.010),
            "rim": (0.72, 0.13, 0.03),
        },
        "wool": {"thread": (0.090, 0.034, 0.072), "second": (0.52, 0.27, 0.045)},
        "emerald": {"thread": (0.40, 0.185, 0.022), "second": (0.090, 0.034, 0.072)},
        "copper": {"dark": (0.17, 0.165, 0.16), "bright": (0.62, 0.600, 0.560)},
        "fair": {"hair": (0.42, 0.40, 0.37)},
        "dew": {"hue": (1.0, 0.52, 0.06)},
    },
}


def dressed_as(name: str) -> str:
    """The hero in a name such as `kestrel_2`, the second costume. Changes the paints."""
    hero, _, second = name.partition("_")
    for paint, other in COSTUMES[hero].items() if second else ():
        shader, numbers, *rest = PAINTS[paint]
        PAINTS[paint] = (shader, numbers | other, *rest)
    return hero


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
    angles = np.linspace(*sides, columns)[::-1]  # so that its front looks outwards
    net = []
    for s in np.linspace(0, 1, rows):
        long = length * (np.ones(columns) if cut is None else cut(np.linspace(-1, 1, columns)))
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
    low = 0.75 * smooth(-0.52, -0.2, s * length - top)
    for bone, much in (("upperleg", 1 - low), ("lowerleg", low)):  # a long skirt follows both
        table[:, NAMES.index(f"{bone}.l")] = pull * left * much
        table[:, NAMES.index(f"{bone}.r")] = pull * (1 - left) * much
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


def boots(o: Outfit, coat: str, height: float, lift: float = 0.014, strap: str = "leather") -> None:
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
        if strap:
            foot = o.joint[f"foot.{side}"]
            rim = [(0, 0.004), (0, 0.024), (1, 0.024), (1, 0.004)]
            for low, axis in ((0.050, UP), (0.0, unit(np.array([0, 0.75, -0.65])))):
                start = foot + UP * low + AHEAD * (0.06 if low == 0 else 0)
                who = (f"lowerleg.{side}", f"foot.{side}")
                ends = start, start + axis * 0.026
                made = o.cuff(
                    strap, *ends, who, rim, 10, bone=f"foot.{side}", axis=axis, edge=0.012
                )
                out = made[1:3].mean(0)
                k = np.argmax(out[:, 0] * (1 if side == "l" else -1))
                o.box("brass", out[k], (0.008, 0.020, 0.023), bone=f"foot.{side}", edge=0.01)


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


def face(o: Outfit, coat: str, share: float) -> np.ndarray:
    """A bare face with its eyes, and the neck. Returns the middle of the left eye."""
    eye = np.mean(o.body.points[np.unique(np.ravel(o.body.groups["helper-l-eye"]))], 0)
    PAINTS[coat][1]["eye"] = PAINTS["eye"][1]["eye"] = (eye[0], -eye[2], eye[1])
    bare(o, coat, "head", share, 0, lambda p: scalp(eye)(p) < 0.03)
    bare(o, coat, "neck", share)
    for s in "lr":
        points, corners = thinned(o.body.points, o.body.group(f"helper-{s}-eye"), 0.5)
        o.add("eye", points, corners, "head")
    return eye


def scalp(eye: np.ndarray):
    """Inside where hair grows on a head: from the forehead over the ears to the neck."""
    return lambda p: np.where(
        p[:, 1] > 1.45, p[:, 1] - eye[1] - 0.012 - np.where(p[:, 2] > 0, 0.62, 1.15) * p[:, 2], -1.0
    )


def hair(o: Outfit, coat: str, where, comb, many: int, size, seed: int = 0, lift=0.010) -> None:
    """Hair grows where the field `where` is above 0: a layer on the skin, and `many` locks on it.

    `comb` gives the way of a lock from its root, `size` its length and half its width.
    """
    o.shell(coat, where, lift, 0.004, 1, source=o.bare, thin=0.10, bone="head", tone=0.3)
    chance = np.random.default_rng(seed)
    points = o.body.points[np.unique(o.bare)]
    points = points[where(points) > 0.004]
    picked = [int(np.argmax(points[:, 1]))]
    far = np.linalg.norm(points - points[picked[0]], axis=1)
    while len(picked) < many:  # spread evenly
        picked.append(int(far.argmax()))
        far = np.minimum(far, np.linalg.norm(points - points[picked[-1]], axis=1))
    middle = np.array([0.0, float(np.median(points[:, 1])) - 0.02, 0.0])
    for root in points[picked]:
        out = unit(root - middle)
        way = np.asarray(comb(root), dtype=float) + chance.normal(0, 0.10, 3)
        way = unit(way - out * min(way @ out, 0))  # never into the head
        long, wide = size(root)
        o.feather(coat, root + out * lift * 0.8, way, out, long * chance.uniform(0.8, 1.15), wide,
                  0.12, "head", rows=4, tone=chance.random())  # fmt: skip


def above(o: Outfit, x: float, z: float) -> float:
    """How high the shoulders are at this spot."""
    far = np.hypot(o.dense[:, 0] - x, o.dense[:, 2] - z)
    near = o.dense[(far < 0.045) & ~np.isin(o.leader, ("head", "neck"))]
    return float(near[:, 1].max()) if len(near) else 0.0


def mantle(o: Outfit, rows, coat: str, seed: int = 1) -> None:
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


def around(rows, turns: np.ndarray, sharp: float = 0.0, lift: float = 0.0) -> np.ndarray:
    """A net around the head. A row is: height, half its width, how far ahead, how far back."""
    net, turns = [], turns[::-1]  # so that its front looks outwards
    for y, wide, near, far in rows:
        c, s = np.cos(turns), np.sin(turns)
        deep = np.where(c > 0, near, far) + sharp * np.clip(c, 0, 1) ** 8
        net.append(np.stack([(wide + lift) * s, 0 * s + y, (deep + lift) * c], 1))
    return np.array(net)


def jewel(o: Outfit, middle, way: np.ndarray, wide: float, long: float, bone: str,
          coat: str) -> None:  # fmt: skip
    """A cut crystal with a point at each end."""
    middle = np.asarray(middle, dtype=float)
    line = np.array([middle + way * d for d in (-long, -0.25 * long, 0.35 * long, long)])
    points, faces, _ = tube(line, np.array([0.001, wide, wide * 0.92, 0.001]), 6)
    o.add(coat, points, faces, bone)
