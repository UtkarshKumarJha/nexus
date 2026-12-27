"""Trees, grass and small plants, grown from numbers."""

import math

import bpy
import numpy as np
from forge import Array, Heap, mesh, noise, paint, smooth, squares, tube

GOLDEN = math.pi * (3 - math.sqrt(5))


def _unit(v: Array) -> Array:
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


def _frame(ahead: Array) -> tuple[Array, Array]:
    helper = np.array([1.0, 0, 0]) if abs(ahead[2]) > 0.9 else np.array([0, 0, 1.0])
    u = _unit(np.cross(ahead, helper))
    return u, np.cross(ahead, u)


def _branch(
    start: Array, ahead: Array, length: float, steps: int, lift: float, bend: float, chance
) -> Array:
    path = [start]
    for _ in range(steps):
        ahead = _unit(ahead + chance.normal(0, bend, 3) + np.array([0, 0, lift]))
        path.append(path[-1] + ahead * length / steps)
    return np.array(path)


def _leaves(at: Array, ahead: Array, size: Array, chance, fold: float = 0.35, slim: float = 0.42):
    """A folded leaf of four triangles at each place, looking along `ahead`."""
    n = len(at)
    side = _unit(np.cross(ahead, chance.normal(size=(n, 3))))
    face = np.cross(side, ahead)
    s = size[:, None]
    points = np.stack(
        [
            at,
            at + (ahead * 0.45 + side * slim + face * fold * 0.4) * s,
            at + ahead * s - face * 0.12 * s,
            at + (ahead * 0.45 - side * slim + face * fold * 0.4) * s,
            at + (ahead * 0.5) * s,
        ],
        1,
    ).reshape(-1, 3)
    shape = np.array([[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])
    return points, (shape[None] + 5 * np.arange(n)[:, None, None]).reshape(-1, 3)


def _tree_of(name: str, wood: Heap, crown: tuple, bark, leaf, tones: Array, shade: Array):
    """Trunk and crown as one object with two materials."""
    trunk = wood.done(name + " wood", bark, show=False)
    points, faces = crown
    green = mesh(
        name + " crown",
        points,
        faces,
        leaf,
        soft=False,
        show=False,
        tone=np.repeat(tones, 5),
        shade=np.repeat(shade, 5),
    )
    for part in (trunk, green):
        bpy.context.scene.collection.objects.link(part)
    bpy.ops.object.select_all(action="DESELECT")
    trunk.select_set(True)
    green.select_set(True)
    bpy.context.view_layer.objects.active = trunk
    bpy.ops.object.join()
    trunk.name = name
    bpy.context.scene.collection.objects.unlink(trunk)
    return trunk


def broadleaf(
    name: str,
    seed: int,
    bark,
    leaf,
    tall: float = 7.0,
    wide: float = 0.62,
    many: int = 64000,
    big: float = 0.115,
    clumps: int = 210,
):
    """An old tree with a wide crown of leaves in clumps. Its height is about `tall`."""
    chance = np.random.default_rng(seed)
    wood = Heap()
    ends: list[Array] = []

    def grow(start: Array, ahead: Array, length: float, thick: float, level: int) -> None:
        steps = (9, 7, 5, 4)[level]
        path = _branch(
            start,
            ahead,
            length,
            steps,
            (0.05, 0.07, 0.05, 0.0)[level],
            (0.10, 0.17, 0.22, 0.28)[level],
            chance,
        )
        taper = np.linspace(1, (0.45, 0.3, 0.25, 0.2)[level], steps + 1)
        radius = thick * taper
        if level == 0:
            radius[:3] *= [1.9, 1.25, 1.05]  # roots spread
        if level < 3:
            wood.add(*tube(path, radius, (14, 8, 5)[level])[:2])
        if level >= 2:
            ends.append(path[1:])
        if level == 3:
            return
        for i in range((8, 6, 5)[level]):
            part = chance.uniform((0.42, 0.3, 0.2)[level], 1.0) if i else 1.0
            at = part * steps
            k = min(int(at), steps - 1)
            spot = path[k] + (path[k + 1] - path[k]) * (at - k)
            along = _unit(path[k + 1] - path[k])
            u, v = _frame(along)
            turn = i * GOLDEN + chance.uniform(-0.5, 0.5)
            open_ = chance.uniform(0.75, 1.15) if part < 1 else 0.25
            out = along * math.cos(open_) + (u * math.cos(turn) + v * math.sin(turn)) * math.sin(
                open_
            )
            out = _unit(out * np.array([1.15, 1.15, 0.8]) + np.array([0, 0, 0.12]))
            grow(
                spot,
                out,
                length * (wide, 0.58, 0.5)[level] * chance.uniform(0.75, 1.15),
                thick * taper[k] * 0.55,
                level + 1,
            )

    grow(
        np.zeros(3),
        np.array([chance.normal(0, 0.08), chance.normal(0, 0.08), 1.0]),
        tall * 0.62,
        tall * 0.036,
        0,
    )
    dots = np.concatenate(ends)
    which = chance.integers(clumps, size=many)
    out = _unit(chance.normal(size=(many, 3)))  # from the middle of its clump
    round_ = 0.082 * tall * chance.uniform(0.65, 1.3, clumps)[which] * chance.random(many) ** 0.35
    pick = dots[chance.integers(len(dots), size=clumps)][which]
    pick = pick + out * round_[:, None] * [1.0, 1.0, 0.72]
    middle = np.array([0, 0, dots[:, 2].mean() - 0.10 * tall])
    ahead = _unit(out * 0.9 + chance.normal(0, 0.5, (many, 3)) + np.array([0, 0, -0.25]))
    reach = np.linalg.norm((pick - middle) / (np.abs(dots - middle).max(0) + 1e-6), axis=1)
    shade = np.clip(0.05 + 0.60 * reach + 0.50 * out[:, 2], 0, 1)
    size = big * chance.uniform(0.7, 1.35, many)
    return _tree_of(
        name, wood, _leaves(pick, ahead, size, chance), bark, leaf, chance.random(many), shade
    )


def conifer(
    name: str, seed: int, bark, leaf, tall: float = 9.0, wide: float = 0.26, many: int = 230
):
    """A fir: tiers of hanging branches with sprays of needles."""
    chance = np.random.default_rng(seed)
    wood = Heap()
    trunk = _branch(np.zeros(3), np.array([0, 0, 1.0]), tall, 12, 0.1, 0.015, chance)
    wood.add(*tube(trunk, tall * 0.024 * np.linspace(1, 0.06, 13), 9)[:2])
    at, ahead, size, shade = [], [], [], []
    for i in range(many):
        part = 0.13 + 0.86 * (i / many) ** 0.92
        high = part * tall
        turn = i * GOLDEN + chance.normal(0, 0.25)
        length = tall * wide * (1.05 - part) ** 0.85 * chance.uniform(0.75, 1.15) + 0.12
        out = np.array([math.cos(turn), math.sin(turn), 0.32 - 0.55 * (1 - part)])
        path = _branch(
            np.array([*trunk[min(int(part * 12), 11)][:2], high]),
            _unit(out),
            length,
            6,
            -0.055,
            0.05,
            chance,
        )
        path[-2:, 2] += 0.05 * length  # tips look up again
        wood.add(*tube(path, 0.022 * length * np.linspace(1, 0.2, 7) + 0.004, 4)[:2])
        n = max(int(length * 34), 6)
        t = np.sort(chance.uniform(0.12, 1.0, n))
        k = np.minimum((t * 6).astype(int), 5)
        spot = path[k] + (path[k + 1] - path[k]) * (t * 6 - k)[:, None]
        along = _unit(path[k + 1] - path[k])
        side = _unit(np.cross(along, [0, 0, 1.0])) * np.where(np.arange(n) % 2, 1, -1)[:, None]
        way = _unit(
            along * 0.75 + side * 0.8 + np.array([0, 0, -0.28]) + chance.normal(0, 0.16, (n, 3))
        )
        at.append(spot)
        ahead.append(way)
        size.append((0.16 + 0.24 * length * (1.05 - t) ** 0.7) * chance.uniform(0.7, 1.2, n))
        shade.append(0.25 + 0.75 * t * chance.uniform(0.8, 1.1, n))
    at, ahead, size, shade = (np.concatenate(x) for x in (at, ahead, size, shade))
    leaves = _leaves(at, ahead, size, chance, fold=-0.25, slim=0.17)
    return _tree_of(name, wood, leaves, bark, leaf, chance.random(len(at)), np.clip(shade, 0, 1))


def dead(name: str, seed: int, bark, tall: float = 6.0):
    """A bare tree."""
    chance = np.random.default_rng(seed)
    wood = Heap()

    def grow(start: Array, ahead: Array, length: float, thick: float, level: int) -> None:
        path = _branch(start, ahead, length, 8, 0.03, 0.2, chance)
        radius = thick * np.linspace(1, 0.12, 9)
        if level == 0:
            radius[:2] *= [2.0, 1.25]
        wood.add(*tube(path, radius, 12 - 3 * level)[:2])
        if level < 3:
            for i in range((7, 5, 3)[level]):
                k = int(chance.integers(3, 8))
                along = _unit(path[k + 1] - path[k])
                u, v = _frame(along)
                turn = i * GOLDEN * 1.1
                out = _unit(along * 0.6 + (u * math.cos(turn) + v * math.sin(turn)) * 0.8)
                grow(path[k], out, length * chance.uniform(0.4, 0.65), radius[k] * 0.7, level + 1)

    grow(np.zeros(3), np.array([0.05, 0.02, 1.0]), tall * 0.7, tall * 0.04, 0)
    return wood.done(name, bark, show=False)


def tuft(
    name: str,
    seed: int,
    leaf,
    blades: int = 46,
    tall: float = 0.30,
    wide: float = 0.24,
    thick: float = 0.011,
):
    """Grass: blades that bend outwards."""
    chance = np.random.default_rng(seed)
    turn, away = chance.uniform(0, 2 * math.pi, blades), wide * np.sqrt(chance.random(blades))
    root = np.stack([np.cos(turn) * away, np.sin(turn) * away, np.zeros(blades)], 1)
    lean = turn + chance.normal(0, 0.9, blades)
    ahead = np.stack([np.cos(lean), np.sin(lean), np.zeros(blades)], 1)
    side = np.stack([-np.sin(lean), np.cos(lean), np.zeros(blades)], 1)
    high = tall * chance.uniform(0.5, 1.2, blades)[:, None]
    bend = chance.uniform(0.15, 0.8, blades)[:, None]
    rows = []
    for t, w in ((0, 1.0), (0.4, 0.95), (0.75, 0.6), (1.0, 0.0)):
        spot = (
            root
            + ahead * high * bend * t**2
            + np.array([0, 0, 1.0]) * high * (t - 0.25 * bend * t**2)
        )
        rows += [spot - side * thick * w, spot + side * thick * w]
    points = np.stack(rows, 1).reshape(-1, 3)
    shape = np.array([[0, 1, 3, 2], [2, 3, 5, 4], [4, 5, 7, 6]])
    faces = (shape[None] + 8 * np.arange(blades)[:, None, None]).reshape(-1, 4)
    shade = np.tile(np.repeat([0.12, 0.5, 0.85, 1.0], 2), blades)
    return mesh(
        name, points, faces, leaf, show=False, shade=shade, tone=np.repeat(chance.random(blades), 8)
    )


def fern(name: str, seed: int, leaf, fronds: int = 9, long: float = 0.75):
    chance = np.random.default_rng(seed)
    at, ahead, size = [], [], []
    for i in range(fronds):
        turn = i * GOLDEN + chance.normal(0, 0.2)
        out = np.array([math.cos(turn), math.sin(turn), 1.1])
        path = _branch(
            np.zeros(3), _unit(out), long * chance.uniform(0.7, 1.15), 8, -0.27, 0.03, chance
        )
        for t in np.linspace(0.12, 0.98, 22):
            k = min(int(t * 8), 7)
            spot = path[k] + (path[k + 1] - path[k]) * (t * 8 - k)
            along = _unit(path[k + 1] - path[k])
            side = _unit(np.cross(along, [0, 0, 1.0]))
            for s in (-1, 1):
                at.append(spot)
                ahead.append(_unit(along * 0.45 + side * s))
                size.append(0.26 * long * math.sin(math.pi * min(t * 0.85 + 0.12, 1.0)) + 0.015)
    n = len(at)
    points, faces = _leaves(
        np.array(at), np.array(ahead), np.array(size), chance, fold=0.1, slim=0.17
    )
    return mesh(
        name,
        points,
        faces,
        leaf,
        soft=False,
        show=False,
        tone=np.repeat(chance.random(n), 5),
        shade=np.full(5 * n, 0.8),
    )


def bush(name: str, seed: int, bark, leaf, many: int = 5200, big: float = 0.10):
    """A low round shrub of about half a unit in every direction."""
    chance = np.random.default_rng(seed)
    out = _unit(chance.normal(size=(many, 3)))
    out[:, 2] = np.abs(out[:, 2])
    lump = 0.62 + 0.45 * noise(*(out.T * 2.1), seed=seed)
    reach = lump * chance.uniform(0.55, 1.0, many) ** 0.4
    at = out * reach[:, None] * np.array([0.75, 0.75, 0.62])
    ahead = _unit(out + chance.normal(0, 0.55, (many, 3)))
    points, faces = _leaves(at, ahead, big * chance.uniform(0.6, 1.3, many), chance)
    return mesh(
        name,
        points,
        faces,
        leaf,
        soft=False,
        show=False,
        tone=np.repeat(chance.random(many), 5),
        shade=np.repeat(np.clip(reach * 1.25 - 0.1, 0, 1), 5),
    )


def flower(name: str, seed: int, leaf, petal, many: int = 7):
    """A few blossoms on stalks."""
    chance = np.random.default_rng(seed)
    stalks, heads = Heap(), Heap()
    for _ in range(many):
        root = np.array([*chance.normal(0, 0.13, 2), 0])
        path = _branch(
            root,
            _unit(np.array([*chance.normal(0, 0.25, 2), 1.0])),
            chance.uniform(0.18, 0.34),
            4,
            0.0,
            0.08,
            chance,
        )
        stalks.add(*tube(path, np.full(5, 0.006), 4)[:2], shade=0.5, tone=0.5)
        turn = np.arange(6) * math.pi / 3 + chance.uniform(0, 1)
        ahead = _unit(np.stack([np.cos(turn), np.sin(turn), np.full(6, 0.45)], 1))
        points, faces = _leaves(
            np.repeat(path[-1:], 6, 0), ahead, np.full(6, 0.062), chance, fold=0.2, slim=0.4
        )
        heads.add(points, faces, tone=chance.random())
    one = stalks.done(name + " stalks", leaf, show=False)
    two = heads.done(name + " heads", petal, show=False)
    for part in (one, two):
        bpy.context.scene.collection.objects.link(part)
    bpy.ops.object.select_all(action="DESELECT")
    one.select_set(True)
    two.select_set(True)
    bpy.context.view_layer.objects.active = one
    bpy.ops.object.join()
    bpy.context.scene.collection.objects.unlink(one)
    return one


def fallen(name: str, seed: int, leaf, many: int = 7):
    """A handful of leaves that lie on the ground, each a little curled."""
    chance = np.random.default_rng(seed)
    turn = chance.uniform(0, 2 * math.pi, many)
    lean = chance.uniform(-0.25, 0.25, (2, many))
    ahead = np.stack([np.cos(turn), np.sin(turn), lean[0]], 1)
    side = np.stack([-np.sin(turn), np.cos(turn), lean[1]], 1) * 0.36
    at = np.column_stack([chance.normal(0, 0.30, (many, 2)), np.full(many, 0.02)])
    size = chance.uniform(0.09, 0.15, many)[:, None]
    up = np.array([0, 0, 0.2])
    points = np.stack(
        [
            at,
            at + (ahead * 0.45 + side + up) * size,
            at + (ahead + up) * size,
            at + (ahead * 0.45 - side + up) * size,
            at + ahead * 0.5 * size,
        ],
        1,
    ).reshape(-1, 3)
    shape = np.array([[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])
    faces = (shape[None] + 5 * np.arange(many)[:, None, None]).reshape(-1, 3)
    tone = np.repeat(chance.random(many), 5)
    return mesh(name, points, faces, leaf, soft=False, show=False, tone=tone, shade=1.0 + 0 * tone)


def mushroom(name: str, seed: int, light):
    """A stalk, and a round cap that shines at its rim. `light` is the paint of the cap."""
    chance = np.random.default_rng(seed)
    pale = paint("plain", one=(0.42, 0.38, 0.30), two=(0.30, 0.26, 0.20))
    angle = np.arange(9) * 2 * math.pi / 9
    ring = np.stack([np.cos(angle), np.sin(angle), np.zeros(9)], 1)
    both = Heap()
    for rows, mark in (
        (((0.030, 0.0), (0.020, 0.10), (0.018, 0.17)), 0),
        (
            ((0.020, 0.145), (0.086, 0.135), (0.088, 0.155), (0.076, 0.200), (0.050, 0.238),
             (0.022, 0.256), (0.002, 0.260)),
            1,
        ),
    ):  # fmt: skip
        points = np.concatenate([r * ring + [0.12 * z, 0, z] for r, z in rows])
        both.add(
            points + chance.normal(0, 0.002, points.shape),
            squares(len(rows), 9, ring=True),
            mark=float(mark),
            edge=np.repeat([smooth(0.260, 0.150, z) for _, z in rows], 9),
        )
    made = both.done(name, light, show=False)
    made.data.materials.append(pale)
    low = made.data.attributes["mark"].data
    for face in made.data.polygons:
        face.material_index = int(low[face.vertices[0]].value < 0.5)
    return made
