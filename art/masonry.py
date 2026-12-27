"""Buildings, laid stone by stone: walls, roofs, the spires of the lane, the hearts of the bases."""

import math

import bpy
import numpy as np
from forge import Array, Heap, fbm, mesh, paint, spun, squares, stones, tube
from place import CASTLE, FIRES, LARGE, LONGER, NEXUS, SPRING, TOWERS, WIDER

MORE_COLUMNS = (  # x, y, height, broken: along the longer edges of the larger map
    (-26.2, 9.2, 3.1, False),
    (-23.4, 9.0, 2.6, True),
    (-19.8, 9.3, 1.2, True),
    (18.4, 9.2, 3.1, False),
    (21.4, 9.1, 3.1, False),
    (24.6, 9.3, 1.9, True),
    (-31.0, -9.1, 1.0, True),
    (-25.5, -9.0, 1.4, True),
    (-19.0, -9.2, 0.7, True),
    (20.0, -9.1, 1.2, True),
    (27.5, -9.0, 0.8, True),
    (33.0, -9.2, 1.3, True),
)


class Style:
    """How a people builds: its stone, its roofs, its metal, and the light it lives by."""

    def __init__(
        self,
        name: str,
        stone: tuple,
        roof: tuple,
        metal: tuple,
        light: tuple,
        cloth: tuple,
        moss: float,
    ) -> None:
        self.name, self.light = name, light
        dark, bright = stone
        self.stone = paint("hewn", bump=0.03, dark=dark, bright=bright, moss=moss)
        self.core = paint(
            "plain", one=tuple(0.35 * v for v in dark), two=tuple(0.5 * v for v in dark), rough=0.95
        )
        self.trim = paint(
            "hewn",
            bump=0.02,
            dark=tuple(1.35 * v for v in dark),
            bright=tuple(1.3 * v for v in bright),
            moss=0.0,
        )
        self.roof = paint("slate", bump=0.012, dark=roof[0], bright=roof[1])
        self.metal = paint(
            "plain", bump=0.004, metal=1.0, one=metal[0], two=metal[1], rough=0.34, grain=9.0
        )
        self.iron = paint(
            "plain",
            bump=0.004,
            metal=1.0,
            one=(0.10, 0.10, 0.11),
            two=(0.19, 0.18, 0.17),
            rough=0.45,
            grain=9.0,
        )
        self.timber = paint("timber", bump=0.02)
        self.glow = paint("plain", glow=1.0, one=light, two=light, shine=3.2)
        self.lamp = paint(
            "plain", glow=1.0, one=(1.0, 0.40, 0.09), two=(1.0, 0.50, 0.15), shine=3.0
        )
        self.coals = paint("coals", bump=0.03, glow=1.0)
        self.cloth = paint("banner", bump=0.004, through=0.18, field_=cloth[0], sign=cloth[1])


def tide() -> Style:
    return Style(
        "tide",
        ((0.085, 0.092, 0.100), (0.235, 0.240, 0.238)),
        ((0.012, 0.030, 0.062), (0.034, 0.078, 0.135)),
        ((0.62, 0.60, 0.55), (0.42, 0.44, 0.48)),
        (0.10, 0.62, 1.0),
        ((0.012, 0.075, 0.26), (0.62, 0.60, 0.50)),
        0.22,
    )


def ember() -> Style:
    return Style(
        "ember",
        ((0.050, 0.043, 0.041), (0.150, 0.126, 0.114)),
        ((0.070, 0.014, 0.010), (0.175, 0.038, 0.022)),
        ((0.62, 0.36, 0.13), (0.38, 0.20, 0.08)),
        (1.0, 0.17, 0.025),
        ((0.30, 0.016, 0.010), (0.66, 0.44, 0.12)),
        0.02,
    )


def _keep(spots: list, sizes: list, turns: list | None, holds) -> tuple[Array, Array, Array | None]:
    """Only the stones that `holds` says are still in their place."""
    middle, half = np.array(spots), np.array(sizes)
    turn = np.array(turns) if turns is not None else None
    if holds is None:
        return middle, half, turn
    stay = holds(middle)
    return middle[stay], half[stay], turn[stay] if turn is not None else None


def drum(
    name: str,
    at: Array,
    rims: list[tuple[float, float]],
    style: Style,
    course: float = 0.33,
    many: float = 0.62,
    deep: float = 0.22,
    seed: int = 0,
    holds=None,
    core: bool = True,
    stone=None,
):
    """A round wall. `rims` gives its radius at some heights."""
    chance = np.random.default_rng(seed)
    line = np.array(rims, dtype=float)
    low, high = line[0, 1], line[-1, 1]
    rows = max(round((high - low) / course), 1)
    tall = (high - low) / rows
    spots, sizes, turns = [], [], []
    for i in range(rows):
        z = low + (i + 0.5) * tall
        r = float(np.interp(z, line[:, 1], line[:, 0]))
        n = max(round(2 * math.pi * r / many), 6)
        for k in range(n):
            angle = (k + 0.5 * (i % 2) + chance.uniform(-0.08, 0.08)) * 2 * math.pi / n
            out = r - deep + chance.normal(0, 0.012)
            spots.append([at[0] + out * math.cos(angle), at[1] + out * math.sin(angle), at[2] + z])
            sizes.append([math.pi * r / n - 0.008, deep, tall / 2 - 0.006])
            turns.append(angle + math.pi / 2)
    middle, half, turn = _keep(spots, sizes, turns, holds)
    if len(middle):
        stones(name, middle, half, stone or style.stone, cut=0.035, seed=seed, turn=turn)
    if core and holds is None:
        inner = [(max(r - 1.4 * deep, 0.01), z) for r, z in rims]
        spun(
            name + " core", [(0.01, inner[0][1]), *inner, (0.01, inner[-1][1])], style.core, 32
        ).location = at


