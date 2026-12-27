"""Tools for building NEXUS in Blender without a window: noise, shapes, crowds of copies, materials.

Everything is made from numbers. Coordinates are Blender's: x along the lane towards red, y away
from the camera, z up. A spot (x, y) of the game is (x, -y) here.
"""

import math
from collections.abc import Callable, Sequence
from pathlib import Path

import bmesh
import bpy
import numpy as np

PITCH = 0.87  # how steeply the game looks down, as in godot_client/world.gd
SIDE = np.array([1.0, -1.0, 0.0]) / math.sqrt(2)  # to the right in the picture
AHEAD = np.array([1.0, 1.0, 0.0]) / math.sqrt(2)  # away from the camera, along the ground
UP = AHEAD * math.sin(PITCH) + np.array([0, 0, math.cos(PITCH)])  # upwards in the picture
BACK = -AHEAD * math.cos(PITCH) + np.array([0, 0, math.sin(PITCH)])  # towards the camera
FIELDS = {
    "stone",
    "tone",
    "edge",
    "moss_at",
    "wet",
    "rune",
    "shade",
    "deep",
    "foam",
    "cell",
    "span",
}
MOVES = {"leaf": 1, "water": 2, "banner": 3}  # what the client lets the wind and the river move
PAINT = (Path(__file__).parent / "paint.osl").read_text()

Array = np.ndarray


# ------------------------------------------------------------------------------------------- noise


def _corner(cell: list[Array], seed: int) -> Array:
    h = np.uint32(seed * 7919 + 1)
    for part, prime in zip(cell, (374761393, 668265263, 3266489917), strict=False):
        h = (h ^ (part.astype(np.uint32) * np.uint32(prime))) * np.uint32(2654435761)
        h ^= h >> np.uint32(15)
    return h


def noise(*where: Array, seed: int = 0) -> Array:
    """Smooth noise between about -1 and 1, over two or three coordinates."""
    where = np.broadcast_arrays(*[np.asarray(w, dtype=np.float32) for w in where])
    low = [np.floor(w) for w in where]
    part = [w - b for w, b in zip(where, low, strict=True)]
    ease = [t * t * t * (t * (t * 6 - 15) + 10) for t in part]
    total = np.zeros(where[0].shape, dtype=np.float32)
    for corner in range(2 ** len(where)):
        bits = [(corner >> i) & 1 for i in range(len(where))]
        with np.errstate(over="ignore"):
            h = _corner([(b.astype(np.int64) + k) for b, k in zip(low, bits, strict=True)], seed)
        slope = np.zeros_like(total)
        weight = np.ones_like(total)
        for i, k in enumerate(bits):
            pull = ((h >> np.uint32(10 * i)) & np.uint32(1023)).astype(np.float32) / 511.5 - 1
            slope += pull * (part[i] - k)
            weight *= ease[i] if k else 1 - ease[i]
        total += slope * weight
    return total * 1.4


def fbm(*where: Array, octaves: int = 5, seed: int = 0, ridged: bool = False) -> Array:
    """Noise over noise, each finer and weaker than the last. `ridged` makes sharp crests."""
    total, size, strength = 0.0, 1.0, 0.5
    for i in range(octaves):
        n = noise(*[np.asarray(w) * size + 17.3 * i for w in where], seed=seed + i)
        total = total + strength * (1 - 2 * np.abs(n) if ridged else n)
        size, strength = size * 2.03, strength * 0.5
    return total


