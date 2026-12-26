"""Clothes and armour, laid onto a body of body.py. Everything is measured on that body.

A field says for each point how far inside of a piece of clothing it is, in units, below 0 outside.
"""

import math
from collections.abc import Callable, Sequence

import bpy
import numpy as np
from body import NAMES, Body
from forge import mesh, noise, smooth, squares, tube
from mathutils.kdtree import KDTree

Array = np.ndarray
Field = Callable[[Array], Array]
UP, LEFT, AHEAD = np.array([0.0, 1, 0]), np.array([1.0, 0, 0]), np.array([0.0, 0, 1])
# The corners of a face seen from behind. Beginning at the same one, both are cut along the same
# diagonal; otherwise the back of a bent face comes through its front.
BACK = [0, 3, 2, 1]


def unit(v: Array) -> Array:
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)


def normals(points: Array, faces: Sequence[Array]) -> Array:
    total = np.zeros_like(points)
    for f in faces:
        a, b, c = (points[f[:, i]] for i in range(3))
        flat = np.cross(b - a, c - a)
        for i in range(f.shape[1]):
            np.add.at(total, f[:, i], flat)
    return unit(total)


def unrolled(net: Array, ring: bool = False) -> Array:
    """Where the corners of the faces of a net (rows, columns, 3) lie when it is rolled out flat."""
    rows = len(net)
    closed = np.concatenate([net, net[:, :1]], 1) if ring else net
    wide = np.linalg.norm(np.diff(closed, axis=1), axis=2).mean(0)
    high = np.linalg.norm(np.diff(net, axis=0), axis=2).mean(1)
    u, v = np.append(0, np.cumsum(wide)), np.append(0, np.cumsum(high))
    j, i = np.meshgrid(np.arange(len(wide)), np.arange(rows - 1))
    i, j = i.ravel(), j.ravel()
    corners = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
    return np.stack([np.stack([u[b], v[a]], 1) for a, b in corners], 1)


def thinned(points: Array, faces: Array, share: float) -> tuple[Array, Array]:
    """The same shape with fewer faces, all triangles."""
    used, faces = np.unique(faces, return_inverse=True)
    thing = mesh("thin", points[used], faces.reshape(-1, faces.shape[-1] if faces.ndim > 1 else 4))
    thing.modifiers.new("thin", "DECIMATE").ratio = share
    made = thing.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    made.calc_loop_triangles()
    spots = np.array([v.co for v in made.vertices])
    corners = np.array([t.vertices for t in made.loop_triangles])
    bpy.data.objects.remove(thing)
    return spots, corners


def borders(faces: Array) -> list[list[int]]:
    """The edges that only one face has, joined to loops."""
    seen = {}
    for face in faces:
        for a, b in zip(face, np.roll(face, -1), strict=True):
            seen[int(a), int(b)] = True
    after = {a: b for a, b in seen if (b, a) not in seen}
    loops = []
    while after:
        start = next(iter(after))
        loop = [start]
        while (at := after.pop(loop[-1], None)) is not None and at != start:
            loop.append(at)
        loops.append(loop)
    return loops


