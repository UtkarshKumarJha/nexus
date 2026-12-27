"""The land of a map: lanes, squares, river gorge, cliffs, and what grows on them.

Heights are worked out for whole nets of points at once. The rules want level ground wherever units
walk, so all relief there is a few centimetres; the drama begins behind the edge of the field.
Numbers for the country are those of the 1v1 map: place.without() carries them over to a larger one.
"""

import math

import flora
import masonry
import numpy as np
from forge import (
    Array,
    Heap,
    fbm,
    ground,
    mesh,
    mix,
    noise,
    paint,
    rock,
    scatter,
    smooth,
    squares,
    stones,
)
from place import (
    BEYOND,
    BRIDGES,
    CAMPS,
    CASTLE,
    FALL_FAR,
    FALL_NEAR,
    FIELD,
    LANES,
    LARGE,
    LONGER,
    MAP,
    MORE,
    NEXUS,
    SPRING,
    SQUARE,
    TOWERS,
    WARDENS,
    WIDER,
    buildings,
    from_lanes,
    from_paths,
    from_spots,
    on_lane,
    river_x,
    without,
)

LANE = 3.5  # half as wide as the paving
COURTS = (-14.6, 14.6) if LARGE else ()  # y of the round courts between the bases and the edge
WATER = -0.42


def water_at(y: Array) -> Array:
    """The height of the water: it comes down from the far cliffs, and leaves over the near one."""
    far = 4.6 * smooth(FALL_FAR - 0.3, FALL_FAR + 0.5, y) + 5.2 * smooth(
        27.5 + WIDER, 28.4 + WIDER, y
    )
    return WATER + far - 6.2 * smooth(FALL_NEAR + 0.2, FALL_NEAR - 0.5, y)


def _seams(
    x: Array,
    y: Array,
    long: tuple[float, float],
    wide: tuple[float, float],
    seed: int,
    size: float = 30.0,
):
    """Courses of stones across x: distance to the nearest seam, and a random row for each stone."""
    chance = np.random.default_rng(seed)
    x = x + 0.085 * fbm(x * 0.9, y * 0.9, octaves=3, seed=seed)
    y = y + 0.085 * fbm(x * 0.9 + 50, y * 0.9, octaves=3, seed=seed)
    count = int(2 * size / long[0])
    edges = -size + np.cumsum(chance.uniform(*long, count))
    course = np.clip(np.searchsorted(edges, x), 1, count - 1)
    across = int(24 / wide[0])
    splits = (
        -12
        + np.cumsum(chance.uniform(*wide, (count, across)), axis=1)
        - chance.uniform(0, wide[1], (count, 1))
    )
    stone = np.zeros(x.shape, dtype=int)
    for c in np.unique(course):
        here = course == c
        stone[here] = np.clip(np.searchsorted(splits[c], y[here]), 1, across - 1)
    dx = np.minimum(x - edges[course - 1], edges[course] - x)
    dy = np.minimum(y - splits[course, stone - 1], splits[course, stone] - y)
    middle = (
        (edges[course - 1] + edges[course]) / 2,
        (splits[course, stone - 1] + splits[course, stone]) / 2,
    )
    return (
        _rounded(dx, dy),
        middle,
        chance.random((count, across, 8))[course, stone],
        (x - middle[0], y - middle[1]),
    )


def _rounded(dx: Array, dy: Array, r: float = 0.16) -> Array:
    corner = (dx < r) & (dy < r)
    return np.where(corner, r - np.hypot(r - dx, r - dy), np.minimum(dx, dy))


def _rings(x: Array, y: Array, rims: list[float], counts: list[int], seed: int):
    """Wedges of stone around a middle: the same answers as _seams."""
    chance = np.random.default_rng(seed)
    r, turn = np.hypot(x, y), np.arctan2(y, x) / (2 * math.pi) + 0.5
    rims_, counts_ = np.array([0.0, *rims]), np.array([*counts, 1])
    ring = np.clip(np.searchsorted(rims_, r, side="right") - 1, 0, len(rims) - 1)
    many = counts_[ring]
    at = (turn * many + 0.37 * ring) % many
    slab = at.astype(int)
    dx = np.minimum(r - rims_[ring], rims_[ring + 1] - r)
    dx = np.where(ring == 0, rims_[1] - r, dx) if counts[0] == 1 else dx
    dy = np.where(many > 1, (0.5 - np.abs(at - slab - 0.5)) * 2 * math.pi * r / many, 9.0)
    return (
        _rounded(dx, dy, 0.08),
        ring,
        chance.random((len(rims), max(counts), 8))[ring, slab],
        (at - slab - 0.5, r),
    )


def _runes(x: Array, y: Array, inner: float, outer: float, count: int, seed: int) -> Array:
    """A ring of signs cut into the stone: 1 in a cut. Each sign is three or four strokes."""
    r, turn = np.hypot(x, y), (np.arctan2(y, x) / (2 * math.pi) + 0.5) * count
    sign = np.floor(turn).astype(int) % count
    u = (turn - np.floor(turn) - 0.5) * 2 * math.pi * (inner + outer) / 2 / count
    v = r - (inner + outer) / 2
    chance = np.random.default_rng(seed)
    nets = np.array([(i, j) for i in (-1, 0, 1) for j in (-1, 0, 1)]) * np.array([0.12, 0.165])
    near = np.full(x.shape, 9.0)
    for _ in range(4):
        ends = np.array([nets[chance.choice(9, 2, replace=False)] for _ in range(count)])
        a, b = ends[:, 0][sign], ends[:, 1][sign]
        way = b - a
        t = np.clip(
            ((u - a[..., 0]) * way[..., 0] + (v - a[..., 1]) * way[..., 1]) / (way**2).sum(-1), 0, 1
        )
        near = np.minimum(
            near, np.hypot(u - a[..., 0] - t * way[..., 0], v - a[..., 1] - t * way[..., 1])
        )
    rims = np.minimum(np.abs(r - inner), np.abs(r - outer))
    return smooth(0.034, 0.020, np.minimum(near, rims))