def wall(
    name: str,
    a: Array,
    b: Array,
    high: float,
    thick: float,
    style: Style,
    gaps: list[tuple[float, float, float, float]] = (),
    course: float = 0.36,
    long: float = 0.8,
    crown: bool = True,
    seed: int = 0,
    low: float = 0.0,
    holds=None,
):
    """A straight wall from a to b. A gap: middle, foot, half width, and how high it is straight."""
    chance = np.random.default_rng(seed)
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    length = float(np.linalg.norm(b - a))
    along = (b - a) / length
    turn = math.atan2(along[1], along[0])

    def free(u: Array, w: Array, more: float = 0.0) -> Array:
        """Inside a pointed arch?"""
        inside = np.zeros(np.shape(u), dtype=bool)
        for middle, foot, half, sides in gaps:
            half_ = half + more
            top = foot + sides
            arch = (
                np.hypot(np.abs(u - middle) + 0.55 * half_, np.maximum(w - top, 0)) < 1.55 * half_
            )
            inside |= (
                (w > foot - more) & (np.abs(u - middle) < half_) & np.where(w < top, True, arch)
            )
        return inside

    spots, sizes = [], []
    rows = max(round((high - low) / course), 1)
    tall = (high - low) / rows
    for i in range(rows):
        u = -chance.uniform(0, long / 2)
        while u < length:
            wide = chance.uniform(0.65, 1.3) * long
            left, right = max(u, 0), min(u + wide, length)
            if right - left > 0.12:
                w = low + (i + 0.5) * tall
                parts = np.linspace(left, right, 4)
                if not free((parts[:-1] + parts[1:]) / 2, w).any():
                    spots.append([(left + right) / 2, chance.normal(0, 0.014), w])
                    sizes.append([(right - left) / 2 - 0.008, thick / 2, tall / 2 - 0.007])
            u += wide
    for middle, foot, half, sides in gaps:  # a frame of its own stones around a gate
        for s in (-1, 1):
            for i in range(max(int(sides / 0.4), 1)):
                spots.append([middle + s * (half + 0.10), 0, foot + 0.4 * i + 0.2])
                sizes.append([0.15, thick / 2 + 0.07, 0.19])
            for t in np.linspace(0.08, 0.95, max(int(half * 5), 3)):
                angle = t * math.acos(0.55 / 1.55)
                spots.append(
                    [
                        middle + s * (1.62 * half * math.cos(angle) - 0.55 * half),
                        0,
                        foot + sides + 1.62 * half * math.sin(angle),
                    ]
                )
                sizes.append([0.17, thick / 2 + 0.07, 0.17])
    if crown:
        n = max(round(length / 0.95), 1)
        for i in range(n):
            for v in (-1, 1):
                spots.append([(i + 0.5) * length / n, v * (thick / 2 + 0.02), high + 0.27])
                sizes.append([0.27 * length / n, 0.12, 0.27])
        for i in range(round(length / 0.7)):
            spots.append([(i + 0.5) * 0.7, 0, high + 0.02])
            sizes.append([0.34, thick / 2 + 0.16, 0.07])
    c, s = math.cos(turn), math.sin(turn)
    local = np.array(spots)
    middle = np.stack(
        [
            a[0] + c * local[:, 0] - s * local[:, 1],
            a[1] + s * local[:, 0] + c * local[:, 1],
            a[2] + local[:, 2],
        ],
        1,
    )
    middle, half, _ = _keep(middle, sizes, None, holds)
    stones(name, middle, half, style.stone, cut=0.035, seed=seed, turn=np.full(len(middle), turn))
    if holds is None:
        u, w = np.meshgrid(np.arange(0.05, length, 0.12), np.arange(low, high, 0.12))
        solid = ~free(u, w, 0.12)
        for v in (-thick * 0.32, thick * 0.32):
            points = np.stack([a[0] + c * u - s * v, a[1] + s * u + c * v, a[2] + w], -1).reshape(
                -1, 3
            )
            faces = squares(*u.shape)
            mesh(name + " core", points, faces[solid.ravel()[faces].all(1)], style.core)


