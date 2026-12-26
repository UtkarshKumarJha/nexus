"""Models the parts that belong to NEXUS alone, and writes parts.npz:

blender --background --factory-startup --python parts.py -- PACKS

characters.py puts them on the characters. It needs only parts.npz, so Blender is needed only to
change a shape. PACKS is the folder with the original characters, for places on their clothes.

Everything here is in the coordinates of the models: y is up, z is where the character looks, and
its left hand is at plus x.
"""

import math
import runpy
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).parent
BUILD = runpy.run_path(str(HERE / "characters.py"))
# name: a colour, and the share of team colour that covers it. Each character has a picture with
# fields of colour. A part uses the spot there that comes closest to what is asked for.
PAINT = {
    "light": (250, 250, 250, 1.0),
    "cloth": (200, 200, 200, 1.0),
    "deep": (140, 140, 140, 1.0),
    "cream": (252, 244, 232, 0.0),
    "gold": (250, 196, 50, 0.0),
    "amber": (255, 150, 30, 0.0),
    "black": (12, 14, 16, 0.0),
    "leather": (120, 104, 90, 0.0),
    "bone": (225, 200, 170, 0.0),
    "steel": (165, 178, 184, 0.0),
    "iron": (88, 96, 100, 0.0),
    "leaf": (120, 200, 90, 0.0),
    "moss": (60, 160, 120, 0.0),
}
NAMES = list(PAINT)
FEATHER = (0.0, 0.34), (0.2, 0.78), (0.45, 1.0), (0.68, 0.93), (0.86, 0.62), (1.0, 0.0)
LEAF = (0.0, 0.2), (0.42, 1.0), (1.0, 0.0)  # fewer triangles, for where there are many of them


class Kit:
    """Collects the parts of one character."""

    def __init__(self, packs: Path, who: str) -> None:
        self.found: list[dict[str, np.ndarray]] = []
        pack, name = BUILD["CHARACTERS"][who][:2]
        self.model = BUILD["Model"](packs / pack / "Characters/gltf" / f"{name}.glb")
        self.spots = self._spots()

    def _spots(self) -> dict[str, tuple[float, float]]:
        """Where in the picture of this character each paint is."""
        view = self.model.json["images"][0]["bufferView"]
        with tempfile.NamedTemporaryFile(suffix=".png") as file:
            file.write(self.model.view(view))
            file.flush()
            picture = bpy.data.images.load(file.name)
            wide, high = picture.size
            pixels = np.array(picture.pixels[:]).reshape(high, wide, -1)[4::8, 4::8, :3] * 255
        spots = {}
        for name, (*color, _) in PAINT.items():
            row, column = divmod(int(((pixels - color) ** 2).sum(2).argmin()), pixels.shape[1])
            spots[name] = (column * 8 + 4.5) / wide, 1 - (row * 8 + 4.5) / high
        return spots

    def surface(self, part: str) -> tuple[BVHTree, np.ndarray]:
        """The shape of a piece of clothing, to put things on, and its points."""
        nodes = self.model.json["nodes"]
        parent = {c: i for i, node in enumerate(nodes) for c in node.get("children", ())}
        index = next(i for i, node in enumerate(nodes) if node.get("name") == part)
        points, faces = [], []
        for piece in self.model.json["meshes"][nodes[index]["mesh"]]["primitives"]:
            place = self.model.read(piece["attributes"]["POSITION"]).astype(float)
            if "skin" not in nodes[index]:
                i, whole = index, np.eye(4)
                while i is not None:
                    whole = BUILD["matrix"](nodes[i]) @ whole
                    i = parent.get(i)
                place = place @ whole[:3, :3].T + whole[:3, 3]
            corners = self.model.read(piece["indices"]).reshape(-1, 3).astype(int)
            faces += (corners + len(points)).tolist()
            points += place.tolist()
        return BVHTree.FromPolygons(points, faces), np.array(points)

    def add(
        self,
        bone: str,
        points: list[Vector],
        faces: list[tuple[int, ...]],
        paint: list[str],
        thick: float = 0.0,
        round_by: float = 0.0,
    ) -> None:
        """A shape made of flat faces, each with its own paint, that moves with one bone."""
        mesh = bpy.data.meshes.new("part")
        mesh.from_pydata([tuple(p) for p in points], [], faces)
        for name in NAMES:
            mesh.materials.append(bpy.data.materials.get(name) or bpy.data.materials.new(name))
        for face, name in zip(mesh.polygons, paint, strict=True):
            face.material_index = NAMES.index(name)
        thing = bpy.data.objects.new("part", mesh)
        bpy.context.scene.collection.objects.link(thing)
        if thick:
            solid = thing.modifiers.new("solid", "SOLIDIFY")
            solid.thickness, solid.offset = thick, 0.0
        if round_by:
            bevel = thing.modifiers.new("bevel", "BEVEL")
            bevel.width, bevel.segments, bevel.limit_method = round_by, 1, "ANGLE"
        made = thing.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        edit = bmesh.new()
        edit.from_mesh(made)
        bmesh.ops.triangulate(edit, faces=edit.faces)
        if not thick:
            bmesh.ops.recalc_face_normals(edit, faces=edit.faces)
        self._take(bone, edit)
        edit.free()
        bpy.data.objects.remove(thing)

    def _take(self, bone: str, edit: bmesh.types.BMesh) -> None:
        """Corners are shared where the surface is smooth and the paint is the same."""
        known: dict[tuple, int] = {}
        rows, corners = [], []
        for face in edit.faces:
            name = NAMES[face.material_index]
            u, v = self.spots[name]
            for corner in face.verts:
                near = [
                    f.normal * f.calc_area()
                    for f in corner.link_faces
                    if f.normal @ face.normal > 0.7
                ]
                normal = sum(near, Vector()).normalized()
                key = (corner.index, *(round(c, 3) for c in normal), face.material_index)
                if key not in known:
                    known[key] = len(rows)
                    rows.append([*corner.co, *normal, u, v, 1.0 - PAINT[name][3]])
                corners.append(known[key])
        self.found.append(
            {
                "rows": np.array(rows, np.float32),
                "faces": np.array(corners, np.uint32),
                "bone": np.array(bone),
            }
        )