def field(xs: Array, ys: Array) -> tuple[Array, dict[str, Array]]:
    """Height and materials of everything in and just around the field."""
    x, y = np.meshgrid(xs, ys)
    away = np.abs(x)
    team = np.sign(x)
    bank = np.abs(x - river_x(y))
    rough = fbm(x * 0.5, y * 0.5, octaves=6, seed=3)
    z = 0.07 * rough + 0.03 * fbm(x * 3.1, y * 3.1, octaves=4, seed=5) - 0.03
    stone, tone, edge, moss, rune = (np.zeros(x.shape) for _ in range(5))

    def lay(
        where: Array,
        gap: Array,
        luck: Array,
        local: tuple[Array, Array],
        green: Array,
        deep: float = 0.15,
        tilt: float = 0.05,
    ) -> None:
        """Puts stones down: they sink, lean and crack a little, each in its own way."""
        chips = 0.055 * fbm(x * 3.3, y * 3.3, octaves=4, seed=11)
        d = gap - 0.028 + np.minimum(chips, 0.012) * (gap < 0.22)
        lean = local[0] * (luck[..., 0] - 0.5) * tilt + local[1] * (luck[..., 1] - 0.5) * tilt
        top = (
            0.055
            + (luck[..., 2] - 0.5) * 0.055
            + lean
            + 0.020 * fbm(x * 2.2, y * 2.2, octaves=5, seed=12)
        )
        turn = luck[..., 3] * math.pi
        line = (
            local[0] * np.cos(turn)
            + local[1] * np.sin(turn)
            + (luck[..., 4] - 0.5) * 0.4
            + 0.10 * fbm(x * 1.9, y * 1.9, octaves=4, seed=13)
        )
        crack = smooth(0.026, 0.006, np.abs(line)) * (luck[..., 5] < 0.30)
        body = smooth(0.0, 0.075, d)
        here = where & (d > -0.01)
        height = top - deep * (1 - body) - 0.05 * crack
        z[here] = np.maximum(z, height)[here] if deep < 0.1 else height[here]
        z[where & ~here] = (top - deep - 0.02)[where & ~here]
        stone[where] = smooth(-0.005, 0.02, d)[where]
        tone[where] = luck[..., 6][where]
        edge[where] = np.where(crack > 0.3, 0.0, np.maximum(d, 0))[where]
        moss[where] = green[where]

    # The lane, laid across the way. Its rim has fallen apart, and grass has taken single stones.
    beside = [on_lane(x, y, lane) for lane in LANES]
    nearest = np.argmin([np.abs(v) for _, v in beside], axis=0)
    for i, (u, v) in enumerate(beside):
        gap, middle, luck, local = _seams(
            u, v, (0.72, 1.25), (0.85, 1.75), 21 + 40 * i, 30 + LONGER
        )
        rim = (
            LANE
            + 0.55 * noise(middle[0] * 0.35, np.sign(middle[1]) * 3.0, seed=6)
            + 0.5 * (luck[..., 7] - 0.5)
        )
        lane = (np.abs(middle[1]) < rim) & (luck[..., 5] < 0.975) & (away < 24.0 + LONGER)
        lay(
            lane
            & (nearest == i)
            & (np.abs(x - river_x(BRIDGES[i])) > 2.97 if LARGE else bank > 2.35),
            gap,
            luck,
            local,
            0.02
            + 0.62 * smooth(LANE - 1.7, LANE + 0.3, np.abs(middle[1]))
            + 0.30 * (luck[..., 2] < 0.2),
        )
    # The squares: large slabs, a kerb, and rings around spring, nexus and tower.
    px = x - team * SQUARE[0]
    r = np.hypot(px, y)
    a, b = (px + y) / math.sqrt(2), (px - y) / math.sqrt(2)
    gap, _, luck, local = _seams(a + team * 3, b, (1.15, 1.6), (1.15, 1.9), 22)
    lay(
        r < SQUARE[1] - 0.55,
        gap,
        luck,
        local,
        0.05 + 0.45 * smooth(4.8, SQUARE[1], r) + 0.2 * (luck[..., 2] < 0.15),
        0.13,
        0.03,
    )
    gap, _, luck, local = _rings(px, y, [SQUARE[1] - 0.55, SQUARE[1]], [1, 44], 23)
    lay(
        (r >= SQUARE[1] - 0.55) & (r < SQUARE[1]),
        gap,
        luck,
        local,
        np.full(x.shape, 0.42),
        0.13,
        0.05,
    )
    z[(r >= SQUARE[1] - 0.55) & (r < SQUARE[1])] += 0.05
    around = [1.3, 1.95, 2.55], [7, 1, 18]
    if LARGE:  # a side lane bends right behind its tower, so its square is wide enough for that
        around = [1.3, 1.95, 2.55, 3.55, 4.55, 5.1], [7, 1, 18, 22, 27, 40]
    for at, aside, rims, counts, seed in (
        (SPRING, 0, [0.55, 1.35, 2.35, 2.98, 3.5], [1, 9, 15, 1, 26], 24),
        (NEXUS, 0, [1.75, 2.45, 3.0], [8, 1, 22], 25),
        *((*tower, *around, 26) for tower in TOWERS),
        *((CASTLE[0], v, [0.9, 1.5, 2.6, 3.7, 4.2], [6, 1, 14, 20, 30], 28) for v in COURTS),
    ):
        qx, qy = x - team * at, y - aside
        r = np.hypot(qx, qy)
        gap, _, luck, local = _rings(qx, qy, rims, counts, seed)
        lay(r < rims[-1], gap, luck, local, 0.02 + 0.4 * (luck[..., 2] < 0.18), 0.10, 0.02)
        k = counts.index(1, 1)
        signs = _runes(
            qx, qy, rims[k - 1] + 0.07, rims[k] - 0.07, round(5.2 * (rims[k] + rims[k - 1])), seed
        ) * (r < rims[k])
        signs *= r > rims[k - 1]
        z -= 0.045 * signs
        rune[:] = np.maximum(rune * (r > rims[-1]), signs)
    # A vein of light in the stone runs from the spring through the nexus to the tower.
    vein = (
        smooth(0.055, 0.03, np.abs(y + 0.10 * noise(x * 0.8, x * 0 + 2.0, seed=8)))
        * (away > TOWERS[0][0] + around[0][-1] - 0.55)
        * (away < NEXUS - 2.5)
    )
    z -= 0.05 * vein * (stone > 0)
    rune[:] = np.maximum(rune, vein * stone)
    # A way leads from each square to the gate of its castle.
    gap, middle, luck, local = _seams(
        y + 40 - WIDER, x - team * CASTLE[0], (0.7, 1.1), (0.8, 1.3), 27, 60.0
    )
    lay(
        (np.abs(middle[1]) < 1.55 + 0.4 * (luck[..., 7] - 0.5))
        & (np.hypot(px, y) > SQUARE[1])
        & (y > 0)
        & (from_spots(away, y, [(CASTLE[0], v) for v in COURTS]) > 4.2),
        gap,
        luck,
        (local[0], local[1]),
        0.1 + 0.4 * (np.abs(middle[1]) > 0.8),
    )
    # Single slabs lead to the camps, and what is left of a ring of stone lies around each.
    if LARGE:
        gap, middle, luck, local = _seams(x, y, (0.7, 1.1), (0.7, 1.2), 29, 50.0)
        slab = (from_paths(*middle) < 0.95) & (luck[..., 5] < 0.42) & (bank > 2.6)
        lay(slab & (stone == 0), gap, luck, local, 0.25 + 0.5 * luck[..., 2], 0.09, 0.12)
        for i, (cx, cy) in enumerate(CAMPS):
            rims, counts = [0.75, 1.5, 2.3, 2.9], [5, 8, 13, 17]
            gap, ring, luck, local = _rings(x - cx, y - cy, rims, counts, 30 + i)
            here = np.hypot(x - cx, y - cy) < 2.9
            z[here], stone[here] = -0.05 + 0.04 * rough[here], 0
            kept = here & (luck[..., 5] < np.array([1.0, 0.45, 0.75, 0.5])[ring])
            lay(kept, gap, luck, local, 0.3 + 0.5 * luck[..., 2], 0.09, 0.10)
    # Earth is trodden flat beside the lane. The river has cut its bed.
    z[stone == 0] -= 0.02
    shore = bank - 0.55 * fbm(x * 0.55, y * 0.55, octaves=4, seed=9)
    cut = smooth(2.45, 0.7, shore)
    z = z - 1.25 * cut + 0.16 * cut * fbm(x * 1.6, y * 1.6, octaves=5, seed=10)
    # A slab in the river is home to each Warden.
    for i, (cx, cy) in enumerate(WARDENS):
        rims = [0.62, 1.02, 1.34]
        gap, _, luck, local = _rings(x - cx, y - cy, rims, [6, 1, 11], 35 + i)
        r = np.hypot(x - cx, y - cy)
        lay(r < rims[-1], gap, luck, local, 0.1 + 0.4 * luck[..., 2], 0.10, 0.03)
        signs = _runes(x - cx, y - cy, rims[0] + 0.05, rims[1] - 0.05, 9, 35 + i)
        signs *= (r > rims[0]) & (r < rims[1])
        z -= 0.045 * signs
        rune[:] = np.maximum(rune, signs)
    wet = smooth(WATER + 0.22, WATER + 0.05, z) * (bank < 4)
    return z, {
        "stone": stone,
        "tone": tone,
        "edge": edge,
        "moss_at": moss,
        "wet": wet,
        "rune": rune,
    }