def roof(
    name: str,
    at: Array,
    outline: list[tuple[float, float]],
    style: Style,
    many: float = 0.34,
    row: float = 0.30,
    seed: int = 0,
):
    """A round roof of slates. `outline` is (radius, height) from its eaves to its tip."""
    chance = np.random.default_rng(seed)
    line = np.array(outline, dtype=float)
    way = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
    spots, sizes = [], []
    for i in range(int(way[-1] / row)):
        s = (i + 0.5) * row
        r = float(np.interp(s, way, line[:, 0]))
        n = max(round(2 * math.pi * r / many), 5)
        for k in range(n):
            spots.append([(k + 0.5 * (i % 2)) * 2 * math.pi / n, chance.normal(0.02, 0.008), s])
            sizes.append([math.pi / n * 0.97, 0.022, row * chance.uniform(0.60, 0.68)])

    def place(p: Array) -> Array:
        s = p[:, 2]
        r, z = np.interp(s, way, line[:, 0]), np.interp(s, way, line[:, 1])
        tilt = 0.035 * (1 - (s / row) % 1.0)
        dr, dz = np.interp(s + 0.02, way, line[:, 0]) - r, np.interp(s + 0.02, way, line[:, 1]) - z
        n = np.hypot(dr, dz) + 1e-9
        out = r + (dz / n) * (p[:, 1] + tilt)
        return np.stack(
            [
                at[0] + out * np.cos(p[:, 0]),
                at[1] + out * np.sin(p[:, 0]),
                at[2] + z - dr / n * (p[:, 1] + tilt),
            ],
            1,
        )

    stones(
        name,
        np.array(spots),
        np.array(sizes),
        style.roof,
        cut=0.006,
        seed=seed,
        wild=0.0,
        place=place,
    )
    spun(
        name + " core",
        [(0.01, line[0, 1]), *[(max(r - 0.03, 0.01), z) for r, z in outline]],
        style.core,
        48,
    ).location = at
    top = outline[-1][1]
    spun(
        name + " tip",
        [
            (0.10, -0.25),
            (0.14, -0.05),
            (0.05, 0.05),
            (0.12, 0.16),
            (0.12, 0.24),
            (0.03, 0.34),
            (0.035, 0.7),
            (0.001, 1.1),
        ],
        style.metal,
        16,
    ).location = (at[0], at[1], at[2] + top)


def gable(
    name: str,
    middle: Array,
    half: Array,
    rise: float,
    style: Style,
    turn: float = 0.0,
    seed: int = 0,
):
    """A steep roof over a box. `half` is half its length and depth, `rise` its height."""
    chance = np.random.default_rng(seed)
    slope = math.hypot(half[1], rise)
    c, s = math.cos(turn), math.sin(turn)
    for side in (-1, 1):
        spots, sizes = [], []
        for i in range(int(slope / 0.3)):
            n = round(2 * half[0] / 0.36)
            for k in range(n):
                spots.append(
                    [
                        -half[0] + (k + 0.5 + 0.5 * (i % 2)) * 2 * half[0] / n,
                        chance.normal(0.02, 0.008),
                        (i + 0.5) * 0.3,
                    ]
                )
                sizes.append([half[0] / n * 0.97, 0.022, 0.19])

        def place(p: Array, side: int = side) -> Array:
            t = p[:, 2] / slope
            off = p[:, 1] + 0.035 * (1 - (p[:, 2] / 0.3) % 1.0)
            v = side * (half[1] * (1 - t) + off * rise / slope)
            z = rise * t + off * half[1] / slope
            return np.stack(
                [middle[0] + c * p[:, 0] - s * v, middle[1] + s * p[:, 0] + c * v, middle[2] + z], 1
            )

        stones(
            f"{name} {side}",
            np.array(spots),
            np.array(sizes),
            style.roof,
            cut=0.006,
            seed=seed + side,
            wild=0.0,
            place=place,
        )
    x, y = half[0] - 0.12, half[1] - 0.12
    box = np.array(
        [[-x, -y, 0], [x, -y, 0], [x, y, 0], [-x, y, 0], [-x, 0, rise - 0.12], [x, 0, rise - 0.12]]
    )
    points = np.stack(
        [
            middle[0] + c * box[:, 0] - s * box[:, 1],
            middle[1] + s * box[:, 0] + c * box[:, 1],
            middle[2] + box[:, 2],
        ],
        1,
    )
    core = mesh(
        name + " core",
        points,
        [np.array([[0, 1, 5, 4], [2, 3, 4, 5], [0, 3, 2, 1]]), np.array([[1, 2, 5], [3, 0, 4]])],
        style.stone,
        soft=False,
    )
    ridge = [
        [middle[0] + c * u, middle[1] + s * u, middle[2] + rise + 0.04]
        for u in np.arange(-half[0] + 0.2, half[0], 0.42)
    ]
    stones(
        name + " ridge",
        np.array(ridge),
        np.array([0.20, 0.07, 0.07]),
        style.metal,
        seed=seed,
        turn=np.full(len(ridge), turn),
    )
    return core