def frame(along: Vector, up: Vector) -> tuple[Vector, Vector, Vector]:
    along = along.normalized()
    side = along.cross(up).normalized()
    return along, side, side.cross(along).normalized()


def feather(
    kit: Kit,
    bone: str,
    root: Vector,
    along: Vector,
    up: Vector,
    size: tuple[float, float],
    paint: tuple[str, str, str],
    curl: float = 0.0,
    rows: tuple[tuple[float, float], ...] = FEATHER,
) -> None:
    """A leaf with a ridge. `paint` is for its root, its middle and its tip. `curl` bends it down.
    `rows` say how far along it is how wide."""
    along, side, up = frame(along, up)
    length, width = size
    points, faces, colors = [], [], []
    for t, wide in rows:
        middle = root + along * length * t - up * curl * length * t * t
        half = side * width * 0.5 * wide
        points += [middle - half, middle + up * width * 0.17 * wide, middle + half]
    for i in range(len(rows) - 1):
        name = paint[0] if rows[i][0] < 0.4 else paint[1] if rows[i][0] < 0.6 else paint[2]
        for k in range(2):
            a = 3 * i + k
            faces.append((a, a + 1, a + 4, a + 3))
            colors.append(name)
    kit.add(bone, points, faces, colors, thick=0.028)


def rings(
    kit: Kit,
    bone: str,
    path: list[tuple[Vector, float, float]],
    up: Vector,
    paint: Callable[[int, int], str],
    sides: int = 8,
    round_by: float = 0.0,
) -> None:
    """A closed tube through circles, each with a middle, half a width and half a height."""
    points, faces, colors = [], [], []
    for i, (middle, wide, high) in enumerate(path):
        before, after = path[max(i - 1, 0)][0], path[min(i + 1, len(path) - 1)][0]
        _, side, over = frame(after - before, up)
        for k in range(sides):
            turn = (k + 0.5) * math.tau / sides
            points.append(middle + side * wide * math.cos(turn) + over * high * math.sin(turn))
    for i in range(len(path) - 1):
        for k in range(sides):
            a, b = i * sides + k, i * sides + (k + 1) % sides
            faces.append((a, b, b + sides, a + sides))
            colors.append(paint(i, k))
    faces += [tuple(range(sides))[::-1], tuple(range((len(path) - 1) * sides, len(path) * sides))]
    colors += [paint(0, 0), paint(len(path) - 2, 0)]
    kit.add(bone, points, faces, colors, round_by=round_by)


