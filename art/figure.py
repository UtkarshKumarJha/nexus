"""Makes one light model for the game from a dressed character: one mesh, one picture, few bones.

The picture holds the colours as they look under an open sky, so folds are dark and metal shines,
and the game only adds the sun. Its alpha says how much of the colour comes from the team. The
colour of each point is a note for figure.gdshader: red metal, green light of its own, blue unused,
alpha how freely it swings.
"""

import json
import math
import struct
from pathlib import Path

import bpy
import numpy as np
from body import BONES, NAMES, PARENT, Clip, Mover, quaternion, turned
from forge import mesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from tailor import BACK

Array = np.ndarray
SIZE = 1.28  # a person is this much larger in the game, so 2.3 high without a hat
FPS = 30
LARGE = 0.0012  # square units, a face whose loss would be seen


# ------------------------------------------------------------------------------------------- mesh


def one_mesh(parts: list[dict], coats: dict, notes: dict[str, tuple[float, float]], flat) -> object:
    """All parts in one object, with a group of points for each bone."""
    things = []
    for part in parts:
        metal, glow = notes[part["paint"]]
        many = np.ones(len(part["points"]))
        thing = mesh(
            part["paint"], flat(part["points"]), part["faces"], coats[part["paint"]],
            swing=part["swing"], metal=metal * many, glow=glow * many, **part["fields"],
        )  # fmt: skip
        _roll_out(thing, part)
        for i, name in enumerate(NAMES):
            used = np.flatnonzero(part["weights"][:, i] > 0.004)
            if len(used):
                group = thing.vertex_groups.new(name=name)
                for k in used:
                    group.add([int(k)], float(part["weights"][k, i]), "REPLACE")
        things.append(thing)
    bpy.ops.object.select_all(action="DESELECT")
    for thing in things:
        thing.select_set(True)
    bpy.context.view_layer.objects.active = things[0]
    bpy.ops.object.join()
    return bpy.context.object


def _roll_out(thing, part: dict) -> None:
    """Gives each corner its place on a flat picture, in units, not packed yet."""
    made = thing.data
    pair = made.attributes.new("pair", "INT", "FACE")
    if part["pair"] is not None:
        pair.data.foreach_set("value", part["pair"].astype(np.int32))
    layer = made.uv_layers.new(name="UV")
    if part["uv"] is not None:
        places = part["uv"].reshape(-1, 2)
    else:
        bpy.ops.object.select_all(action="DESELECT")
        thing.select_set(True)
        bpy.context.view_layer.objects.active = thing
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(80), island_margin=0.01)
        bpy.ops.object.mode_set(mode="OBJECT")
        layer = made.uv_layers["UV"]
        places = np.empty(2 * len(made.loops))
        layer.data.foreach_get("uv", places)
        places = places.reshape(-1, 2)
        made.calc_loop_triangles()
        area = flat = 0.0
        for t in made.loop_triangles:
            a, b, c = places[list(t.loops)]
            area += t.area
            flat += abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / 2
        places = places * math.sqrt(area / max(flat, 1e-12))
    layer.data.foreach_set("uv", (places * part["fine"]).astype(np.float32).ravel())


def drop_hidden(thing, reach: float = 0.035) -> int:
    """Takes away what lies so close below something else that nobody can ever see it."""
    made = thing.data
    tree = BVHTree.FromPolygons([v.co for v in made.vertices], [p.vertices for p in made.polygons])
    many = 24
    y = 1 - (np.arange(many) + 0.5) / many * 0.92
    a = np.arange(many) * 2.399963
    rays = np.stack([np.sqrt(1 - y * y) * np.cos(a), np.sqrt(1 - y * y) * np.sin(a), y], 1)
    hidden = []
    for face in made.polygons:
        up = face.normal
        side = up.orthogonal().normalized()
        third = up.cross(side)
        # A bent face reaches above its own middle.
        bend = max(abs((made.vertices[i].co - face.center) @ up) for i in face.vertices)
        spots = [face.center]
        if face.area > LARGE:  # its middle alone may lie below a band
            spots += [face.center.lerp(made.vertices[i].co, 0.75) for i in face.vertices]
        if all(
            tree.ray_cast(
                spot + up * (bend + 0.0008), side * r[0] + third * r[1] + up * r[2], reach
            )[0]
            is not None
            for spot in spots
            for r in rays
        ):
            hidden.append(face.index)
    chosen = np.zeros(len(made.polygons), bool)
    chosen[hidden] = True
    made.polygons.foreach_set("select", chosen)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.object.mode_set(mode="OBJECT")
    made.polygons.foreach_set("select", chosen)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.delete(type="FACE")
    bpy.ops.object.mode_set(mode="OBJECT")
    return len(hidden)