def blade(
    name: str,
    path: Array,
    wide: Array,
    thick: Array,
    out: Array,
    paint_,
    rim=None,
    holds: float | None = None,
):
    """A curved fin with a sharp spine, like a talon. `out` says in which plane it bends."""
    path = np.asarray(path, dtype=float)
    fine = np.linspace(0, len(path) - 1, 40)
    if holds is not None:
        fine = fine[: max(int(40 * holds), 4)]
    k = np.arange(len(path))
    line = np.stack([_curve(fine, k, path[:, i]) for i in range(3)], 1)
    w, t = np.interp(fine, k, wide), np.interp(fine, k, thick)
    along = np.gradient(line, axis=0)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    side = np.cross(along, np.broadcast_to(out, line.shape))
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    face = np.cross(side, along)
    shape = [(1.0, 0.0), (0.55, 1.0), (-0.62, 0.85), (-1.0, 0.0), (-0.62, -0.85), (0.55, -1.0)]
    points = np.stack(
        [line + face * (w * a)[:, None] + side * (t * b)[:, None] for a, b in shape], 1
    )
    faces = [
        squares(len(line), 6, ring=True),
        np.array([[5, 4, 3, 2, 1, 0][:4]]),
        np.array([[6 * (len(line) - 1) + i for i in range(4)]]),
    ]
    mesh(name, points.reshape(-1, 3), faces, paint_, soft=False)
    if rim:
        edge, _, _ = tube(line + face * (w * 1.0)[:, None], 0.028 + 0.10 * t, 6)
        mesh(name + " rim", edge, squares(len(line), 6, ring=True), rim)


def _curve(at: Array, k: Array, v: Array) -> Array:
    """A smooth line through given values (Catmull-Rom)."""
    v = np.concatenate([[2 * v[0] - v[1]], v, [2 * v[-1] - v[-2]]])
    i = np.clip(at.astype(int), 0, len(k) - 2)
    t = at - i
    a, b, c, d = v[i], v[i + 1], v[i + 2], v[i + 3]
    return 0.5 * (
        2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3
    )


def lamp(
    at: Array, style: Style, power: float, size: float = 0.25, color: tuple | None = None
) -> None:
    light = bpy.data.lights.new("lamp", "POINT")
    light.energy, light.color, light.shadow_soft_size = power, color or style.light, size
    thing = bpy.data.objects.new("lamp", light)
    thing.location = at
    bpy.context.scene.collection.objects.link(thing)


def rubble(
    name: str, at: Array, style: Style, many: int, reach: float, seed: int, size: float = 0.24
) -> None:
    """Broken stones in a heap."""
    chance = np.random.default_rng(seed)
    away = np.abs(chance.normal(0, reach / 2, many))
    angle = chance.uniform(0, 2 * math.pi, many)
    half = size * chance.uniform(0.35, 1.0, (many, 3)) * np.array([1.0, 0.7, 0.55])
    pile = 0.75 * np.exp(-((away / reach * 1.9) ** 2)) * chance.uniform(0.2, 1.0, many)
    middle = np.stack(
        [
            at[0] + away * np.cos(angle),
            at[1] + away * np.sin(angle),
            at[2] + half[:, 2] * 0.7 + pile,
        ],
        1,
    )
    stones(
        name,
        middle,
        half,
        style.stone,
        cut=0.05,
        seed=seed,
        turn=chance.uniform(0, 6.3, many),
        wild=0.05,
    )


def spire(x: float, y: float, style: Style, ruined: bool = False) -> None:
    """A tower of the lane: talons of metal hold the crystal that the client draws at height 5.1."""
    at = np.array([x, y, 0.05])
    chance = np.random.default_rng(int(abs(x) + abs(y)) + ruined)
    cut = (
        (
            lambda p: (
                p[:, 2]
                < 1.35
                + 0.9 * np.sin(np.arctan2(p[:, 1] - y, p[:, 0] - x) * 1.0 + 0.7)
                + chance.normal(0, 0.18, len(p))
            )
        )
        if ruined
        else None
    )
    drum(
        f"{x} {y} foot",
        at,
        [(1.42, 0.0), (1.38, 0.34)],
        style,
        course=0.34,
        many=0.7,
        deep=0.3,
        seed=1,
        stone=style.trim,
    )
    drum(
        f"{x} {y} foot2",
        at,
        [(1.20, 0.34), (1.14, 0.62)],
        style,
        course=0.28,
        many=0.6,
        deep=0.3,
        seed=2,
    )
    drum(
        f"{x} {y} shaft",
        at,
        [(0.96, 0.62), (0.74, 2.2), (0.64, 3.5)],
        style,
        course=0.29,
        many=0.46,
        deep=0.17,
        seed=3,
        holds=cut,
        core=not ruined,
    )
    if not ruined:
        drum(
            f"{x} {y} collar",
            at,
            [(0.80, 3.5), (0.96, 3.85)],
            style,
            course=0.35,
            many=0.42,
            deep=0.25,
            seed=4,
            stone=style.trim,
        )
        for z, r in ((1.55, 0.86), (3.30, 0.69)):
            spun(
                f"{x} {y} band",
                [(r, z - 0.10), (r + 0.05, z - 0.09), (r + 0.05, z + 0.09), (r, z + 0.10)],
                style.metal,
                48,
            ).location = at
            spun(
                f"{x} {y} light",
                [(r + 0.045, z - 0.025), (r + 0.062, z), (r + 0.045, z + 0.025)],
                style.glow,
                48,
            ).location = at
        spun(
            f"{x} {y} cup",
            [(0.05, 3.80), (0.62, 3.84), (0.66, 3.95), (0.40, 4.02), (0.22, 4.12), (0.0, 4.14)],
            style.metal,
            40,
        ).location = at
        lamp(at + [0, 0, 5.1], style, 260, 0.5)
    for i in range(4):
        angle = math.pi / 4 + i * math.pi / 2
        out = np.array([math.cos(angle), math.sin(angle), 0.0])
        path = [
            at + out * r + [0, 0, z]
            for r, z in (
                (1.62, 0.0),
                (1.36, 0.8),
                (1.02, 2.1),
                (0.94, 3.3),
                (1.22, 4.3),
                (1.18, 5.2),
                (0.72, 6.05),
            )
        ]
        blade(
            f"{x} {y} talon {i}",
            path,
            [0.24, 0.26, 0.20, 0.20, 0.22, 0.15, 0.02],
            [0.15, 0.13, 0.10, 0.10, 0.10, 0.07, 0.01],
            -out,
            style.iron if style.name == "ember" else style.trim,
            style.metal,
            holds=(0.5, 0.22, 0.36, 0.28)[i] if ruined else None,
        )
    if ruined:
        rubble(f"{x} {y} rubble", at, style, 230, 2.0, 5)