def terrain(x: Array, y: Array) -> Array:
    """The country around the field: cliffs rise on the far side and drop on the near one."""
    u, v = without(x, LONGER), without(y, WIDER)
    home = np.exp(-(((np.abs(u) - 27) / 9.5) ** 4))  # room for a castle behind each square
    ledges = 1.5 * fbm(x * 0.42, y * 0.42, octaves=5, seed=30, ridged=True) - 0.7
    a = ledges + v - 9.4 - 2.4 * fbm(x * 0.13, y * 0.05, octaves=4, seed=31) - 10.5 * home
    h = 0.35 * smooth(-0.5, 1.5, a) + (4.1 + 1.6 * noise(x * 0.08, y * 0.02, seed=32)) * smooth(
        1.4, 3.1, a
    )
    b = ledges + v - 25 - 5 * fbm(x * 0.07, y * 0.04, octaves=3, seed=33) - 6 * home
    h = h + 5.5 * smooth(0, 2.2, b) + 0.10 * np.clip(b - 3, 0, 40)
    right = 0.8 * ledges + u - 37.0 - 1.6 * fbm(x * 0.05, y * 0.13, octaves=4, seed=34)
    h = np.maximum(h, 4.6 * smooth(0.8, 2.6, right) + 0.12 * np.clip(right - 3, 0, 40))
    near = -9.3 - v + 1.7 * fbm(x * 0.14, y * 0.05, octaves=4, seed=35)
    near = near - 1.5 * np.exp(-(((x - river_x(y)) / 4.5) ** 4))  # a lip for the river to fall from
    left = -37.2 - u + 1.5 * fbm(x * 0.05, y * 0.14, octaves=4, seed=36)
    drop = np.maximum(near, np.where(v < 14, left, -9.0))
    h = h - 6.6 * smooth(0.1, 1.5, drop) - 0.05 * np.clip(drop - 2, 0, 60)
    h = h + 0.45 * fbm(x * 0.25, y * 0.25, octaves=5, seed=37) * smooth(
        0, 2, np.maximum(np.maximum(a, drop), right)
    )
    bank = np.abs(x - river_x(y)) - 0.5 * fbm(x * 0.5, y * 0.5, octaves=4, seed=38)
    level = water_at(y)
    bed = level - 0.75 + 0.35 * fbm(x * 0.9, y * 0.9, octaves=4, seed=39)
    return np.where(bank < 5.0, mix(np.minimum(h, bed), h, smooth(1.5, 3.4, bank)), h)