def smooth(low: float, high: float, x: Array) -> Array:
    t = np.clip((np.asarray(x) - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a: Array, b: Array, t: Array) -> Array:
    return a + (b - a) * t


# ------------------------------------------------------------------------------------------ shapes


def mesh(
    name: str,
    points: Array,
    faces: Array | Sequence[Array],
    paint: bpy.types.Material | None = None,
    soft: bool = True,
    show: bool = True,
    **fields: Array,
) -> bpy.types.Object:
    """An object from plain numbers. `fields` are values for each point, for its material."""
    made = bpy.data.meshes.new(name)
    faces = [faces] if isinstance(faces, np.ndarray) else [f for f in faces if len(f)]
    points = np.asarray(points, dtype=np.float32)
    made.vertices.add(len(points))
    made.vertices.foreach_set("co", points.ravel())
    corners = np.concatenate([f.ravel() for f in faces]).astype(np.int32)
    sizes = np.concatenate([np.full(len(f), f.shape[1]) for f in faces])
    made.loops.add(len(corners))
    made.loops.foreach_set("vertex_index", corners)
    made.polygons.add(len(sizes))
    made.polygons.foreach_set("loop_start", (np.cumsum(sizes) - sizes).astype(np.int32))
    made.polygons.foreach_set("use_smooth", np.full(len(sizes), soft))
    for field, values in fields.items():
        values = np.asarray(values, dtype=np.float32)
        kind = "FLOAT" if values.ndim == 1 else "FLOAT_VECTOR"
        slot = made.attributes.new(field, kind, "POINT")
        slot.data.foreach_set("value" if values.ndim == 1 else "vector", values.ravel())
    made.update(calc_edges=True)
    if paint:
        made.materials.append(paint)
    thing = bpy.data.objects.new(name, made)
    if show:
        bpy.context.scene.collection.objects.link(thing)
    return thing


def squares(rows: int, columns: int, ring: bool = False) -> Array:
    """The faces of a net of points. `ring` joins its last column to the first."""
    i, j = np.meshgrid(
        np.arange(rows - 1), np.arange(columns if ring else columns - 1), indexing="ij"
    )
    a, b = i * columns + j, i * columns + (j + 1) % columns
    return np.stack([a, b, b + columns, a + columns], -1).reshape(-1, 4)


VIEW: list[tuple[float, float, float, float]] = []  # what will be rendered. Empty: everything


def near(spots: Array, room: float) -> Array:
    """Which spots are in VIEW or not further than `room` from it. The rest need not be built."""
    if not VIEW:
        return np.ones(len(spots), dtype=bool)
    side, up = spots @ SIDE, spots @ UP
    return np.any(
        [(abs(side - x) < w / 2 + room) & (abs(up - y) < h / 2 + room) for x, y, w, h in VIEW],
        axis=0,
    )


def ground(
    name: str,
    xs: Array,
    ys: Array,
    z: Array,
    paint: bpy.types.Material,
    keep: Array | None = None,
    **f,
):
    """A landscape: z[i, j] is the height at ys[i], xs[j]. `keep` tells which points are wanted."""
    x, y = np.meshgrid(xs, ys)
    points = np.stack([x, y, z], -1).reshape(-1, 3)
    wanted = near(points, 9.0)
    if keep is not None:
        wanted &= keep.ravel()
    faces = squares(len(ys), len(xs))
    faces = faces[wanted[faces].any(1)]
    used, faces = np.unique(faces, return_inverse=True)
    return mesh(
        name,
        points[used],
        faces.reshape(-1, 4),
        paint,
        **{k: v.ravel()[used] for k, v in f.items()},
    )


def ball(detail: int) -> tuple[Array, Array]:
    made = bmesh.new()
    bmesh.ops.create_icosphere(made, subdivisions=detail, radius=1.0)
    points = np.array([v.co for v in made.verts])
    faces = np.array([[v.index for v in f.verts] for f in made.faces])
    made.free()
    return points, faces


def rock(
    name: str,
    seed: int,
    paint: bpy.types.Material,
    detail: int = 6,
    cuts: int = 16,
    flat: float = 0.75,
):
    """A boulder: a ball with flat pieces broken off, then weathered. Its radius is about 1."""
    chance = np.random.default_rng(seed)
    points, faces = ball(detail)
    points *= np.array([1.0, chance.uniform(0.65, 1.0), flat * chance.uniform(0.7, 1.1)])
    for _ in range(cuts):
        out = chance.normal(size=3)
        out /= np.linalg.norm(out)
        reach = chance.uniform(0.42, 0.8) * (points @ out).max()
        points -= np.clip(points @ out - reach, 0, None)[:, None] * out * 0.93
    away = points / np.linalg.norm(points, axis=1, keepdims=True)
    rough = 0.10 * fbm(*(points.T * 1.7), octaves=5, seed=seed) + 0.05 * fbm(
        *(points.T * 3.1), octaves=5, seed=seed + 9, ridged=True
    )
    return mesh(name, points + away * rough[:, None], faces, paint, show=False)


BEVELLED: list[tuple[int, int, int, int]] = [
    (x, y, z, a) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1) for a in range(3)
]