def heart(x: float, style: Style, ruined: bool = False) -> None:
    """The nexus: steps, and arms around the crystal that the client draws at height 2.6."""
    at = np.array([x, 0.0, 0.05])
    for i, (r, z) in enumerate(((2.42, 0.0), (2.05, 0.24), (1.70, 0.48))):
        drum(
            f"{x} step {i}",
            at,
            [(r, z), (r - 0.03, z + 0.26)],
            style,
            course=0.26,
            many=0.8,
            deep=0.42,
            seed=i,
            stone=style.trim if i == 1 else None,
        )
    spun(
        f"{x} bowl",
        [(0.0, 0.62), (0.9, 0.62), (1.15, 0.74), (1.28, 0.80), (1.34, 0.74), (1.34, 0.60)],
        style.metal,
        64,
    ).location = at
    if not ruined:
        spun(f"{x} pool", [(0.0, 0.78), (1.13, 0.78)], style.glow, 48).location = at
        lamp(at + [0, 0, 2.6], style, 700, 0.8)
    for i in range(6):
        angle = i * math.pi / 3 + math.pi / 6
        out = np.array([math.cos(angle), math.sin(angle), 0.0])
        path = [
            at + out * r + [0, 0, z]
            for r, z in (
                (1.55, 0.35),
                (2.05, 0.95),
                (2.30, 1.9),
                (2.12, 2.9),
                (1.62, 3.75),
                (1.52, 4.4),
            )
        ]
        blade(
            f"{x} arm {i}",
            path,
            [0.34, 0.32, 0.25, 0.20, 0.13, 0.015],
            [0.21, 0.19, 0.14, 0.11, 0.07, 0.01],
            -out,
            style.trim if style.name == "tide" else style.iron,
            style.metal,
            holds=(0.4, 0.55, 0.25, 0.65, 0.3, 0.5)[i] if ruined else None,
        )
        for s in (-0.30, 0.30):
            foot = at + np.array([math.cos(angle + s), math.sin(angle + s), 0]) * 2.24
            drum(
                f"{x} post {i} {s}",
                foot,
                [(0.17, 0.0), (0.13, 0.75)],
                style,
                course=0.25,
                many=0.4,
                deep=0.09,
                seed=i,
            )
            if not ruined:
                spun(
                    f"{x} flame {i} {s}",
                    [(0.0, 0.76), (0.09, 0.84), (0.05, 1.02), (0.0, 1.20)],
                    style.glow,
                    10,
                ).location = foot
    if ruined:
        rubble(f"{x} rubble", at, style, 420, 2.9, 7, 0.27)


def round_tower(
    name: str, at: Array, r: float, high: float, tip: float, style: Style, seed: int = 0
) -> None:
    drum(name, at, [(r * 1.18, 0), (r, 1.1), (r, high)], style, seed=seed)
    drum(
        name + " lip",
        at,
        [(r + 0.05, high), (r + 0.30, high + 0.30)],
        style,
        course=0.3,
        many=0.38,
        deep=0.3,
        seed=seed,
        stone=style.trim,
    )
    drum(
        name + " crown",
        at,
        [(r + 0.26, high + 0.30), (r + 0.26, high + 0.95)],
        style,
        course=0.325,
        many=0.55,
        deep=0.16,
        seed=seed,
    )
    R = r + 0.52
    roof(
        name + " roof",
        at + [0, 0, high + 0.90],
        [
            (R, 0),
            (R * 0.80, tip * 0.16),
            (R * 0.52, tip * 0.42),
            (R * 0.24, tip * 0.74),
            (0.05, tip),
        ],
        style,
        seed=seed,
    )
    for i in range(3):
        angle = -math.pi * 0.75 + (i - 1) * 0.75
        window(
            at
            + np.array([math.cos(angle), math.sin(angle), 0]) * (r + 0.0)
            + [0, 0, high * (0.45, 0.72, 0.5)[i]],
            angle,
            style,
        )