def build(fine: float, crowd: float, ruined: bool = False) -> None:
    """`fine` is the size of the smallest relief, `crowd` the share of the small plants to grow."""
    soil = paint("field_ground", bump=0.035, glow=0.8)
    xs = np.arange(-38.2 - LONGER, 38.2 + LONGER, fine)
    ys = np.arange(-10.2 - WIDER, 12.8 + WIDER, fine)
    z, notes = field(xs, ys)
    x, y = np.meshgrid(xs, ys)
    if ruined:  # the light in the ground goes out with the building that it fed
        for a, b in buildings():
            notes["rune"] = notes["rune"] * smooth(3.4, 4.6, np.hypot(x - a, y - b))
    # At its rim the fine ground turns into the coarse country.
    inside = np.minimum(FIELD[1] + 1.3 - np.abs(y), FIELD[0] + 4.0 - np.abs(x))
    inside = np.maximum(inside, np.where(y > 0, 2.6 - np.abs(np.abs(x) - CASTLE[0]), -1))
    z = mix(terrain(x, y), z, smooth(0, 1.0, inside))
    ground("field", xs, ys, z, soil, **notes)
    wide = np.arange(-63 - BEYOND, 63 + BEYOND, 0.16)
    x, y = np.meshgrid(wide, wide)
    h = terrain(x, y)
    slope = np.hypot(*np.gradient(h, 0.16))
    u, v = np.abs(without(x, LONGER)), without(y, WIDER)
    seen = np.abs(x) + np.abs(y) < 78 + BEYOND
    hidden = (u < 37.6) & (v > -9.7) & (v < 12.3)
    ground(
        "country",
        wide,
        wide,
        h - 0.25 * ((u < 38.2) & (v > -10.2) & (v < 12.8)),
        soil,
        keep=seen & ~hidden,
        wet=smooth(0.25, 0.02, h - water_at(y)) * (np.abs(x - river_x(y)) < 4),
    )
    _water()
    for i, y0 in enumerate(BRIDGES):
        _bridge(y0, 51 + i)
    if LARGE:
        _pillars()
    masonry.build(ruined)
    _rocks(x, y, h, slope, seen & ~hidden)
    _crystals(x, y, h)
    _plants(x, y, h, slope, seen, xs, ys, z, notes, crowd)


def _water() -> None:
    along = np.arange(-60 - BEYOND, 60 + BEYOND, 0.09)
    across = np.linspace(-3.6, 3.6, 73)
    v, u = np.meshgrid(along, across, indexing="ij")
    falling = np.maximum(
        np.exp(-((v - FALL_FAR) ** 2) / 0.9), np.exp(-((v - FALL_NEAR + 0.2) ** 2) / 0.9)
    )
    u = u * (1 - 0.42 * falling)
    x, z = river_x(v) + u, water_at(v)
    inside = np.abs(v) < 9.7 + WIDER
    bed = np.where(inside, 0, terrain(x, v))
    bed[inside] = -1.25 * smooth(2.45, 0.7, np.abs(u))[inside]
    deep = np.clip(z - bed, 0, 1.2)
    steep = np.abs(np.gradient(z, 0.09, axis=0))
    near_fall = (
        np.exp(-np.clip(FALL_FAR - v, 0, 9) / 1.6) * (v < FALL_FAR + 1)
        + np.exp(-np.abs(v - FALL_NEAR + 1.2) / 1.1) * 0.9
    )
    strands = fbm(u * 3.2, v * 0.12, octaves=4, seed=42)
    foam = np.clip(
        (0.42 + 1.1 * strands) * smooth(0.2, 1.4, steep)
        + 0.55 * smooth(0.30, 0.04, deep)
        + 0.55 * near_fall
        + 0.6 * smooth(1.75, 1.3, from_spots(x, v, WARDENS) + 0.5 * strands),
        0,
        1.3,
    )
    push = 0.22 * strands * smooth(0.4, 2.0, steep)  # strands stand out from the fall
    points = np.stack(
        [x, v - push, z + 0.02 * fbm(x * 1.5, v * 1.5, octaves=3, seed=41)], -1
    ).reshape(-1, 3)
    surface = paint("water", bump=0.05)
    nodes, links = surface.node_tree.nodes, surface.node_tree.links
    code = next(n for n in nodes if n.type == "SCRIPT")
    clear, both = nodes.new("ShaderNodeBsdfTransparent"), nodes.new("ShaderNodeMixShader")
    clear.inputs[0].default_value = (0.45, 0.80, 0.78, 1)
    links.new(code.outputs["Clear"], both.inputs[0])
    links.new(nodes["Principled BSDF"].outputs[0], both.inputs[1])
    links.new(clear.outputs[0], both.inputs[2])
    links.new(both.outputs[0], nodes["Material Output"].inputs["Surface"])
    mesh("water", points, squares(*v.shape), surface, deep=deep.ravel(), foam=foam.ravel())


def _bridge(y0: float, seed: int) -> None:
    """Old masonry: an arch over the river, paved like the lane, with low walls."""
    half = MAP["river"]["bridge"]
    chance = np.random.default_rng(seed)
    old = paint("hewn", bump=0.03, moss=0.32, foot=-1.2)
    middle, size = [], []
    xs = -3.0
    while xs < 3.0:  # the deck
        long = chance.uniform(0.62, 0.9)
        y = -half - 0.15
        while y < half + 0.1:
            wide = min(chance.uniform(0.9, 1.6), half + 0.15 - y)
            if wide > 0.25:
                middle.append([xs + long / 2, y + wide / 2, -0.13 + chance.normal(0, 0.012)])
                size.append([long / 2 - 0.012, wide / 2 - 0.012, 0.17])
            y += wide
        xs += long
    stones(
        f"deck {y0}",
        np.array(middle) + [river_x(y0), y0, 0],
        np.array(size),
        old,
        cut=0.035,
        seed=1,
        wild=0.008,
    )
    for side in (-1, 1):
        middle, size, turn = [], [], []
        x = river_x(y0 + side * half)
        for i in range(13):  # the arch, seen from the side
            angle = math.pi * (i + 0.5) / 13
            middle.append(
                [x + 2.75 * math.cos(angle), side * (half + 0.12), -1.55 + 1.25 * math.sin(angle)]
            )
            size.append([0.2, 0.25, 0.3])
        for i in range(8):  # the low walls
            middle.append([x - 3.15 + i * 0.9, side * (half + 0.18), 0.24])
            size.append([0.44, 0.17, 0.25])
        for i in (-3.7, 3.7):  # posts at their ends
            middle += [[x + i, side * (half + 0.2), 0.36], [x + i, side * (half + 0.2), 0.90]]
            size += [[0.30, 0.30, 0.48], [0.38, 0.38, 0.08]]
        turn = np.zeros(len(middle))
        stones(
            f"parapet {side} {y0}",
            np.array(middle) + [0, y0, 0],
            np.array(size),
            old,
            cut=0.045,
            seed=3 + side,
            turn=turn + chance.normal(0, 0.02, len(middle)),
        )