def disc(
    kit: Kit, bone: str, at: Vector, out: Vector, radius: float, high: float, name: str
) -> None:
    out = out.normalized()
    path = [
        (at - out * 0.05, radius, radius),
        (at + out * high, radius, radius),
        (at + out * (high + 0.02), radius * 0.72, radius * 0.72),
    ]
    rings(kit, bone, path, Vector((0.1, 1, 0.1)), lambda _i, _k: name, sides=12)


def block(
    kit: Kit,
    bone: str,
    middle: Vector,
    axes: tuple[Vector, Vector, Vector],
    size: tuple[float, float, float],
    name: str,
    round_by: float = 0.0,
) -> None:
    """A box. `axes` point to its right, up and out, `size` is its whole size along them."""
    points = [
        middle + axes[0] * size[0] * x + axes[1] * size[1] * y + axes[2] * size[2] * z
        for x in (-0.5, 0.5)
        for y in (-0.5, 0.5)
        for z in (-0.5, 0.5)
    ]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    kit.add(bone, points, faces, [name] * 6, round_by=round_by)


def tower(
    kit: Kit, bone: str, at: Vector, right: Vector, up: Vector, size: float, name: str
) -> None:
    """The sign of Bastion: a tower with three battlements, flat on a surface."""
    out = right.cross(up).normalized()
    axes = right.normalized(), up.normalized(), out
    for x, y, wide, high in (
        (0.0, -0.40, 0.86, 0.16),
        (-0.19, -0.10, 0.20, 0.46),
        (0.19, -0.10, 0.20, 0.46),
        (0.0, 0.05, 0.58, 0.20),
        (0.0, 0.20, 0.82, 0.14),
        (-0.31, 0.35, 0.20, 0.20),
        (0.0, 0.35, 0.20, 0.20),
        (0.31, 0.35, 0.20, 0.20),
    ):
        block(
            kit,
            bone,
            at + (axes[0] * x + axes[1] * y) * size,
            axes,
            (wide * size, high * size, 0.05),
            name,
        )


def crystal(
    kit: Kit,
    bone: str,
    root: Vector,
    along: Vector,
    size: tuple[float, float],
    paint: tuple[str, str],
) -> None:
    along = along.normalized()
    length, wide = size
    path = [
        (root, wide * 0.7, wide * 0.7),
        (root + along * length * 0.6, wide, wide),
        (root + along * length, 0.01, 0.01),
    ]
    rings(kit, bone, path, Vector((0.2, 0.1, 1)), lambda i, k: paint[(i + k) % 2], sides=6)


def cloak(kit: Kit, part: str, paint: list[tuple[str, str, str]]) -> None:
    """Four rows of feathers or leaves over a cape, from the lowest to the highest."""
    cape, _ = kit.surface(part)
    for row, (y, many, length) in enumerate(
        ((0.36, 5, 0.36), (0.57, 4, 0.36), (0.78, 5, 0.35), (0.99, 4, 0.34))
    ):
        hits = [
            x
            for x in np.linspace(-0.5, 0.5, 81)
            if cape.ray_cast(Vector((x, y, -1.5)), Vector((0, 0, 1)))[0]
        ]
        for x in np.linspace(min(hits) + 0.06, max(hits) - 0.06, many):
            spot = cape.ray_cast(Vector((x, y, -1.5)), Vector((0, 0, 1)))[0]
            out = Vector((0.5 * x, 0.10, -1.0))
            lift = 0.02 + 0.016 * row
            feather(
                kit,
                "chest",
                spot + out * lift,
                Vector((0.32 * x, -1.0, -0.13)),
                out,
                (length, 0.29),
                paint[row],
                0.04,
            )