def window(at: Array, angle: float, style: Style, tall: float = 0.62, wide: float = 0.15) -> None:
    """A narrow lit window with a pointed top, facing `angle`."""
    out, side = (
        np.array([math.cos(angle), math.sin(angle), 0]),
        np.array([-math.sin(angle), math.cos(angle), 0]),
    )
    rim = np.array([(-1, 0), (1, 0), (1, 0.7), (0, 1.1), (-1, 0.7)]) * [wide, tall]
    points = at + out * 0.05 + side * rim[:, :1] + np.array([0, 0, 1]) * rim[:, 1:]
    mesh("pane", points, np.array([[0, 1, 2, 3, 4]]), style.lamp, soft=False)
    frame = Heap()
    for i in range(5):
        a, b = points[i] + out * 0.03, points[(i + 1) % 5] + out * 0.03
        frame.add(*tube(np.array([a, b]), np.array([0.05, 0.05]), 4)[:2])
    frame.done("frame", style.trim)


def banner(
    top: Array, across: Array, wide: float, long: float, style: Style, seed: int = 0
) -> None:
    """Cloth that hangs from a bar."""
    u, v = np.meshgrid(np.linspace(-1, 1, 24), np.linspace(0, 1, 48))
    across = np.asarray(across, dtype=float) / np.linalg.norm(across)
    out = np.cross(across, [0, 0, 1.0])
    wave = 0.07 * v * np.sin(u * 5.5 + seed) + 0.10 * v * fbm(
        u * 1.5 + seed, v * 2.0, octaves=3, seed=seed
    )
    drop = v * long * (1 - 0.13 * (np.abs(u) * (v > 0.85) * (v - 0.85) / 0.15))
    points = (
        np.asarray(top)
        + across * (u * wide / 2)[..., None]
        + out * wave[..., None]
        - np.array([0, 0, 1.0]) * drop[..., None]
    )
    mesh(
        "banner",
        points.reshape(-1, 3),
        squares(*u.shape),
        style.cloth,
        cell=np.stack([u, v, 0 * u], -1).reshape(-1, 3),
    )
    bar = np.array([np.asarray(top) - across * wide * 0.6, np.asarray(top) + across * wide * 0.6])
    mesh("bar", *tube(bar, np.array([0.045, 0.045]), 8)[:2], style.metal)


def brazier(at: Array, style: Style, power: float = 60) -> None:
    at = np.asarray(at, dtype=float)
    spun(
        "stand",
        [
            (0.26, 0),
            (0.24, 0.06),
            (0.07, 0.14),
            (0.06, 0.62),
            (0.12, 0.70),
            (0.34, 0.86),
            (0.38, 1.0),
            (0.33, 1.0),
            (0.24, 0.92),
            (0.0, 0.90),
        ],
        style.iron,
        20,
    ).location = at
    spun("coals", [(0.31, 0.95), (0.18, 1.02), (0.0, 1.05)], style.coals, 14).location = at
    lamp(at + [0, 0, 1.45], style, power, 0.2, (1.0, 0.50, 0.17))


def column(
    at: Array, high: float, style: Style, r: float = 0.42, broken: bool = False, seed: int = 0
) -> None:
    """A fluted column on a square foot."""
    chance = np.random.default_rng(seed)
    at = np.asarray(at, dtype=float)
    stones(
        "foot",
        at + np.array([[0, 0, 0.12], [0, 0, 0.32]]),
        np.array([[r * 1.55, r * 1.55, 0.13], [r * 1.3, r * 1.3, 0.08]]),
        style.stone,
        seed=seed,
        cut=0.05,
    )
    n = 60
    angle = np.linspace(0, 2 * math.pi, n, endpoint=False)
    flute = 1 - 0.07 * np.abs(np.cos(angle * 10)) ** 0.6
    z = np.linspace(0.4, high, max(int(high / 0.1), 4))
    r_z = (
        r
        * (1 - 0.14 * ((z - 0.4) / max(high, 1)) ** 1.6)
        * (1 - 0.05 * (np.abs((z % 1.05) - 0.5) > 0.485))
    )
    points = np.stack(
        [
            np.outer(r_z, flute * np.cos(angle)),
            np.outer(r_z, flute * np.sin(angle)),
            np.repeat(z[:, None], n, 1),
        ],
        -1,
    )
    if broken:
        points[-1, :, 2] += 0.35 * np.cos(angle - chance.uniform(0, 6)) + chance.normal(0, 0.06, n)
        points[-1:, :, :2] *= 0.9
    cap = np.concatenate([points.reshape(-1, 3), [[0, 0, points[-1, :, 2].mean() - 0.05]]])
    last = (len(z) - 1) * n
    lid = np.stack(
        [last + np.arange(n), last + (np.arange(n) + 1) % n, np.full(n, len(cap) - 1)], 1
    )
    mesh(
        "column",
        cap + at,
        [squares(len(z), n, ring=True), lid],
        style.stone,
        tone=np.full(len(cap), chance.random()),
        span=np.full((len(cap), 3), 9.0),
    )
    if not broken:
        spun(
            "ring",
            [
                (r * 0.86, high - 0.02),
                (r * 1.05, high + 0.06),
                (r * 0.95, high + 0.12),
                (r * 1.30, high + 0.36),
            ],
            style.trim,
            40,
        ).location = at
        stones(
            "top",
            at + np.array([[0, 0, high + 0.46]]),
            np.array([[r * 1.5, r * 1.5, 0.11]]),
            style.stone,
            seed=seed,
            cut=0.04,
        )
    else:
        rubble("shards", at + chance.normal(0, 0.5, 3) * [1, 1, 0], style, 16, 1.1, seed, 0.2)