def _pillars() -> None:
    """Two old stones stand in the river at the home of each Warden."""
    old = paint("hewn", bump=0.03, moss=0.30, foot=-0.6)
    middle, size, turn = [], [], []
    for _, y in WARDENS:
        for side in (-1, 1):
            v = y + side * 1.95
            for z, half in (
                (-0.35, (0.44, 0.40, 0.42)),
                (0.60, (0.30, 0.27, 0.60)),
                (1.30, (0.37, 0.33, 0.11)),
            ):
                middle.append([river_x(v), v, z])
                size.append(half)
                turn.append(0.3 * side)
    stones("pillars", np.array(middle), np.array(size), old, cut=0.05, seed=9, turn=np.array(turn))


def _rocks(x: Array, y: Array, h: Array, slope: Array, seen: Array) -> None:
    chance = np.random.default_rng(61)
    stone = paint("rock", bump=0.10, moss=0.40)
    kinds = [
        rock(f"rock {i}", 70 + i, stone, detail=6, cuts=(22, 14, 18, 26, 12, 20)[i])
        for i in range(6)
    ]
    tall = [rock(f"crag {i}", 90 + i, stone, detail=6, cuts=24, flat=1.35) for i in range(4)]
    steep = np.argwhere(seen & (slope > 1.0))
    pick = steep[chance.integers(len(steep), size=int(len(steep) * 0.0256 * 1.9))]
    at = np.stack([x[*pick.T], y[*pick.T], h[*pick.T]], 1) + chance.normal(0, 0.15, (len(pick), 3))
    size = chance.uniform(0.6, 2.1, len(pick))[:, None] * np.array([1.0, 0.8, 1.0])
    turn = np.stack(
        [
            chance.normal(0, 0.16, len(pick)),
            chance.normal(0, 0.16, len(pick)),
            chance.uniform(0, 6.3, len(pick)),
        ],
        1,
    )
    scatter("crags", tall, at - [0, 0, 0.3], turn, size, chance.integers(4, size=len(pick)))
    # Along the river, at the rim of the field, and strewn about.
    spots, sizes = [], []
    for side in (-1, 1):
        for v in np.arange(-58 - BEYOND, 58 + BEYOND, 0.55):
            if min(abs(v - y0) for y0 in BRIDGES) < 5.0:
                continue
            u = chance.uniform(1.75, 2.7)
            spots.append([river_x(v) + side * u, v, 0])
            sizes.append(chance.choice([0.18, 0.28, 0.42, 0.62], p=[0.35, 0.33, 0.22, 0.10]))
    for _ in range(int(420 * MORE)):
        spots.append(
            [
                chance.uniform(-36 - LONGER, 36 + LONGER),
                chance.choice([-1, 1]) * (FIELD[1] + abs(chance.normal(0.9, 0.7))),
                0,
            ]
        )
        sizes.append(chance.choice([0.10, 0.18, 0.3, 0.5], p=[0.4, 0.3, 0.2, 0.1]))
    for _ in range(int(260 * MORE**2)):
        spots.append(
            [
                chance.uniform(-34 - LONGER, 34 + LONGER),
                chance.choice([-1, 1]) * chance.uniform(LANE + 0.5, FIELD[1]),
                0,
            ]
        )
        sizes.append(chance.uniform(0.04, 0.12))
    for v in (FALL_FAR + 0.3, FALL_NEAR + 0.1, 28.0 + WIDER):
        for side in (-1, 1):
            for _ in range(5):
                spots.append(
                    [river_x(v) + side * chance.uniform(2.2, 3.4), v + chance.uniform(-0.9, 0.6), 0]
                )
                sizes.append(chance.uniform(0.6, 1.25))
    spots, sizes = np.array(spots), np.array(sizes)
    far = np.hypot(np.abs(spots[:, 0]) - SQUARE[0], spots[:, 1]) > SQUARE[1] + 0.3
    far &= (from_lanes(*spots[:, :2].T) > LANE + 0.4) | (sizes > 0.12)
    spots, sizes = spots[far], sizes[far]
    inside = (np.abs(spots[:, 1]) < 9 + WIDER) & (np.abs(spots[:, 0]) < 36 + LONGER)
    bank = np.abs(spots[:, 0] - river_x(spots[:, 1]))
    spots[:, 2] = (
        np.where(inside, -1.2 * smooth(2.45, 0.7, bank), terrain(spots[:, 0], spots[:, 1]))
        - 0.15 * sizes
    )
    n = len(spots)
    turn = np.stack(
        [chance.normal(0, 0.2, n), chance.normal(0, 0.2, n), chance.uniform(0, 6.3, n)], 1
    )
    scatter("boulders", kinds, spots, turn, sizes, chance.integers(6, size=n))
    # Walls are steep, so they get as many as their own size asks for, not that of the ground below.
    chance = np.random.default_rng(62)
    river = (np.abs(x - river_x(y)) < 3.6) & (np.abs(y) < 9.4 + WIDER)
    walls = np.argwhere((slope > 0.9) & ~river & (np.abs(x) + np.abs(y) < 78 + BEYOND))
    area = np.hypot(1, slope[*walls.T]) * 0.0256
    n = int(area.sum() * 1.15)
    pick = walls[chance.choice(len(walls), size=n, p=area / area.sum())]
    size = chance.choice([0.35, 0.55, 0.85, 1.25], n, p=[0.3, 0.3, 0.25, 0.15])
    # None reaches into the field, where units walk.
    outside = np.maximum(np.abs(x[*pick.T]) - FIELD[0], np.abs(y[*pick.T]) - FIELD[1])
    size = np.minimum(size * chance.uniform(0.8, 1.25, n), 0.2 + 0.8 * np.clip(outside, 0, None))
    at = np.stack([x[*pick.T], y[*pick.T], h[*pick.T] - 0.35 * size], 1)
    turn = np.stack(
        [chance.normal(0, 0.25, n), chance.normal(0, 0.25, n), chance.uniform(0, 6.3, n)], 1
    )
    scatter("walls", kinds + tall, at, turn, size, chance.integers(10, size=n))


