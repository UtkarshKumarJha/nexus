"""Kestrel, an archer dressed as the falcon whose name he has."""

import math

import numpy as np
from body import NAMES, turned
from forge import noise, tube
from tailor import AHEAD, UP, Outfit, folds, thinned, unit
from wardrobe import ARMS, LEGS, PAINTS, bare, boots, hood, mantle, pipe, ring, tab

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
    o.fingers = o.joint["handslot.r"].copy()  # the joint itself moves to the string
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
        "trousers", lambda p: np.minimum(1.06 - p[:, 1], p[:, 1] - 0.36), cloth(0.007), thin=0.42
    )
    sleeves = o.share("upperarm.l", "upperarm.r", "lowerarm.l", "lowerarm.r", size=0.2)
    o.shell(
        "shirt",
        lambda p: np.minimum(sleeves(p) + 0.04, 0.505 - np.abs(p[:, 0])),
        cloth(0.008),
        soften=1,
        thin=0.36,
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
        bare(o, "glove", f"hand.{s}", 0.10, 0.003)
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
    bare(o, "skin", "head", 0.145, 0, lambda p: p[:, 2] > 0.015)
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
    turns = np.linspace(2 * math.pi, 0, 18, endpoint=False)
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