def crates(at: Array, style: Style, seed: int = 0) -> None:
    """Goods for the war: boxes and barrels."""
    chance = np.random.default_rng(seed)
    at = np.asarray(at, dtype=float)
    for _ in range(3):
        half, turn = chance.uniform(0.24, 0.40), chance.uniform(0, 1.5)
        spot = at + [*chance.normal(0, 0.65, 2), half]
        c, s = math.cos(turn), math.sin(turn)
        planks, sizes = [], []
        for face in range(4):
            for k in (-0.66, 0, 0.66):
                u, v = k * half, half
                x, y = ((u, v), (v, u), (u, -v), (-v, u))[face]
                planks.append([spot[0] + c * x - s * y, spot[1] + s * x + c * y, spot[2]])
                sizes.append(
                    [half * 0.32, 0.03, half] if face % 2 == 0 else [0.03, half * 0.32, half]
                )
        for k in (-0.66, 0, 0.66):
            planks.append([spot[0] - s * k * half, spot[1] + c * k * half, spot[2] + half])
            sizes.append([half, half * 0.32, 0.03])
        stones(
            "crate",
            np.array(planks),
            np.array(sizes),
            style.timber,
            seed=seed,
            cut=0.012,
            turn=np.full(len(planks), turn),
            wild=0.004,
        )
    for _ in range(2):
        spot = at + [*chance.normal(0, 0.9, 2), 0]
        r = np.array([0.24, 0.29, 0.31, 0.29, 0.24])
        n = 14
        staves = [
            [spot[0] + 0.28 * math.cos(a), spot[1] + 0.28 * math.sin(a), 0.40]
            for a in np.arange(n) * 2 * math.pi / n
        ]
        stones(
            "barrel",
            np.array(staves),
            np.array([0.062, 0.03, 0.40]),
            style.timber,
            seed=seed + 5,
            cut=0.01,
            turn=np.arange(n) * 2 * math.pi / n + math.pi / 2,
            wild=0.003,
        )
        spun("lid", [(0, 0.74), (0.27, 0.74), (0.27, 0.05)], style.core, 20).location = spot
        for z in (0.16, 0.64):
            spun(
                "hoop",
                [(r[1] + 0.02, z - 0.03), (r[1] + 0.035, z), (r[1] + 0.02, z + 0.03)],
                style.iron,
                24,
            ).location = spot