def _crystals(x: Array, y: Array, h: Array) -> None:
    """Light that has grown out of the rock, in the colour of the people who live there."""
    chance = np.random.default_rng(95)
    for side, colour in ((-1, (0.10, 0.62, 1.0)), (1, (1.0, 0.17, 0.025))):
        glass = paint("plain", glow=1.0, one=colour, two=tuple(0.35 * v for v in colour), shine=0.5)
        kinds = []
        for k in range(3):
            heap = Heap()
            for i in range(7):
                r = chance.uniform(0.05, 0.11)
                tall = chance.uniform(0.35, 0.95) * (1.0 if i else 1.4)
                lean = chance.normal(0, 0.28, 2) if i else np.zeros(2)
                angle = np.arange(6) * math.pi / 3
                rows = [(r * 0.8, -0.1), (r, 0.7 * tall), (0.004, tall)]
                ring = np.stack([np.cos(angle), np.sin(angle), np.zeros(6)], 1)
                points = np.concatenate([a * ring + [0, 0, z] for a, z in rows])
                points[:, :2] += points[:, 2:] * lean + chance.normal(0, 0.16, 2) * (i > 0)
                heap.add(points, squares(3, 6, ring=True), tone=chance.random())
            kinds.append(heap.done(f"crystals {side} {k}", glass, show=False, soft=False))
        spots = []
        for _ in range(int(34 * MORE)):
            u = side * chance.uniform(5, 36 + LONGER)
            far, near = chance.uniform(8.9, chance.choice([12.5, 20])), -chance.uniform(8.8, 10.2)
            v = far if chance.random() < 0.67 else near
            spots.append([u, v + math.copysign(WIDER, v)])
        spots = np.array(spots)
        spots = spots[np.abs(np.abs(spots[:, 0]) - CASTLE[0]) + 8 * (spots[:, 1] < 0) > 7.6]
        foot = np.where(np.abs(spots[:, 1]) < 9.7 + WIDER, 0.0, _heights(spots, x, h))
        n = len(spots)
        turn, size = chance.uniform(0, 6.3, n), chance.uniform(0.6, 1.4, n)
        at = np.column_stack([spots, foot])
        scatter(f"crystal {side}", kinds, at, turn, size, chance.integers(3, size=n))