def seen_from(
    shape: BVHTree, middle: Vector
) -> Callable[[float, float, float], tuple[Vector, Vector]]:
    """Finds the spot of a shape in some direction from its middle, and which way is out."""

    def spot(x: float, y: float, z: float) -> tuple[Vector, Vector]:
        way = Vector((x, y, z)).normalized()
        at, normal, _, _ = shape.ray_cast(middle + way * 2.0, -way)
        return at, normal if normal @ way > 0 else -normal

    return spot


def kestrel(kit: Kit) -> None:
    """A falcon: the hood has its beak, eyes and crest, and the cape is made of feathers."""
    on_hood = seen_from(kit.surface("Rogue_Head_Hooded")[0], Vector((0, 1.75, 0)))
    # The beak grows out of the hood and hooks down over the forehead.
    beak = []
    for i in range(6):
        t = i / 5
        middle = Vector((0, 2.00 + 0.02 * t - 0.27 * t**2.4, 0.42 + 0.35 * t))
        beak.append((middle, 0.19 * (1 - t) ** 0.7 + 0.008, 0.12 * (1 - t) ** 0.55 + 0.008))
    rings(
        kit,
        "head",
        beak,
        Vector((0, 1, 0)),
        lambda i, k: "amber" if k in (4, 5, 6, 7) or i == 4 else "gold",
    )
    for side in (-1, 1):
        eye, out = on_hood(0.52 * side, 0.36, 0.62)
        disc(kit, "head", eye, out, 0.125, 0.012, "black")
        disc(kit, "head", eye + out * 0.02, out, 0.092, 0.012, "gold")
        disc(
            kit,
            "head",
            eye + out * 0.04 + Vector((-0.012 * side, 0, 0.012)),
            out,
            0.048,
            0.012,
            "black",
        )
        # A brow that cuts into the eye, and the dark stripe below it that every kestrel has.
        brow, up = on_hood(0.27 * side, 0.43, 0.74)
        feather(
            kit,
            "head",
            brow + up * 0.055,
            Vector((0.74 * side, 0.30, -0.56)),
            up,
            (0.52, 0.17),
            ("light", "light", "cream"),
            0.16,
        )
        cheek, up = on_hood(0.60 * side, 0.20, 0.62)
        feather(
            kit,
            "head",
            cheek + up * 0.012,
            Vector((0.10 * side, -1.0, -0.16)),
            up,
            (0.40, 0.15),
            ("deep", "deep", "deep"),
            0.05,
        )
    # The crest: long in the middle, shorter to the sides, so it shows from every direction.
    for x, z, size, out in (
        (0.0, 0.08, 0.80, 0.0),
        (0.10, -0.04, 0.68, 0.26),
        (-0.10, -0.04, 0.68, -0.26),
        (0.20, -0.18, 0.54, 0.55),
        (-0.20, -0.18, 0.54, -0.55),
    ):
        root, up = on_hood(x, 0.5, z)
        feather(
            kit,
            "head",
            root - up * 0.05,
            Vector((out, 0.40, -0.92)),
            Vector((0, 0.9, 0.4)),
            (size, 0.26),
            ("cloth", "light", "cream"),
            0.22,
        )

    # The lowest row is barred like the tail of a kestrel.
    cloak(kit, "Rogue_Cape", [("cloth", "deep", "cream"), *[("deep", "cloth", "light")] * 3])
    for side, arm in ((1, "upperarm.l"), (-1, "upperarm.r")):
        # A plate on the shoulder with a golden edge, and two feathers below it.
        for i, (reach, name) in enumerate(((0.30, "light"), (0.24, "cloth"))):
            for z in (-0.08, 0.08):
                feather(
                    kit,
                    arm,
                    Vector((side * 0.30, 1.225 + 0.012 * i, z * (1 - 0.3 * i))),
                    Vector((side, -0.10, z * 2.2)),
                    Vector((0, 1, 0)),
                    (reach, 0.17),
                    ("deep", name, "cream" if i == 0 else name),
                    0.16,
                )
        dome = [
            (Vector((side * x, 1.135, 0)), w, h)
            for x, w, h in (
                (0.13, 0.10, 0.10),
                (0.19, 0.17, 0.15),
                (0.29, 0.185, 0.165),
                (0.37, 0.15, 0.13),
                (0.40, 0.08, 0.07),
            )
        ]
        rings(
            kit,
            arm,
            dome,
            Vector((0, 1, 0)),
            lambda i, _k: "gold" if i in (0, 3) else "leather",
            sides=10,
        )

    # A quiver across the back.
    low, high = Vector((0.27, 0.44, -0.50)), Vector((-0.23, 0.96, -0.55))
    along = high - low
    tube = [
        (low - along * 0.04, 0.05, 0.05),
        (low, 0.085, 0.085),
        (low + along * 0.12, 0.09, 0.09),
        (low + along * 0.86, 0.105, 0.105),
        (high, 0.12, 0.12),
        (high + along * 0.01, 0.075, 0.075),
    ]
    rings(
        kit,
        "chest",
        tube,
        Vector((0, 0, -1)),
        lambda i, _k: "gold" if i in (0, 1, 3, 4) else "leather",
        sides=8,
    )
    way, side, up = frame(along, Vector((0, 0, -1)))
    for a, b, more in ((-0.04, 0.03, 0.05), (0.045, 0.02, 0.0), (0.0, -0.045, 0.03)):
        root = high + side * a + up * b + way * more
        rings(
            kit,
            "chest",
            [(root - way * 0.06, 0.012, 0.012), (root + way * 0.17, 0.012, 0.012)],
            up,
            lambda _i, _k: "bone",
            sides=5,
        )
        for out in (up, side + up * 0.2):
            feather(
                kit, "chest", root + way * 0.03, way, out, (0.17, 0.11), ("light", "light", "cream")
            )