def pack(thing) -> None:
    """Lays all faces onto one picture. The back of a sheet uses the place of its front: it lies one
    picture further, where Cycles does not paint and the game sees the same."""
    made = thing.data
    pair = np.empty(len(made.polygons), np.int32)
    made.attributes["pair"].data.foreach_get("value", pair)
    front = {int(p): i for i, p in enumerate(pair) if p > 0}
    twin = np.array([p < 0 and -int(p) in front for p in pair])
    made.polygons.foreach_set("select", ~twin)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(margin=0.0025, rotate=True, scale=True, margin_method="FRACTION")
    bpy.ops.object.mode_set(mode="OBJECT")
    layer = made.uv_layers.active.data
    for i in np.flatnonzero(twin):
        ours, theirs = made.polygons[i], made.polygons[front[-int(pair[i])]]
        for a, b in zip(ours.loop_indices, BACK, strict=True):
            layer[a].uv = layer[theirs.loop_start + b].uv + Vector((1.0, 0.0))
    made.set_sharp_from_angle(angle=math.radians(50))


# ---------------------------------------------------------------------------------------- picture


def sky() -> None:
    """Light from everywhere, more from above: what is left of the sky in every fold."""
    world = bpy.data.worlds.new("sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    where = nodes.new("ShaderNodeTexCoord")
    split = nodes.new("ShaderNodeSeparateXYZ")
    ramp = nodes.new("ShaderNodeValToRGB")
    shift = nodes.new("ShaderNodeMapRange")
    shift.inputs[1].default_value, shift.inputs[2].default_value = -1.0, 1.0
    stops = ramp.color_ramp.elements
    stops[0].position, stops[0].color = 0.0, (0.30, 0.27, 0.23, 1)
    stops[1].position, stops[1].color = 1.0, (1.50, 1.60, 1.75, 1)
    for at, color in (
        (0.48, (0.36, 0.34, 0.31, 1)),
        (0.55, (0.95, 1.0, 1.08, 1)),
        (0.72, (0.80, 0.90, 1.05, 1)),
    ):
        stops.new(at).color = color
    links.new(where.outputs["Generated"], split.inputs[0])
    links.new(split.outputs[2], shift.inputs[0])
    links.new(shift.outputs[0], ramp.inputs[0])
    links.new(ramp.outputs[0], nodes["Background"].inputs[0])


def painted(thing, pixels: int, samples: int) -> Array:
    """The picture for this mesh, from the top left."""
    scene = bpy.context.scene
    scene.cycles.use_adaptive_sampling = False
    scene.render.bake.margin = 6
    scene.render.bake.view_from = "ABOVE_SURFACE"
    image = bpy.data.images.new("paint", pixels, pixels, alpha=True, float_buffer=True)
    image.colorspace_settings.name = "Non-Color"

    def bake(kind: str, many: int, **more) -> Array:
        for coat in thing.data.materials:
            nodes = coat.node_tree.nodes
            slot = nodes.get("picture") or nodes.new("ShaderNodeTexImage")
            slot.name, slot.image = "picture", image
            nodes.active = slot
        scene.cycles.samples = many
        bpy.ops.object.bake(type=kind, use_clear=True, **more)
        found = np.empty(pixels * pixels * 4, np.float32)
        image.pixels.foreach_get(found)
        return found.reshape(pixels, pixels, 4)[::-1].copy()

    colour = bake("COMBINED", samples)[..., :3]
    # What lies close below something else would be black, and that shows as soon as a leg moves.
    # The colour of metal is in its shine.
    own = sum(bake(kind, 4, pass_filter={"COLOR"})[..., :3] for kind in ("DIFFUSE", "GLOSSY"))
    colour = np.maximum(colour, 0.35 * own)
    print("made light", np.percentile(colour[colour.sum(-1) > 0], [5, 50, 95]).round(3))
    colour = np.clip(colour, 0, None) ** (1 / 2.2)
    return np.clip(colour, 0, 1)


# ----------------------------------------------------------------------------------------- motion


def smooth_mix(a: Array, b: Array, t: Array) -> Array:
    """Between two rows of matrices or places. Turns stay turns."""
    t = t.reshape(-1, *([1] * (a.ndim - 1)))
    made = a + (b - a) * t
    if a.ndim == 4:
        u, _, v = np.linalg.svd(made)
        made = u @ v
    return made


class Film:
    """A clip for the game. `scenes` are (clip, start, end, seconds, turn, held): pieces of source
    clips, one after the other, turned around by an angle. `held` is the time in the source clip
    in which the right hand holds the string."""

    BLEND = 0.07

    def __init__(self, mover: Mover, clips: Path, scenes: list[tuple], stay: bool = True) -> None:
        self.turns, self.places, self.held = None, None, None
        for clip, start, end, seconds, *more in scenes:
            source = Clip(clips / f"{clip}.glb")
            end = source.length if end is None else end
            seconds = end - start if seconds is None else seconds
            turn = more[0] if more else 0.0
            held = more[1] if len(more) > 1 else None
            lead = 0 if self.turns is None else round(self.BLEND * FPS)
            many = max(round(seconds * FPS), 1) + 1
            times = np.linspace(start, end, many)
            if lead:  # it begins a little earlier, to blend in
                pace = (end - start) / max(many - 1, 1)
                times = np.concatenate([start - pace * np.arange(lead, 0, -1), times])
            times = np.clip(times, 0, source.length)
            turns, places = mover.move(source, times, stay)
            if clip.endswith("-rm"):  # its author let it travel: the game moves him, not the clip
                places = places - places[:, [NAMES.index("hips")]] * [1.0, 0, 1.0]
            around = turned(np.array([0, 1.0, 0]), turn)
            turns, places = around @ turns, places @ around.T
            hold = (times >= held[0]) & (times <= held[1]) if held else np.zeros(len(times), bool)
            if self.turns is None:
                self.turns, self.places, self.held = turns, places, hold
                continue
            n = min(lead + 1, len(self.turns))
            t = np.linspace(0, 1, n + 1)[1:]
            turns, places, hold = (
                turns[lead + 1 - n :],
                places[lead + 1 - n :],
                hold[lead + 1 - n :],
            )
            self.turns[-n:] = smooth_mix(self.turns[-n:], turns[:n], t)
            self.places[-n:] = smooth_mix(self.places[-n:], places[:n], t)
            self.held[-n:] |= hold[:n]
            self.turns = np.concatenate([self.turns, turns[n:]])
            self.places = np.concatenate([self.places, places[n:]])
            self.held = np.concatenate([self.held, hold[n:]])
        self.pace, self.added = 1.0, False

    @property
    def times(self) -> Array:
        return np.arange(len(self.turns)) / FPS / self.pace

    def loop(self, seconds: float = 0.3) -> None:
        """The end flows back into the beginning."""
        n = round(seconds * FPS)
        t = np.linspace(0, 1, n + 1)[1:]
        first = np.repeat(self.turns[:1], n, 0), np.repeat(self.places[:1], n, 0)
        self.turns[-n:] = smooth_mix(self.turns[-n:], first[0], t)
        self.places[-n:] = smooth_mix(self.places[-n:], first[1], t)

    def close(self, seconds: float = 0.3) -> None:
        """A walk that ends a little off its beginning is led there. A closed one stays as it is."""
        n = round(seconds * FPS)
        t = np.linspace(0, 1, n + 1)[1:]
        gap = self.turns[0] @ self.turns[-1].transpose(0, 2, 1)
        self.turns[-n:] = smooth_mix(self.turns[-n:], gap @ self.turns[-n:], t)
        self.places[-n:] += t[:, None, None] * (self.places[0] - self.places[-1])

    def shorten(self, joints: Array, share: float) -> None:
        """Smaller steps: the legs swing only this `share` as far from the middle of their swing."""
        toes = [NAMES.index("toes.l"), NAMES.index("toes.r")]
        ground = self.places[:, toes, 1].min()
        for i, name in enumerate(NAMES):
            if name[:-2] not in ("upperleg", "lowerleg", "foot", "toes"):
                continue
            u, _, v = np.linalg.svd(self.turns[:, i].mean(0))
            middle = np.repeat((u @ v)[None], len(self.turns), 0)
            self.turns[:, i] = smooth_mix(middle, self.turns[:, i], np.full(len(middle), share))
            above = PARENT[i]
            away = self.turns[:, above] @ (joints[i] - joints[above])
            self.places[:, i] = self.places[:, above] + away
        self.places[..., 1] -= self.places[:, toes, 1].min() - ground

    def stride(self) -> None:
        """Plays at the pace at which the feet carry a body one unit of the game per second."""
        speeds, times = [], np.linspace(0, self.times[-1], 97)  # as measured by the tests
        for toe in ("toes.l", "toes.r"):
            place = self.places[:, NAMES.index(toe)] * SIZE
            place = np.stack([np.interp(times, self.times, line) for line in place.T], 1)
            low = place[:, 1] < place[:, 1].min() + 0.25 * np.ptp(place[:, 1])
            back = -np.gradient(place[:, 2], times)[low]
            speeds.append(np.median(back[back > 0]))
        self.pace = 1 / float(np.mean(speeds))

    def tracks(
        self, joints: Array, string: tuple[Array, Array] | None
    ) -> dict[str, dict[str, Array]]:
        """For each bone what the game needs: turns against its parent, and places that change. With
        `added`, only the difference to the first moment: the client adds it to another clip."""
        found: dict[str, dict[str, Array]] = {}
        for i, name in enumerate(NAMES):
            if i == 0:
                continue
            above = self.turns[:, PARENT[i]].transpose(0, 2, 1)
            if name == "handslot.r" and string is not None:
                if self.added:
                    continue
                turns, places, size = self._string(joints, *string)
                away = np.einsum("tij,tj->ti", above, places - self.places[:, PARENT[i]])
                found[name] = {
                    "rotation": quaternion(above @ turns),
                    "translation": away * SIZE,
                    "scale": np.repeat(size[:, None], 3, 1),
                }
            elif not name.startswith("handslot"):
                turns, places = above @ self.turns[:, i], self.places[:, i]
                if self.added:
                    turns, places = turns[0].T @ turns, joints[i] + places - places[0]
                found[name] = {"rotation": quaternion(turns)}
                if name == "hips":
                    found[name]["translation"] = places * SIZE
        return found

    def _string(self, joints: Array, way: Array, grip: Array) -> tuple[Array, Array, Array]:
        """The middle of the string: in the fingers while they hold it, else straight."""
        left, right = NAMES.index("handslot.l"), NAMES.index("hand.r")
        bow = self.turns[:, left]
        rest = self.places[:, left] + np.einsum(
            "tij,j->ti", bow, joints[NAMES.index("handslot.r")] - joints[left]
        )
        fingers = self.places[:, right] + np.einsum(
            "tij,j->ti", self.turns[:, right], grip - joints[right]
        )
        places = np.where(self.held[:, None], fingers, rest)
        turns = bow.copy()
        for k in np.flatnonzero(self.held):  # the arrow points over the hand with the bow
            now, goal = bow[k] @ way, self.places[k, left] - places[k]
            goal = goal / np.linalg.norm(goal)
            axis = np.cross(now, goal)
            far = np.linalg.norm(axis)
            if far > 1e-6:
                turns[k] = turned(axis, math.asin(min(far, 1.0))) @ bow[k]
        return turns, places, np.where(self.held, 1.0, 0.001)


# ------------------------------------------------------------------------------------------- file


class Store:
    """The numbers of a model file, one field after the other."""

    def __init__(self) -> None:
        self.out, self.views, self.accessors = bytearray(), [], []

    def __call__(self, values: Array, shape: str, limits: bool = False) -> int:
        out = self.out
        out.extend(b"\0" * (-len(out) % 4))
        self.views.append({"buffer": 0, "byteOffset": len(out), "byteLength": values.nbytes})
        out.extend(values.tobytes())
        kind = {np.uint8: 5121, np.uint16: 5123, np.float32: 5126}[values.dtype.type]
        about = {
            "bufferView": len(self.views) - 1,
            "componentType": kind,
            "count": len(values),
            "type": shape,
        }
        if limits:
            about |= {"min": values.min(0).tolist(), "max": values.max(0).tolist()}
        self.accessors.append(about)
        return len(self.accessors) - 1

    def write(self, path: Path, text: dict) -> int:
        out = self.out
        out.extend(b"\0" * (-len(out) % 4))
        text |= {
            "accessors": self.accessors,
            "bufferViews": self.views,
            "buffers": [{"byteLength": len(out)}],
        }
        head = json.dumps(text, separators=(",", ":")).encode()
        head += b" " * (-len(head) % 4)
        path.write_bytes(
            struct.pack("<III", 0x46546C67, 2, 28 + len(head) + len(out))
            + struct.pack("<II", len(head), 0x4E4F534A) + head
            + struct.pack("<II", len(out), 0x004E4942) + bytes(out)
        )  # fmt: skip
        return len(out)


def filmed(films: dict[str, Film], joints: Array, string: tuple | None, store: Store) -> list[dict]:
    animations = []
    for title, film in films.items():
        times = film.times.astype(np.float32).reshape(-1, 1)
        clock = store(times, "SCALAR", True)
        channels, samplers = [], []
        for name, paths in film.tracks(joints, string).items():
            for way, values in paths.items():
                if np.ptp(values, 0).max() < 1e-5:
                    values, when = values[:1], store(times[:1], "SCALAR", True)
                else:
                    when = clock
                samplers.append(
                    {
                        "input": when,
                        "output": store(
                            values.astype(np.float32), "VEC4" if way == "rotation" else "VEC3"
                        ),
                    }
                )
                channels.append(
                    {
                        "sampler": len(samplers) - 1,
                        "target": {"node": NAMES.index(name), "path": way},
                    }
                )
        animations.append({"name": title, "channels": channels, "samplers": samplers})
    return animations


def refilm(path: Path, joints: Array, films: dict[str, Film], string: tuple | None = None) -> str:
    """Gives a finished body other movements. Its shape and its picture stay as they are."""
    raw = path.read_bytes()
    size = struct.unpack("<I", raw[12:16])[0]
    text, data = json.loads(raw[20 : 20 + size]), raw[28 + size :]
    store = Store()

    def moved(index: int) -> int:
        what = text["accessors"][index]
        start = text["bufferViews"][what["bufferView"]].get("byteOffset", 0)
        kind = {5121: np.uint8, 5123: np.uint16, 5126: np.float32}[what["componentType"]]
        wide = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[what["type"]]
        values = np.frombuffer(data, kind, what["count"] * wide, start).reshape(-1, wide)
        return store(values, what["type"], "min" in what)

    piece = text["meshes"][0]["primitives"][0]
    piece["attributes"] = {name: moved(index) for name, index in piece["attributes"].items()}
    piece["indices"] = moved(piece["indices"])
    skin = text["skins"][0]
    skin["inverseBindMatrices"] = moved(skin["inverseBindMatrices"])
    text["animations"] = filmed(films, joints, string, store)
    return f"{path.name}: {len(films)} movements, {store.write(path, text) // 1000} kB"


def export(thing, path: Path, joints: Array, films: dict[str, Film], unflat, string=None) -> str:
    made = thing.data
    made.calc_loop_triangles()
    corners = np.empty(len(made.loop_triangles) * 3, np.int32)
    made.loop_triangles.foreach_get("loops", corners)
    loops = len(made.loops)
    vertex = np.empty(loops, np.int32)
    made.loops.foreach_get("vertex_index", vertex)
    normal = np.empty(loops * 3, np.float32)
    made.corner_normals.foreach_get("vector", normal)
    uv = np.empty(loops * 2, np.float32)
    made.uv_layers.active.data.foreach_get("uv", uv)
    spot = np.empty(len(made.vertices) * 3, np.float32)
    made.vertices.foreach_get("co", spot)
    table = np.zeros((len(made.vertices), len(NAMES)))
    bone = [NAMES.index(g.name) for g in thing.vertex_groups]
    for v in made.vertices:
        for g in v.groups:
            table[v.index, bone[g.group]] += g.weight

    def note(name: str) -> Array:
        values = np.empty(len(made.vertices), np.float32)
        made.attributes[name].data.foreach_get("value", values)
        return values

    inner = np.zeros(len(made.vertices))  # the back of a sheet, see pack
    inner[vertex[uv[::2] > 1.0]] = 1.0
    notes = np.stack([note("metal"), note("glow"), inner, note("swing")], 1)
    order = np.argsort(-table, 1)[:, :4]
    weights = np.take_along_axis(table, order, 1)
    weights /= weights.sum(1, keepdims=True)
    order = np.where(weights > 0, order, 0)
    uv = uv.reshape(-1, 2) % 1.0 * [1, -1] + [0, 1]
    normal = normal.reshape(-1, 3)
    key = np.concatenate([vertex[:, None], (normal * 200).round(), (uv * 8192).round()], 1)
    _, first, index = np.unique(key[corners], axis=0, return_index=True, return_inverse=True)
    pick = corners[first]
    f32 = np.float32
    rows = {
        "POSITION": (unflat(spot.reshape(-1, 3))[vertex[pick]] * SIZE).astype(f32),
        "NORMAL": unflat(normal[pick]).astype(f32),
        "TEXCOORD_0": uv[pick].astype(f32),
        "JOINTS_0": order[vertex[pick]].astype(np.uint8),
        "WEIGHTS_0": weights[vertex[pick]].astype(f32),
        "COLOR_0": np.clip(notes[vertex[pick]], 0, 1).astype(f32),
    }
    store = Store()
    shapes = {"POSITION": "VEC3", "NORMAL": "VEC3", "TEXCOORD_0": "VEC2"}
    piece = {
        "attributes": {
            k: store(v, shapes.get(k, "VEC4"), k == "POSITION") for k, v in rows.items()
        },
        "indices": store(index.reshape(-1, 1).astype(np.uint16), "SCALAR"),
    }
    unbind = np.tile(np.eye(4, dtype=f32), (len(NAMES), 1, 1))
    unbind[:, 3, :3] = -joints * SIZE  # columns first, as the format wants it
    nodes = []
    for i, name in enumerate(NAMES):
        away = (joints[i] - joints[PARENT[i]] if i else joints[i]) * SIZE
        node = {"name": name, "translation": away.round(5).tolist()}
        children = [k for k, p in enumerate(PARENT) if p == i]
        nodes.append(node | ({"children": children} if children else {}))
    nodes.append({"name": "Body", "mesh": 0, "skin": 0})
    text = {
        "asset": {"version": "2.0", "generator": "NEXUS art/figure.py"},
        "scene": 0,
        "scenes": [{"nodes": [0, len(nodes) - 1]}],
        "nodes": nodes,
        "meshes": [{"name": path.stem, "primitives": [piece]}],
        "skins": [
            {
                "joints": list(range(len(NAMES))),
                "inverseBindMatrices": store(unbind.reshape(-1, 16), "MAT4"),
            }
        ],
        "animations": filmed(films, joints, string, store),
    }
    size = store.write(path, text)
    return f"{path.name}: {len(corners) // 3} triangles, {len(pick)} points, {size // 1000} kB"


__all__ = [
    "BONES",
    "Film",
    "Vector",
    "drop_hidden",
    "export",
    "one_mesh",
    "pack",
    "painted",
    "refilm",
    "sky",
]