def _spread(chance, x: Array, y: Array, good: Array, apart: float, many: int) -> Array:
    """Random places where `good` is true, at least `apart` from each other."""
    found = np.argwhere(good)
    pick = found[chance.permutation(len(found))[: many * 6]]
    spots = np.stack([x[*pick.T], y[*pick.T]], 1) + chance.uniform(-0.08, 0.08, (len(pick), 2))
    grid: dict[tuple[int, int], list[Array]] = {}
    kept = []
    for spot in spots:
        cell = int(spot[0] // apart), int(spot[1] // apart)
        near = (
            s
            for i in (-1, 0, 1)
            for j in (-1, 0, 1)
            for s in grid.get((cell[0] + i, cell[1] + j), ())
        )
        if all((s[0] - spot[0]) ** 2 + (s[1] - spot[1]) ** 2 > apart**2 for s in near):
            grid.setdefault(cell, []).append(spot)
            kept.append(spot)
            if len(kept) == many:
                break
    return np.array(kept)


def _heights(spots: Array, x: Array, h: Array) -> Array:
    """The height of the coarse country at some places."""
    low, step = x[0, 0], x[0, 1] - x[0, 0]
    i, j = np.clip(((spots[:, ::-1] - low) / step).astype(int), 0, len(h) - 1).T
    return h[i, j]


def _plants(
    x: Array,
    y: Array,
    h: Array,
    slope: Array,
    seen: Array,
    xs: Array,
    ys: Array,
    z: Array,
    notes: dict,
    crowd: float,
) -> None:
    chance = np.random.default_rng(81)
    bark = paint("bark", bump=0.05)
    greens = [
        paint(
            "leaf",
            through=0.35,
            deep=(0.012, 0.055, 0.034),
            fresh=(0.075, 0.215, 0.115),
            drying=0.0,
        ),
        paint(
            "leaf",
            through=0.35,
            deep=(0.022, 0.060, 0.010),
            fresh=(0.130, 0.225, 0.035),
            other=(1.7, 1.15, 0.8),
        ),
        paint(
            "leaf",
            through=0.35,
            deep=(0.075, 0.020, 0.007),
            fresh=(0.300, 0.085, 0.018),
            dry=(0.30, 0.030, 0.012),
            drying=0.25,
            other=(1.25, 2.6, 1.2),
        ),
    ]
    needles = [
        paint(
            "leaf",
            through=0.15,
            deep=(0.006, 0.028, 0.022),
            fresh=(0.030, 0.095, 0.070),
            drying=0.0,
        ),
        paint(
            "leaf",
            through=0.15,
            deep=(0.012, 0.030, 0.012),
            fresh=(0.060, 0.105, 0.034),
            drying=0.0,
        ),
    ]
    trees = [
        flora.broadleaf(f"tree {i}", 100 + i, bark, greens[i // 2], tall=(7.5, 6.2)[i % 2])
        for i in range(6)
    ]
    trees += [
        flora.conifer(f"fir {i}", 120 + i, bark, needles[i // 2], tall=(9.5, 7.5)[i % 2])
        for i in range(4)
    ]
    blossom = paint(
        "leaf",
        through=0.4,
        deep=(0.10, 0.12, 0.26),
        fresh=(0.42, 0.50, 0.78),
        dry=(0.62, 0.62, 0.80),
        drying=0.2,
    )
    trees += [
        flora.broadleaf(
            f"moon {i}", 110 + i, bark, blossom, tall=(5.6, 4.6)[i], many=22000, big=0.14
        )
        for i in range(2)
    ]
    trees += [flora.dead(f"dead {i}", 130 + i, bark) for i in range(2)]
    u, v = without(x, LONGER), without(y, WIDER)
    home = np.hypot(np.abs(u) - 26.5, v - 14.5) < 9.5
    castle = (np.abs(np.abs(u) - 26.5) < 8.6) & (v > 11.6) & (v < 21) | (
        np.abs(np.abs(u) - 26.5) < 2.0
    ) & (v > 6) & (v < 14)
    bank = np.abs(x - river_x(y))
    high = (v > 11) | (u > 40)
    low = (v < -12.2) | ((u < -40.5) & (v < 20))
    good = seen & (slope < 0.75) & (bank > 3.6) & (high | low) & ~home
    good &= (fbm(x * 0.085, y * 0.085, octaves=3, seed=84) < 0.20) | (np.abs(v) > 32)
    near_edge = (v > 9) & (v < 16.5) | (u > 37) & (u < 43)
    good &= ~near_edge | (chance.random(x.shape) < 0.0012)
    spots = _spread(chance, x, y, good, 2.45, int(1500 * MORE * min(crowd * 2, 1)))
    side = spots[:, 0] / (17 + LONGER / 2) + chance.normal(0, 0.33, len(spots))
    fir = chance.random(len(spots)) < 0.30 + 0.35 * (np.abs(spots[:, 1]) > 26 + WIDER)
    kind = np.where(side < -0.35, 0, np.where(side < 0.40, 2, 4)) + chance.integers(
        2, size=len(spots)
    )
    kind = np.where(fir, np.where(side < 0.2, 6, 8) + chance.integers(2, size=len(spots)), kind)
    kind = np.where(
        (side > 0.5) & (chance.random(len(spots)) < 0.12),
        12 + chance.integers(2, size=len(spots)),
        kind,
    )
    kind = np.where(
        (side < -0.25) & (np.abs(spots[:, 1]) < 24 + WIDER) & (chance.random(len(spots)) < 0.17),
        10 + chance.integers(2, size=len(spots)),
        kind,
    )
    at = np.column_stack([spots, _heights(spots, x, h) - 0.12])
    turn = np.stack(
        [
            chance.normal(0, 0.05, len(at)),
            chance.normal(0, 0.05, len(at)),
            chance.uniform(0, 6.3, len(at)),
        ],
        1,
    )
    scatter("trees", trees, at, turn, chance.uniform(0.72, 1.18, len(at)), kind)
    print(len(at), "trees")
    # Undergrowth.
    small = [flora.fern(f"fern {i}", 140 + i, greens[i]) for i in range(2)]
    small += [flora.bush(f"bush {i}", 150 + i, bark, greens[i]) for i in range(3)]
    good = (
        seen
        & (slope < 1.2)
        & (bank > 2.9)
        & ((np.abs(v) > 9.0) | (np.abs(u) > 37.5))
        & ~castle
        & (~home | (chance.random(x.shape) < 0.25))
    )
    spots = _spread(chance, x, y, good, 0.62, int(9000 * MORE * crowd))
    warm = spots[:, 0] / (17 + LONGER / 2) + chance.normal(0, 0.4, len(spots)) > 0.45
    leafy = chance.random(len(spots)) < 0.45
    kind = np.where(
        leafy, np.where(warm, 4, 2 + (spots[:, 0] > -10)), (spots[:, 0] > -8).astype(int)
    )
    at = np.column_stack([spots, _heights(spots, x, h) - 0.03])
    scatter(
        "undergrowth",
        small,
        at,
        chance.uniform(0, 6.3, len(at)),
        np.where(leafy, chance.uniform(0.7, 1.7, len(at)), chance.uniform(0.7, 1.3, len(at))),
        kind,
        room=3.0,
    )
    # Grass: short in the field, higher outside.
    blades = [
        paint(
            "leaf",
            through=0.3,
            deep=(0.014, 0.042, 0.016),
            fresh=(0.080, 0.175, 0.062),
            drying=0.02,
        ),
        paint(
            "leaf",
            through=0.3,
            deep=(0.022, 0.040, 0.008),
            fresh=(0.125, 0.170, 0.032),
            drying=0.10,
        ),
        paint(
            "leaf",
            through=0.3,
            deep=(0.055, 0.034, 0.010),
            fresh=(0.250, 0.170, 0.050),
            dry=(0.30, 0.13, 0.04),
            drying=0.35,
        ),
    ]
    tufts = [flora.tuft(f"tuft {i}", 160 + i, blades[i // 2]) for i in range(6)]
    petals = [
        paint("plain", through=0.3, one=c, two=tuple(0.7 * v for v in c))
        for c in ((0.55, 0.62, 0.85), (0.80, 0.74, 0.55), (0.75, 0.16, 0.05))
    ]
    flowers = [flora.flower(f"flower {i}", 170 + i, blades[min(i, 1)], petals[i]) for i in range(3)]
    fx, fy = np.meshgrid(xs, ys)
    free = (notes["stone"] < 0.3) & (z > WATER + 0.25) & (np.abs(fy) < 9.6 + WIDER)
    lush = (
        fbm(fx * 0.45, fy * 0.45, octaves=4, seed=82)
        + 0.42 * smooth(LANE, LANE + 1.8, from_lanes(fx, fy))
        - 0.10
        - (0.10 if LARGE else 0.25) * smooth(4, 26 + LONGER, fx)
        - 0.8 * smooth(1.5, 0.6, from_paths(fx, fy))
        - 0.6 * smooth(3.6, 2.6, from_spots(fx, fy, CAMPS))
        - 1.5 * smooth(2.0, 1.7, from_spots(fx, fy, WARDENS))
    )
    found = np.argwhere(free & (chance.random(free.shape) < np.clip(lush * 2.2, 0.02, 1)))
    pick = found[chance.integers(len(found), size=int(60000 * MORE**2 * crowd))]
    inner = np.stack([fx[*pick.T], fy[*pick.T], z[*pick.T] - 0.015], 1)
    good = seen & (slope < 1.3) & (bank > 2.6) & ((np.abs(v) > 9.4) | (np.abs(u) > 37.4)) & ~castle
    found = np.argwhere(good)
    pick = found[chance.integers(len(found), size=int(230000 * MORE * crowd))]
    outer = np.stack([x[*pick.T], y[*pick.T], h[*pick.T] - 0.02], 1) + np.column_stack(
        [chance.uniform(-0.08, 0.08, (len(pick), 2)), np.zeros(len(pick))]
    )
    at = np.concatenate([inner, outer])
    size = np.concatenate(
        [chance.uniform(0.45, 0.95, len(inner)), chance.uniform(0.8, 1.7, len(outer))]
    )
    side = at[:, 0] / (16 + LONGER / 2) + chance.normal(0, 0.35, len(at))
    kind = np.where(side < -0.3, 0, np.where(side < 0.45, 2, 4)) + chance.integers(2, size=len(at))
    bloom = (fbm(at[:, 0] * 0.35, at[:, 1] * 0.35, octaves=3, seed=83) > 0.16) & (
        chance.random(len(at)) < 0.10
    )
    kind = np.where(bloom, 6 + np.where(side < -0.2, 0, np.where(side < 0.6, 1, 2)), kind)
    scatter("grass", tufts + flowers, at, chance.uniform(0, 6.3, len(at)), size, kind, room=3.0)
    _litter(fx, fy, z, notes["stone"])
    if LARGE:
        _jungle(chance, fx, fy, z, free & (lush > 0.05), greens)


def _litter(x: Array, y: Array, z: Array, stone: Array) -> None:
    """Fallen leaves: many below the red forest, few on the green side, and in drifts."""
    chance = np.random.default_rng(86)
    paints = [
        paint("leaf", deep=a, fresh=b, dry=c, drying=0.3)
        for a, b, c in (
            ((0.090, 0.080, 0.012), (0.250, 0.190, 0.030), (0.20, 0.10, 0.03)),
            ((0.130, 0.018, 0.006), (0.330, 0.080, 0.016), (0.36, 0.17, 0.03)),
        )
    ]
    handfuls = [flora.fallen(f"fallen {i}", 200 + i, paints[i // 2]) for i in range(4)]
    much = 0.10 + 0.75 * smooth(-8, 16 + LONGER / 2, x)
    much = much * smooth(-0.12, 0.30, fbm(x * 0.4, y * 0.4, octaves=4, seed=87))
    much = much * np.where(from_lanes(x, y) < LANE, 0.25, 1.0)  # who walks there must stand out
    dry = (z > WATER + 0.25) & (np.abs(y) < 9.6 + WIDER)
    found = np.argwhere(dry & (chance.random(x.shape) < much))
    pick = found[chance.integers(len(found), size=int(5000 * MORE))]
    at = np.stack([x[*pick.T], y[*pick.T], z[*pick.T] + 0.05 - 0.04 * stone[*pick.T]], 1)
    red = (at[:, 0] / 12 + chance.normal(0, 0.5, len(at)) > -0.1) * 2
    kind = red + chance.integers(2, size=len(at))
    size = chance.uniform(0.8, 1.3, len(at))
    scatter("litter", handfuls, at, chance.uniform(0, 6.3, len(at)), size, kind, room=3.0)


def _jungle(chance, x: Array, y: Array, z: Array, good: Array, greens: list) -> None:
    """Between the lanes: ferns, and mushrooms that shine. All of it is lower than a knee."""
    good = good & (from_lanes(x, y) > LANE + 0.9) & (np.abs(y) < FIELD[1])
    pick = np.argwhere(good & (fbm(x * 0.3, y * 0.3, octaves=3, seed=85) > 0.02))
    pick = pick[chance.integers(len(pick), size=1500)]
    at = np.stack([x[*pick.T], y[*pick.T], z[*pick.T] - 0.02], 1)
    ferns = [flora.fern(f"low fern {i}", 180 + i, greens[i]) for i in range(3)]
    warm = at[:, 0] / 20 + chance.normal(0, 0.3, len(at))
    kind = np.where(warm < -0.1, 0, np.where(warm < 0.5, 1, 2))
    size = chance.uniform(0.38, 0.62, len(at))
    scatter("ferns", ferns, at, chance.uniform(0, 6.3, len(at)), size, kind, room=3.0)
    near = [good & (np.hypot(x - a, y - b) < 4.6) for a, b in CAMPS]
    spots = []
    for ring in [*near, good, good]:
        pick = np.argwhere(ring)
        for i, j in pick[chance.integers(len(pick), size=9)]:
            for _ in range(chance.integers(3, 8)):
                u, v = chance.normal(0, 0.24, 2)
                spots.append([x[i, j] + u, y[i, j] + v, z[i, j] - 0.02])
    at = np.array(spots)
    looks = ((0.015, 0.085, 0.100), (0.10, 0.95, 0.75)), ((0.200, 0.035, 0.012), (1.0, 0.50, 0.09))
    caps = [
        flora.mushroom(f"mushroom {i}", 190 + i, paint("cap", glow=1.0, skin=skin, light=light))
        for i, (skin, light) in enumerate(looks)
    ]
    size = chance.uniform(0.6, 1.5, len(at))
    warm = (at[:, 0] > 0).astype(int)
    scatter("mushrooms", caps, at, chance.uniform(0, 6.3, len(at)), size, warm, room=3.0)