def bastion(kit: Kit) -> None:
    """A walking castle: battlements on the helmet and the shoulders, and a tower as its sign."""
    on_helmet = seen_from(kit.surface("Knight_Helmet")[0], Vector((0, 2.0, 0)))
    up, many = Vector((0, 1, 0)), 10
    band = [(0.62, 1.97), (0.68, 1.99), (0.68, 2.11), (0.60, 2.13)]
    rings(
        kit,
        "head",
        [(Vector((0, y, 0.02)), r, r) for r, y in band],
        Vector((0, 0, 1)),
        lambda i, _k: "steel" if i == 1 else "gold",
        sides=20,
    )
    for i in range(many):
        turn = (i + 0.5) * math.tau / many
        out = Vector((math.sin(turn), 0, math.cos(turn)))
        axes = out.cross(up), up, out
        block(
            kit,
            "head",
            out * 0.625 + Vector((0, 2.20, 0.02)),
            axes,
            (0.23, 0.22, 0.11),
            "steel",
            0.015,
        )
        block(kit, "head", out * 0.625 + Vector((0, 2.325, 0.02)), axes, (0.26, 0.05, 0.14), "gold")
    for i, z in enumerate((0.30, 0.12, -0.08, -0.28)):
        root, _ = on_helmet(0.0, 1.0, z)
        feather(
            kit,
            "head",
            root - up * 0.06,
            Vector((0, 0.95 - 0.28 * i, -0.42 - 0.18 * i)),
            Vector((1, 0, 0)),
            (0.64, 0.30),
            ("cloth", "light", "light"),
            0.0,
        )
        feather(
            kit,
            "head",
            root - up * 0.06,
            Vector((0, 0.95 - 0.28 * i, -0.42 - 0.18 * i)),
            Vector((0, 0.5, 1)),
            (0.60, 0.24),
            ("cloth", "light", "light"),
            0.0,
        )

    for side, arm in ((1, "upperarm.l"), (-1, "upperarm.r")):
        dome = [
            (Vector((side * x, 1.13, 0)), w, h)
            for x, w, h in (
                (0.10, 0.14, 0.12),
                (0.17, 0.235, 0.205),
                (0.33, 0.255, 0.225),
                (0.40, 0.23, 0.20),
                (0.45, 0.13, 0.11),
            )
        ]
        rings(kit, arm, dome, up, lambda i, _k: "gold" if i == 2 else "steel", sides=12)
        for turn in (-0.75, 0.0, 0.75):
            out = Vector((0, math.cos(turn), math.sin(turn)))
            along = Vector((side, 0, 0))
            block(
                kit,
                arm,
                Vector((side * 0.26, 1.13, 0)) + out * 0.27,
                (along, out.cross(along), out),
                (0.15, 0.13, 0.13),
                "steel",
                0.012,
            )

    shield, _ = kit.surface("Badge_Shield")
    face = shield.ray_cast(Vector((0.88, 2.0, 0.05)), -up)[0]
    tower(
        kit,
        "handslot.l",
        face + up * 0.012,
        Vector((1, 0, 0)) * -1,
        Vector((0, 0, 1)),
        0.52,
        "gold",
    )
    cape, _ = kit.surface("Knight_Cape")
    back = cape.ray_cast(Vector((0, 0.62, -1.5)), Vector((0, 0, 1)))[0]
    tower(kit, "chest", back + Vector((0, 0, -0.012)), Vector((-1, 0, 0)), up, 0.58, "gold")