def _bevelled_faces() -> list[Array]:
    """A box with cut edges has three points at each corner, one for each side that meets there."""
    at = {c: i for i, c in enumerate(BEVELLED)}
    quads, triangles = [], []
    for a in range(3):
        b, c = (a + 1) % 3, (a + 2) % 3
        for s in (-1, 1):
            loop = []
            for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                corner = [0, 0, 0]
                corner[a], corner[b], corner[c] = s, u, v
                loop.append(at[(*corner, a)])
            quads.append(loop if s > 0 else loop[::-1])
        for u in (-1, 1):
            for v in (-1, 1):
                loop = []
                for side, s in ((b, -1), (b, 1), (c, 1), (c, -1)):
                    corner = [0, 0, 0]
                    corner[a], corner[b], corner[c] = s, u, v
                    loop.append(at[(*corner, side)])
                quads.append(loop if u * v < 0 else loop[::-1])
    for x in (-1, 1):
        for y in (-1, 1):
            for z in (-1, 1):
                loop = [at[(x, y, z, a)] for a in range(3)]
                triangles.append(loop if x * y * z > 0 else loop[::-1])
    return [np.array(quads), np.array(triangles)]


def stones(
    name: str,
    middle: Array,
    half: Array,
    paint: bpy.types.Material,
    cut: float = 0.03,
    seed: int = 0,
    place: Callable[[Array], Array] | None = None,
    turn: Array | None = None,
    wild: float = 0.012,
    show: bool = True,
    tone: Array | None = None,
):
    """Hewn blocks: one for each row of `middle`, half as long, deep and high as `half` says.

    `turn` holds an angle around z for each. `place` moves the finished points, to bend a wall into
    a tower. The material learns where in its block a point is, so it can wear off the edges.
    """
    middle, half = np.atleast_2d(middle).astype(float), np.atleast_2d(half).astype(float)
    half = np.broadcast_to(half, middle.shape)
    chance = np.random.default_rng(seed)
    n = len(middle)
    signs = np.array([c[:3] for c in BEVELLED], dtype=float)
    inner = np.ones((24, 3))
    inner[np.arange(24), [c[3] for c in BEVELLED]] = 0  # not cut on the side that it lies on
    edge = np.minimum(cut * chance.uniform(0.6, 1.5, (n, 1, 1)), 0.45 * half.min(1)[:, None, None])
    local = signs * (half[:, None] - edge * inner) + chance.normal(0, wild, (n, 24, 3))
    points = local
    if turn is not None:
        c, s = np.cos(turn)[:, None], np.sin(turn)[:, None]
        points = np.stack(
            [
                c * local[..., 0] - s * local[..., 1],
                s * local[..., 0] + c * local[..., 1],
                local[..., 2],
            ],
            -1,
        )
    points = (points + middle[:, None]).reshape(-1, 3)
    if place:
        points = place(points)
    steps = 24 * np.arange(n)[:, None, None]
    faces = [(f[None] + steps).reshape(-1, f.shape[1]) for f in _bevelled_faces()]
    tone = chance.random(n) if tone is None else tone
    return mesh(
        name,
        points,
        faces,
        paint,
        soft=False,
        show=show,
        cell=local.reshape(-1, 3),
        span=np.repeat(half, 24, 0),
        tone=np.repeat(tone, 24),
    )


def tube(
    path: Array, radius: Array, sides: int = 8, flat: Array | None = None
) -> tuple[Array, Array, Array]:
    """Points, faces and the way along it (0 to 1) of a pipe that follows a path.

    A path that is both level and steep twists where it changes, unless it lies in a plane and
    `flat` is what stands upright on that plane.
    """
    along = np.gradient(path, axis=0)
    along /= np.linalg.norm(along, axis=1, keepdims=True) + 1e-9
    helper = np.where(np.abs(along[:, 2:3]) > 0.9, [[1.0, 0, 0]], [[0, 0, 1.0]])
    u = np.cross(along, helper if flat is None else flat)
    u /= np.linalg.norm(u, axis=1, keepdims=True) + 1e-9
    v = np.cross(along, u)
    angle = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    ring = np.cos(angle)[None, :, None] * u[:, None] + np.sin(angle)[None, :, None] * v[:, None]
    points = path[:, None] + ring * np.asarray(radius)[:, None, None]
    way = np.repeat(np.linspace(0, 1, len(path)), sides)
    return points.reshape(-1, 3), squares(len(path), sides, ring=True), way