def castle(side: int, style: Style) -> None:
    """The seat of a people, on the far side of its square."""
    x = side * CASTLE[0]
    y, s = CASTLE[1], style
    high = 3.6 if side < 0 else 3.9
    tip = 3.4 if side < 0 else 4.6
    front = [
        np.array([x - 7.2, y + 1.0, 0.1]),
        np.array([x - 2.3, y, 0.1]),
        np.array([x + 2.3, y, 0.1]),
        np.array([x + 7.2, y + 1.0, 0.1]),
    ]
    wall(f"{s.name} left", front[0], front[1], high, 0.9, s, seed=1)
    wall(f"{s.name} right", front[2], front[3], high, 0.9, s, seed=2)
    wall(
        f"{s.name} gate",
        front[1] + [0, -0.35, 0],
        front[2] + [0, -0.35, 0],
        high + 1.5,
        1.5,
        s,
        gaps=[(2.3, 0.0, 1.05, 1.7)],
        seed=3,
    )
    for i, spot in enumerate(front):
        round_tower(
            f"{s.name} tower {i}",
            spot + [0, 0.1, 0],
            (1.25, 1.0, 1.0, 1.25)[i],
            high + (0.9, 2.4, 2.4, 0.9)[i],
            tip,
            s,
            seed=10 + i,
        )
    # The hall behind the gate, and the keep above it.
    wall(
        f"{s.name} hall",
        [x - 4.2, y + 3.4, 0.1],
        [x + 4.2, y + 3.4, 0.1],
        high + 2.0,
        0.7,
        s,
        gaps=[(u, 3.2, 0.34, 1.2) for u in (1.4, 2.9, 5.5, 7.0)],
        crown=False,
        seed=20,
    )
    for u in (1.4, 2.9, 5.5, 7.0):
        window(np.array([x - 4.2 + u, y + 3.25, 3.3]), -math.pi / 2, s, 1.5, 0.30)
    gable(
        f"{s.name} hall roof",
        np.array([x, y + 5.0, high + 2.0]),
        np.array([4.7, 2.2]),
        2.9 + 0.6 * (side > 0),
        s,
        seed=21,
    )
    round_tower(
        f"{s.name} keep",
        np.array([x + 1.2 * side, y + 5.6, 0.1]),
        1.9,
        high + (6.0 if side < 0 else 4.2),
        tip * 1.3,
        s,
        seed=30,
    )
    round_tower(
        f"{s.name} turret",
        np.array([x - 3.9 * side, y + 5.0, 0.1]),
        1.05,
        high + 4.3,
        tip * 1.1,
        s,
        seed=31,
    )
    for u in (-1.75, 1.75):
        banner([x + u, y - 1.18, high + 0.9], [1, 0, 0], 0.85, 2.5, s, seed=int(u + 3))
    for u in (-4.7, 4.7):
        banner([x + u, y - 0.02, high - 0.2], [1, 0.0, 0], 0.95, 2.3, s, seed=int(u + 7))
    bars = Heap()  # the portcullis
    for u in np.linspace(-0.95, 0.95, 7):
        bars.add(
            *tube(
                np.array([[x + u, y - 0.2, 0.9], [x + u, y - 0.2, 3.4]]), np.array([0.05, 0.05]), 6
            )[:2]
        )
    for w in np.arange(1.1, 3.3, 0.4):
        bars.add(
            *tube(
                np.array([[x - 1.0, y - 0.2, w], [x + 1.0, y - 0.2, w]]),
                np.array([0.045, 0.045]),
                6,
            )[:2]
        )
    bars.done("portcullis", s.iron)
    lamp(np.array([x, y + 1.0, 1.4]), s, 120, 0.4, (1.0, 0.55, 0.22))


def build(ruined: bool = False) -> None:
    """Both bases, and what older people left beside the lane."""
    for side, style in ((-1, tide()), (1, ember())):
        for u, v in TOWERS:
            spire(side * u, v, style, ruined)
        heart(side * NEXUS, style, ruined)
        castle(side, style)
        # Four stones watch over the spring.
        for i in range(4):
            angle = math.pi / 4 + i * math.pi / 2
            at = np.array([side * SPRING + 4.1 * math.cos(angle), 4.1 * math.sin(angle), 0.04])
            drum(
                f"{side} watch {i}",
                at,
                [(0.40, 0), (0.34, 0.3)],
                style,
                course=0.3,
                many=0.45,
                deep=0.2,
                seed=i,
                stone=style.trim,
            )
            spun(
                f"{side} watch top {i}",
                [(0.26, 0.30), (0.20, 1.25), (0.24, 1.34), (0.0, 1.75)],
                style.stone,
                4,
                soft=False,
                tone=np.full(16, 0.5),
                span=np.full((16, 3), 9.0),
            ).location = at
            spun(
                f"{side} watch light {i}",
                [(0.235, 0.86), (0.25, 0.92), (0.235, 0.98)],
                style.glow,
                4,
                soft=False,
            ).location = at
        for i, (u, v) in enumerate(
            ((20.6, 9.3), (32.6, 9.6), (22.3, -9.2), (31.0, -9.0), (12.2, 9.3))
        ):
            crates([side * (u + LONGER), v + math.copysign(WIDER, v), 0.02], style, seed=40 + i)
        for i, (u, v) in enumerate(FIRES):
            brazier([side * u, v, 0.05 if i < 2 else 0.03], style, 60 if i < 2 else 45)
    old = Style(
        "old",
        ((0.085, 0.082, 0.074), (0.220, 0.210, 0.188)),
        ((0.05,) * 3, (0.1,) * 3),
        ((0.5, 0.4, 0.2), (0.3, 0.25, 0.15)),
        (0.2, 0.7, 1.0),
        ((0.1,) * 3, (0.3,) * 3),
        0.42,
    )
    for i, (x, y, high, broken) in enumerate(
        (
            (-11.5, 9.0, 3.1, False),
            (-8.6, 9.2, 2.2, True),
            (-5.6, 9.1, 3.1, False),
            (6.0, 9.1, 1.5, True),
            (9.0, 9.1, 3.1, False),
            (12.0, 9.3, 2.4, True),
            (-12.6, -9.0, 0.9, True),
            (-7.4, -9.1, 1.3, True),
            (8.4, -9.0, 0.8, True),
            (13.0, -9.1, 1.1, True),
            *(MORE_COLUMNS if LARGE else ()),
        )
    ):
        column([x, y + math.copysign(WIDER, y), 0.0], high, old, broken=broken, seed=60 + i)
    beam = np.array([[-10.0 + u, 9.1 + WIDER, 3.78 + 0.0 * u] for u in (-2.2, -0.75)])
    stones("lintel", beam, np.array([[0.70, 0.45, 0.22]]), old.stone, seed=70, cut=0.05)