def willow(kit: Kit) -> None:
    """A willow tree: its leaves hang from the brim of the hat, and the cape is made of them."""
    hat, points = kit.surface("Mage_Hat")
    up = Vector((0, 1, 0))
    turns = np.arctan2(points[:, 0], points[:, 2])
    for i, turn in enumerate(np.linspace(0.90, math.tau - 0.90, 14)):
        near = np.abs((turns - turn + math.pi) % math.tau - math.pi) < 0.2
        rim = points[near][np.linalg.norm(points[near][:, (0, 2)], axis=1).argmax()]
        out = Vector((math.sin(turn), 0, math.cos(turn)))
        at = Vector((out.x, 0, out.z)) * (float(np.hypot(rim[0], rim[2])) - 0.05) + up * (
            float(rim[1]) + 0.01
        )
        for k in range(2 + i % 2):
            sway = out.cross(up) * (0.16 if (i + k) % 2 else -0.16) - out * 0.06 * k
            size = 0.36 - 0.03 * k
            feather(
                kit,
                "head",
                at,
                -up + sway,
                out,
                (size, 0.23 - 0.03 * k),
                (("moss",) * 3, ("leaf",) * 3)[(i + k) % 2],
                rows=LEAF,
            )
            at = at - up * size * 0.62
    # A wreath where the band was, with three flowers.
    on_hat = seen_from(hat, Vector((0, 1.62, 0)))
    for i in range(16):
        turn = i * math.tau / 16
        way = Vector((math.sin(turn), 0, math.cos(turn)))
        root = hat.ray_cast(way * 0.66 + up * 2.0, -way)[0]
        feather(
            kit,
            "head",
            root + way * 0.03,
            way.cross(up) + up * (0.35 if i % 2 else -0.25) + way * 0.25,
            way + up * 0.4,
            (0.34, 0.21),
            (("moss",) * 3, ("leaf",) * 3)[i % 2],
            0.1,
            LEAF,
        )
    for turn, size in ((0.35, 0.17), (0.85, 0.13), (3.6, 0.17)):
        way = Vector((math.sin(turn), 0, math.cos(turn)))
        root = hat.ray_cast(way * 0.66 + up * 2.0, -way)[0] + way * 0.12
        out = (way + up * 0.45).normalized()
        _, side, over = frame(out, up)
        for k in range(5):
            a = k * math.tau / 5
            feather(
                kit,
                "head",
                root,
                side * math.cos(a) + over * math.sin(a) + out * 0.25,
                out,
                (size, size * 0.85),
                ("cream",) * 3,
                rows=LEAF,
            )
        disc(kit, "head", root + out * 0.03, out, size * 0.30, 0.03, "gold")
    # A twig that grows out of the hat.
    root = on_hat(-0.45, 0.85, 0.1)[0]
    bend = [
        (root - Vector((-0.04, 0.05, 0)), 0.045, 0.045),
        (root + Vector((-0.10, 0.20, 0.02)), 0.035, 0.035),
        (root + Vector((-0.12, 0.42, 0.0)), 0.02, 0.02),
    ]
    rings(kit, "head", bend, Vector((0, 0, 1)), lambda _i, _k: "leather", sides=6)
    for h, x, z in ((0.22, -0.9, 0.3), (0.34, 0.7, 0.5), (0.42, -0.5, -0.5), (0.42, 0.2, 0.6)):
        feather(
            kit,
            "head",
            root + Vector((-0.11, h, 0.01)),
            Vector((x, 0.55, z)),
            up,
            (0.30, 0.19),
            ("leaf",) * 3,
            0.15,
            LEAF,
        )

    cloak(kit, "Mage_Cape", [("moss", "leaf", "leaf"), *[("deep", "cloth", "light")] * 3])
    for side, arm in ((1, "upperarm.l"), (-1, "upperarm.r")):
        for i, (reach, high) in enumerate(((0.32, 1.19), (0.25, 1.23))):
            for z in (-0.10, 0.0, 0.10):
                feather(
                    kit,
                    arm,
                    Vector((side * 0.17, high, z)),
                    Vector((side, -0.10 - abs(z), z * 3)),
                    up,
                    (reach, 0.19),
                    (("moss", "leaf", "leaf"), ("deep", "cloth", "light"))[i],
                    0.2,
                    LEAF,
                )