def spun(
    name: str,
    outline: Sequence[tuple[float, float]],
    paint: bpy.types.Material,
    sides: int = 64,
    **more,
):
    """What a potter's wheel makes: `outline` is a list of (radius, height)."""
    line = np.array(outline, dtype=float)
    angle = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    points = np.stack(
        [
            np.outer(line[:, 0], np.cos(angle)),
            np.outer(line[:, 0], np.sin(angle)),
            np.repeat(line[:, 1:], sides, 1),
        ],
        -1,
    )
    return mesh(name, points.reshape(-1, 3), squares(len(line), sides, ring=True), paint, **more)


class Heap:
    """Gathers many small shapes into a single object."""

    def __init__(self) -> None:
        self.points: list[Array] = []
        self.faces: list[Array] = []
        self.fields: dict[str, list[Array]] = {}
        self.count = 0

    def add(self, points: Array, faces: Array, **fields: Array | float) -> None:
        self.points.append(points)
        self.faces.append(faces + self.count)
        self.count += len(points)
        for name, value in fields.items():
            self.fields.setdefault(name, []).append(np.broadcast_to(value, len(points)))

    def done(self, name: str, paint: bpy.types.Material, **more) -> bpy.types.Object:
        widths = sorted({f.shape[1] for f in self.faces})
        faces = [np.concatenate([f for f in self.faces if f.shape[1] == w]) for w in widths]
        fields = {k: np.concatenate(v) for k, v in self.fields.items()}
        return mesh(name, np.concatenate(self.points), faces, paint, **fields, **more)


# ------------------------------------------------------------------------------------------ crowds


def scatter(
    name: str,
    kinds: list[bpy.types.Object],
    spots: Array,
    turn: Array,
    size: Array,
    kind: Array,
    room: float = 14.0,
):
    """Copies of `kinds` at `spots`: about a kilobyte each. `room` is how far they throw shadows."""
    wanted = near(spots, room)
    spots, turn, size, kind = (np.asarray(v)[wanted] for v in (spots, turn, size, kind))
    group = bpy.data.collections.new(name + " kinds")
    for i, thing in enumerate(kinds):
        thing.name = f"{name} {i:02d}"  # they are counted in the order of their names
        group.objects.link(thing)
    size = np.asarray(size, dtype=float)
    size = np.repeat(size[:, None], 3, 1) if size.ndim == 1 else size
    if turn.ndim == 1:
        turn = np.stack([np.zeros_like(turn), np.zeros_like(turn), turn], -1)
    points = _dots(name, spots)
    for field, values in (("turn", turn), ("size", size)):
        slot = points.data.attributes.new(field, "FLOAT_VECTOR", "POINT")
        slot.data.foreach_set("vector", np.asarray(values, dtype=np.float32).ravel())
    slot = points.data.attributes.new("kind", "INT", "POINT")
    slot.data.foreach_set("value", np.asarray(kind, dtype=np.int32))
    tree = bpy.data.node_groups.new(name, "GeometryNodeTree")
    tree.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    start, end = tree.nodes.new("NodeGroupInput"), tree.nodes.new("NodeGroupOutput")
    copy = tree.nodes.new("GeometryNodeInstanceOnPoints")
    pool = tree.nodes.new("GeometryNodeCollectionInfo")
    pool.inputs["Collection"].default_value = group
    pool.inputs["Separate Children"].default_value = True
    pool.inputs["Reset Children"].default_value = True
    copy.inputs["Pick Instance"].default_value = True
    tree.links.new(start.outputs[0], copy.inputs["Points"])
    tree.links.new(pool.outputs[0], copy.inputs["Instance"])
    for field, kind_of, socket in (
        ("turn", "FLOAT_VECTOR", "Rotation"),
        ("size", "FLOAT_VECTOR", "Scale"),
        ("kind", "INT", "Instance Index"),
    ):
        read = tree.nodes.new("GeometryNodeInputNamedAttribute")
        read.data_type = kind_of
        read.inputs["Name"].default_value = field
        tree.links.new(read.outputs["Attribute"], copy.inputs[socket])
    tree.links.new(copy.outputs[0], end.inputs[0])
    points.modifiers.new(name, "NODES").node_group = tree
    return points


def _dots(name: str, spots: Array) -> bpy.types.Object:
    made = bpy.data.meshes.new(name)
    made.vertices.add(len(spots))
    made.vertices.foreach_set("co", np.asarray(spots, dtype=np.float32).ravel())
    thing = bpy.data.objects.new(name, made)
    bpy.context.scene.collection.objects.link(thing)
    return thing


# --------------------------------------------------------------------------------------- materials