class Outfit:
    def __init__(self, body: Body) -> None:
        self.body = body
        self.joint = dict(zip(NAMES, body.joints, strict=True))
        self.parts: list[dict] = []
        self.pairs = 0  # faces that share their place in the picture with their back
        suit = body.group("helper-tights")
        whole = body.group("body")
        bare = body.weights[:, [NAMES.index(n) for n in ("head", "neck", "hand.l", "hand.r")]]
        self.bare = whole[(bare.sum(1)[whole] > 0.5).all(1)]
        self.cloud = np.unique(np.concatenate([suit.ravel(), self.bare.ravel()]))
        self.tree = KDTree(len(self.cloud))
        for i, p in enumerate(body.points[self.cloud]):
            self.tree.insert(p, i)
        self.tree.balance()
        middle = body.points[suit].mean(1)
        self.dense = np.concatenate([body.points[self.cloud], middle])
        lead = np.concatenate([body.weights[self.cloud], body.weights[suit].mean(1)])
        self.leader = np.array(NAMES)[lead.argmax(1)]

    # ------------------------------------------------------------------------------------ parts

    def follow(self, points: Array, many: int = 6) -> Array:
        """The weights of cloth: those of the skin below it."""
        table = np.zeros((len(points), len(NAMES)))
        for i, p in enumerate(points):
            for _, index, far in self.tree.find_n(p, many):
                table[i] += self.body.weights[self.cloud[index]] / (far + 0.01) ** 2
        return table / table.sum(1, keepdims=True)

    def add(
        self,
        paint: str,
        points: Array,
        faces: Array | Sequence[Array],
        bone: str | Array | None = None,
        swing: Array | float = 0.0,
        uv: Array | None = None,
        pair: Array | None = None,
        fine: float = 1.0,
        **fields: Array | float,
    ) -> None:
        """A finished part. `bone` moves all of it, or it follows the skin below it.

        `uv` is where the corners of each face lie when it is rolled out, `fine` how much more of
        the picture it gets than its size asks for.
        """
        faces = [faces] if isinstance(faces, np.ndarray) else list(faces)
        if isinstance(bone, str):
            weights = np.zeros((len(points), len(NAMES)))
            weights[:, NAMES.index(bone)] = 1.0
        else:
            weights = self.follow(points) if bone is None else bone
        self.parts.append(
            {
                "paint": paint,
                "points": points,
                "faces": faces,
                "weights": weights,
                "swing": np.broadcast_to(swing, len(points)),
                "uv": uv,
                "pair": pair,
                "fine": fine,
                "fields": {
                    k: v if np.ndim(v) else np.full(len(points), v) for k, v in fields.items()
                },
            }
        )

    # ----------------------------------------------------------------------------------- fields

    def share(self, *bones: str, size: float = 0.12) -> Field:
        """Inside where these bones lead. About as far as a distance, near its border."""
        columns = [NAMES.index(b) for b in bones]
        table = {tuple(p): w for p, w in zip(self.body.points, self.body.weights, strict=True)}
        return lambda p: size * (np.array([table[tuple(q)][columns].sum() for q in p]) - 0.5)

    # ----------------------------------------------------------------------------------- shapes

    def shell(
        self,
        paint: str,
        field: Field,
        lift: float | Field = 0.015,
        thick: float = 0.01,
        soften: int = 0,
        trim: str | None = None,
        wire: float = 0.006,
        source: Array | None = None,
        bone: str | None = None,
        thin: float = 1.0,
        **fields: float,
    ) -> None:
        """A piece of the body's own surface, lifted: shirts, trousers, breastplates.

        Its border runs exactly where `field` is 0. `trim` is the paint of a wire along it.
        """
        every = self.body.group("helper-tights") if source is None else source
        used, faces = np.unique(every, return_inverse=True)
        faces = faces.reshape(every.shape)
        points = self.body.points[used].copy()
        out = normals(points, [faces])
        inside = field(points)
        faces = faces[(inside[faces] > 0).any(1)]
        best = np.full(len(points), -1)
        for k in range(faces.shape[1]):
            for a, b in ((faces[:, k], faces[:, k - 1]), (faces[:, k - 1], faces[:, k])):
                for i, j in zip(a, b, strict=True):
                    if inside[i] <= 0 < inside[j] and (best[i] < 0 or inside[j] > inside[best[i]]):
                        best[i] = j
        for i in np.flatnonzero(best >= 0):
            j = best[i]
            points[i] = points[j] + (points[i] - points[j]) * inside[j] / (inside[j] - inside[i])
        weights = self.body.weights[used] if bone is None else bone
        kept, faces = np.unique(faces, return_inverse=True)
        faces = faces.reshape(-1, every.shape[1])
        points, out, inside = points[kept], out[kept], np.clip(inside[kept], 0, None)
        weights = weights[kept] if isinstance(weights, np.ndarray) else weights
        points = (
            points
            + out * np.broadcast_to(lift(points) if callable(lift) else lift, len(points))[:, None]
        )
        loops = [loop for loop in borders(faces) if len(loop) > 5]
        fixed = np.zeros(len(points), bool)
        fixed[[i for loop in loops for i in loop]] = True
        links = np.concatenate([faces[:, [k, k - 1]] for k in range(faces.shape[1])])
        links = np.concatenate([links, links[:, ::-1]])
        many = np.bincount(links[:, 0], minlength=len(points))[:, None]
        for _ in range(soften):
            total = np.zeros_like(points)
            np.add.at(total, links[:, 0], points[links[:, 1]])
            points = np.where(fixed[:, None], points, total / np.maximum(many, 1))
        fields = {"edge": inside, "cell": points.copy(), **fields}
        if thin < 1:
            spots, corners = thinned(points, faces, thin)
            tree = KDTree(len(points))
            for i, p in enumerate(points):
                tree.insert(p, i)
            tree.balance()
            near = np.array([tree.find(p)[1] for p in spots])
            hold = weights[near] if isinstance(weights, np.ndarray) else weights
            self.add(
                paint,
                spots,
                corners,
                hold,
                **{k: v[near] if np.ndim(v) else v for k, v in fields.items()},
            )
        else:
            self.add(paint, points, faces, weights, **fields)
        for loop in loops:
            line = points[loop]
            rim = np.concatenate([line, line - out[loop] * thick])
            index = np.arange(len(loop))
            after = np.roll(index, -1)
            band = np.stack([index, index + len(loop), after + len(loop), after], 1)
            hold = np.tile(weights[loop], (2, 1)) if isinstance(weights, np.ndarray) else weights
            flat = unrolled(rim.reshape(2, -1, 3), ring=True)[:, [0, 3, 2, 1]]
            self.add(
                paint, rim, band, hold, uv=flat, fine=0.6, **{**fields, "edge": 0.0, "cell": rim}
            )
            if trim:
                self.wire(trim, line, wire, closed=True, bone=bone)

    def wire(
        self, paint: str, line: Array, radius: float, closed=False, bone=None, sides=4, **fields
    ):
        """A round border or cord along a line."""
        if closed:
            for _ in range(2):  # corners of the net below would show
                line = 0.5 * line + 0.25 * (np.roll(line, 1, 0) + np.roll(line, -1, 0))
            if len(line) > 14:
                line = line[::2]
            line = np.concatenate([line, line[:2]])
        points, faces, way = tube(line, np.broadcast_to(radius, len(line)), sides)
        flat = unrolled(points.reshape(len(line), sides, 3), ring=True)
        self.add(
            paint,
            points,
            faces,
            bone,
            uv=flat,
            fine=0.6,
            cell=np.stack([way, way * 0, way * 0], 1),
            **fields,
        )

    def hull(self, middle: Array, axis: Array, angles: Array, who: Sequence[str], room=0.03):
        """How far the body reaches from an axis, in each direction. 0 is ahead."""
        axis = unit(np.asarray(axis, dtype=float))
        front = unit(AHEAD - axis * (AHEAD @ axis))
        side = np.cross(axis, front)
        away = self.dense[np.isin(self.leader, who)] - middle
        near = away[np.abs(away @ axis) < room]
        turns = np.linspace(0, 2 * math.pi, 48, endpoint=False)
        reach = np.outer(near @ front, np.cos(turns)) + np.outer(near @ side, np.sin(turns))
        reach = reach.max(0)
        apart = np.cos(angles[:, None] - turns[None])
        return np.where(apart > 0.2, reach / np.maximum(apart, 0.2), np.inf).min(1), front, side

    def cuff(
        self,
        paint: str,
        start: Array,
        end: Array,
        who: Sequence[str],
        outline: Sequence[tuple[float, float]],
        sides: int = 16,
        span: tuple[float, float] = (0, 2 * math.pi),
        bone: str | Array | None = None,
        axis: Array | None = None,
        ripple: Field | None = None,
        **fields,
    ) -> Array:
        """Something around a limb or the trunk, between two points of its axis.

        `outline` says how far it stands off (second) at which part of the way (first).
        """
        start, end = np.asarray(start, dtype=float), np.asarray(end, dtype=float)
        whole = abs(span[1] - span[0]) > 6.28
        angles = np.linspace(*span, sides, endpoint=not whole)
        axis = end - start if axis is None else axis
        rings, cells = [], []
        for part, lift in outline:
            middle = start + (end - start) * part
            radius, front, side = self.hull(middle, axis, angles, who)
            radius = radius + lift
            if ripple is not None:
                radius = radius + ripple(np.stack([np.full(sides, part), angles], 1))
            away = np.cos(angles)[:, None] * front + np.sin(angles)[:, None] * side
            rings.append(middle + away * radius[:, None])
            cells.append(np.stack([np.full(sides, part), angles, np.full(sides, lift)], 1))
        points = np.concatenate(rings)
        self.add(
            paint,
            points,
            squares(len(rings), sides, ring=whole),
            bone,
            uv=unrolled(np.array(rings), ring=whole),
            **{"cell": np.concatenate(cells), **fields},
        )
        return np.array(rings)

    def sheet(self, paint: str, net: Array, bone=None, swing=0.0, back=0.004, fine=1.0, **fields):
        """A net of points (rows, columns, 3) as cloth with two sides."""
        rows, columns = net.shape[:2]
        points, faces = net.reshape(-1, 3), squares(rows, columns)
        out = normals(points, [faces])
        way, across = np.meshgrid(
            np.linspace(0, 1, rows), np.linspace(-1, 1, columns), indexing="ij"
        )
        cell = np.stack([way.ravel(), across.ravel(), 0 * way.ravel()], 1)
        both = np.concatenate([points, points - out * back])
        double = np.concatenate([faces, faces[:, BACK] + len(points)])
        if bone is None:
            bone = self.follow(points)
        if isinstance(bone, np.ndarray):
            bone = np.tile(bone, (2, 1))
        swing = np.tile(np.broadcast_to(swing, (rows, columns)).ravel(), 2)
        fields = {
            k: np.tile(np.broadcast_to(v, (rows, columns)).ravel(), 2) for k, v in fields.items()
        }
        pair = np.arange(len(faces)) + self.pairs + 1
        self.pairs += len(faces)
        flat = unrolled(net)
        self.add(
            paint, both, double, bone, swing, np.concatenate([flat, flat[:, BACK]]),
            np.concatenate([pair, -pair]), fine, **{"cell": np.tile(cell, (2, 1)), **fields},
        )  # fmt: skip

    def feather(
        self,
        paint: str,
        root: Array,
        way: Array,
        out: Array,
        length: float,
        width: float,
        bend: float = 0.15,
        bone=None,
        swing: tuple[float, float] = (0.0, 0.0),
        rows: int = 5,
        tone: float = 0.5,
    ):
        """One feather that begins at `root`, points along `way` and shows its face to `out`."""
        way, side = unit(way), unit(np.cross(way, out))
        out = np.cross(side, way)
        t = np.linspace(0, 1, rows)
        wide = width * np.clip(np.sin(math.pi * np.clip(t * 0.93 + 0.05, 0, 1) ** 0.62), 0.05, 1)
        line = root + np.outer(t * length, way) - np.outer(bend * length * t**2, out)
        net = np.stack(
            [line + side * wide[:, None] * s + out * (0.12 * width * (s == 0)) for s in (-1, 0, 1)],
            1,
        )
        free = swing[0] + (swing[1] - swing[0]) * t[:, None] * np.ones(3)
        self.sheet(paint, net, bone, free, back=0.002, tone=tone)

    def box(
        self,
        paint: str,
        middle: Array,
        half: Array,
        turn: Array | None = None,
        bone=None,
        cut=0.25,
        **f,
    ):
        """A small box with cut edges: pouches, buckles."""
        from forge import BEVELLED, _bevelled_faces

        half = np.asarray(half, dtype=float)
        inner = np.ones((24, 3))
        inner[np.arange(24), [c[3] for c in BEVELLED]] = 0
        local = np.array([c[:3] for c in BEVELLED]) * (half - cut * half.min() * inner)
        points = local @ (np.eye(3) if turn is None else turn).T + middle
        self.add(
            paint, points, _bevelled_faces(), bone,
            **{"cell": local, "span": np.tile(half, (24, 1)), "edge": 0.03, **f},
        )  # fmt: skip

    def bend(self, line: Sequence[Sequence[float]], many: int) -> Array:
        """A smooth line through a few points."""
        line = np.array(line, dtype=float)
        t = np.linspace(0, len(line) - 1, many)
        i = np.clip(t.astype(int), 0, len(line) - 2)
        f = (t - i)[:, None]
        far = np.concatenate([[2 * line[0] - line[1]], line, [2 * line[-1] - line[-2]]])
        a, b, c, d = far[i], far[i + 1], far[i + 2], far[i + 3]
        return 0.5 * (
            2 * b
            + (c - a) * f
            + (2 * a - 5 * b + 4 * c - d) * f**2
            + (3 * b - a - 3 * c + d) * f**3
        )


def folds(p: Array, size: float = 9.0, deep: float = 0.008, seed: int = 0) -> Array:
    """Creases of cloth that hangs: longer than wide."""
    return deep * (
        1 - 2 * np.abs(noise(p[:, 0] * size, p[:, 1] * size * 0.45, p[:, 2] * size, seed=seed))
    )


__all__ = [
    "AHEAD",
    "LEFT",
    "UP",
    "Outfit",
    "folds",
    "normals",
    "smooth",
    "thinned",
    "unit",
    "unrolled",
]