def shooter(kit: Kit) -> None:
    """Crystals grow out of its skull."""
    on_skull = seen_from(kit.surface("Skeleton_Mage_Skull")[0], Vector((0, 1.75, 0)))
    for x, y, z, long, wide in (
        (0.0, 1.0, 0.05, 0.62, 0.15),
        (0.62, 0.9, 0.12, 0.46, 0.12),
        (-0.62, 0.9, 0.12, 0.46, 0.12),
        (0.30, 0.8, -0.65, 0.42, 0.12),
        (-0.30, 0.8, -0.65, 0.42, 0.12),
        (0.95, 0.35, -0.10, 0.30, 0.09),
        (-0.95, 0.35, -0.10, 0.30, 0.09),
        (0.0, 0.25, -1.0, 0.34, 0.11),
    ):
        root, _ = on_skull(x, y, z)
        way = Vector((x, y + 0.25, z)).normalized()
        crystal(kit, "head", root - way * 0.06, way, (long, wide), ("light", "cloth"))


def fighter(kit: Kit) -> None:
    """An iron helmet with a crest in the colour of its team."""
    up = Vector((0, 0, 1))
    shape = (
        (1.80, 0.56),
        (1.84, 0.58),
        (1.90, 0.50),
        (2.04, 0.475),
        (2.18, 0.38),
        (2.28, 0.20),
        (2.31, 0.05),
    )
    rings(
        kit,
        "head",
        [(Vector((0, y, -0.01)), r, r) for y, r in shape],
        up,
        lambda i, _k: "gold" if i in (0, 1) else "iron",
        sides=14,
    )
    for i, (y, z, lean) in enumerate(
        (
            (2.16, 0.34, 0.75),
            (2.26, 0.16, 0.30),
            (2.29, -0.04, -0.15),
            (2.24, -0.24, -0.65),
            (2.08, -0.40, -1.15),
        )
    ):
        way = Vector((0, math.cos(lean), math.sin(lean)))
        feather(
            kit,
            "head",
            Vector((0, y - 0.05, z)),
            way,
            Vector((1, 0, 0)),
            (0.44 - 0.02 * i, 0.30),
            ("cloth", "light", "light"),
        )
        feather(
            kit,
            "head",
            Vector((0, y - 0.05, z)),
            way,
            Vector((0, -way.z, way.y)),
            (0.40 - 0.02 * i, 0.16),
            ("cloth", "light", "light"),
        )


OWN = {
    "ranger": kestrel,
    "knight": bastion,
    "mage": willow,
    "skeleton_mage": shooter,
    "skeleton": fighter,
}


def main() -> None:
    packs = Path(sys.argv[sys.argv.index("--") + 1])
    made = {}
    for who, model in OWN.items():
        kit = Kit(packs, who)
        model(kit)
        for i, part in enumerate(kit.found):
            made |= {f"{who}/{i}/{key}": values for key, values in part.items()}
        triangles = sum(len(part["faces"]) for part in kit.found) // 3
        print(f"{who}: {len(kit.found)} parts, {triangles} triangles")
    np.savez_compressed(HERE / "parts.npz", **made)


if __name__ == "__main__":
    main()