def paint(
    name: str,
    bump: float = 0.0,
    through: float = 0.0,
    glow: float = 0.0,
    metal: float = 0.0,
    **numbers,
):
    """A material from the shader `name` in paint.osl.

    `bump` is how deep its relief is in world units, `through` how much light passes (leaves),
    `glow` how bright its glowing parts are. Everything else is handed to the shader.
    """
    made = bpy.data.materials.new(name)
    made.pass_index = MOVES.get(name, 0)
    made.use_nodes = True
    nodes, links = made.node_tree.nodes, made.node_tree.links
    body = nodes["Principled BSDF"]
    code = nodes.new("ShaderNodeScript")
    text = bpy.data.texts.get(name) or bpy.data.texts.new(name)
    if not text.lines[0].body:
        library, *shaders = PAINT.split("\nshader ")
        text.write(library + "\nshader " + next(s for s in shaders if s.startswith(name + "(")))
    code.script = text
    code.update()
    if "Col" not in code.outputs:
        raise RuntimeError(f"paint.osl: {name} does not compile")
    for field in FIELDS & set(code.inputs.keys()):
        read = nodes.new("ShaderNodeAttribute")
        read.attribute_name = field
        links.new(
            read.outputs["Vector" if field in ("cell", "span") else "Fac"], code.inputs[field]
        )
    for key, value in numbers.items():
        slot = code.inputs[key]
        slot.default_value = (*value, 1.0) if slot.type == "RGBA" else value
    links.new(code.outputs["Col"], body.inputs["Base Color"])
    links.new(code.outputs["Rough"], body.inputs["Roughness"])
    body.inputs["Metallic"].default_value = metal
    if bump:
        relief = nodes.new("ShaderNodeBump")
        relief.inputs["Distance"].default_value = bump
        links.new(code.outputs["Height"], relief.inputs["Height"])
        links.new(relief.outputs[0], body.inputs["Normal"])
    if glow:
        links.new(code.outputs["Glow"], body.inputs["Emission Color"])
        body.inputs["Emission Strength"].default_value = glow
    if through:
        leaf, both = nodes.new("ShaderNodeBsdfTranslucent"), nodes.new("ShaderNodeMixShader")
        both.inputs[0].default_value = through
        links.new(code.outputs["Col"], leaf.inputs["Color"])
        links.new(body.outputs[0], both.inputs[1])
        links.new(leaf.outputs[0], both.inputs[2])
        links.new(both.outputs[0], nodes["Material Output"].inputs["Surface"])
    return made


# ----------------------------------------------------------------------------------------- picture


def studio(threads: int, samples: int) -> None:
    """An empty scene, ready for Cycles on the processor."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    cycles = scene.cycles
    cycles.device, cycles.shading_system = "CPU", True
    cycles.debug_use_compact_bvh = True  # half the memory
    cycles.samples, cycles.adaptive_threshold = samples, 0.02
    cycles.use_denoising, cycles.denoiser = True, "OPENIMAGEDENOISE"
    cycles.max_bounces, cycles.diffuse_bounces, cycles.glossy_bounces = 6, 3, 2
    cycles.transparent_max_bounces, cycles.transmission_bounces = 12, 3
    cycles.sample_clamp_indirect = 4.0
    cycles.caustics_reflective = cycles.caustics_refractive = False
    scene.render.threads_mode, scene.render.threads = "FIXED", threads
    scene.render.use_persistent_data = True
    scene.view_settings.view_transform = "Raw"
    scene.view_layers[0].use_pass_position = True
    scene.view_layers[0].use_pass_material_index = True
    scene.render.image_settings.media_type = "MULTI_LAYER_IMAGE"
    scene.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    scene.render.image_settings.color_depth = "16"
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.type, camera.data.clip_end = "ORTHO", 400.0
    scene.collection.objects.link(camera)
    scene.camera = camera


def shoot(path: Path, middle: tuple[float, float], room: tuple[float, float], fine: float) -> None:
    """Renders a piece of the picture plane, `fine` pixels for each world unit."""
    from mathutils import Matrix

    scene = bpy.context.scene
    at = SIDE * middle[0] + UP * middle[1] + BACK * 150.0
    turn = Matrix([[*row] for row in np.stack([SIDE, UP, BACK], 1)])
    scene.camera.matrix_world = Matrix.Translation(at.tolist()) @ turn.to_4x4()
    scene.camera.data.ortho_scale = max(room)
    scene.render.resolution_x, scene.render.resolution_y = (
        round(room[0] * fine),
        round(room[1] * fine),
    )
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
