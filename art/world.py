"""Paints the world of a map.

blender -b --python world.py -- OUT.exr [--map threes] [--at X Y WIDE HIGH] [--fine N] [--samples N]

OUT.exr holds light and positions of a piece of the picture. compose.py makes the finished files.
"""

import argparse
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import bpy
import forge
import numpy as np
import place

PICTURE = place.PICTURE  # its middle and size, in the plane that the camera looks at
SUN = np.array([-0.62, -0.50, 0.86])  # where the sun stands


def light(strength: float = 4.6) -> None:
    from mathutils import Vector

    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy, sun.color, sun.angle = strength, (1.0, 0.86, 0.68), math.radians(1.2)
    thing = bpy.data.objects.new("sun", sun)
    thing.rotation_euler = Vector(SUN).to_track_quat("Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(thing)
    world = bpy.data.worlds.new("sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    where, part, ramp = (
        nodes.new("ShaderNodeTexCoord"),
        nodes.new("ShaderNodeSeparateXYZ"),
        nodes.new("ShaderNodeValToRGB"),
    )
    links.new(where.outputs["Generated"], part.inputs[0])
    links.new(part.outputs["Z"], ramp.inputs[0])
    ramp.color_ramp.elements[0].color = (0.50, 0.52, 0.55, 1)
    ramp.color_ramp.elements[1].color = (0.16, 0.30, 0.62, 1)
    links.new(ramp.outputs[0], nodes["Background"].inputs[0])
    nodes["Background"].inputs[1].default_value = 0.95


def pieces_of(ruined: bool) -> list[tuple[float, float, float, float]]:
    """The whole picture, or what changes in it when a building falls."""
    if ruined:
        return place.ruins()
    x, y, wide, high = PICTURE
    columns, rows = place.TILES
    return [
        (
            x + ((i + 0.5) / columns - 0.5) * wide,
            y + ((j + 0.5) / rows - 0.5) * high,
            wide / columns + 1,
            high / rows + 1,
        )
        for j in range(rows)
        for i in range(columns)
    ]


def tiles(order: argparse.Namespace) -> None:
    """Pieces that overlap by one unit. What is there already is not rendered again."""
    order.out.mkdir(parents=True, exist_ok=True)
    pieces = pieces_of(order.ruined)
    for i in part_of(order):
        x, y, wide, high = pieces[i]
        out = order.out / f"{'ruin' if order.ruined else 'piece'}_{i:02d}.exr"
        if not out.exists():
            forge.shoot(out.with_suffix(".part.exr"), (x, y), (wide, high), order.fine)
            out.with_suffix(".part.exr").rename(out)
            print("piece", i, flush=True)
    if not order.ruined and not order.part:
        sunlight(order.out / "sun.exr")


def part_of(order: argparse.Namespace) -> list[int]:
    """The pieces that this run renders. Neighbours come together, so that it builds only a part."""
    many = len(pieces_of(order.ruined))
    if not order.part:
        return list(range(many))
    columns = place.TILES[0]
    by_block = (lambda i: i) if order.ruined else lambda i: (i // columns // 3, i % columns // 2, i)
    which, parts = order.part
    return sorted(range(many), key=by_block)[which * many // parts : (which + 1) * many // parts]


def sunlight(out: Path) -> None:
    """How much sun reaches the ground where units walk, for the light on them."""
    scene = bpy.context.scene
    for thing in scene.objects:
        thing.visible_camera = False
        if thing.type == "LIGHT" and thing.data.type == "POINT":
            thing.hide_render = True
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.0
    scene.cycles.max_bounces = 0
    white = bpy.data.materials.new("white")
    white.use_nodes = True
    white.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (1, 1, 1, 1)
    white.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0
    x, y = place.FIELD + [8.0, 4.0]
    points = np.array([[-x, -y, 0.12], [x, -y, 0.12], [x, y, 0.12], [-x, y, 0.12]])
    forge.mesh("sheet", points, np.array([[0, 1, 2, 3]]), white, soft=False)
    forge.shoot(out, PICTURE[:2], PICTURE[2:], 10)


def main() -> None:
    read = argparse.ArgumentParser()
    read.add_argument("out", type=Path)
    read.add_argument("--map", choices=("duel", "threes"), help="see place.py, which reads it")
    read.add_argument("--at", type=float, nargs=4, action="append", help="a piece of the picture")
    read.add_argument("--fine", type=float, default=12)
    read.add_argument(
        "--tiles", action="store_true", help="the whole picture in pieces, into the folder OUT"
    )
    read.add_argument("--part", type=int, nargs=2, help="K N: only part K of N, with less memory")
    read.add_argument("--sun", action="store_true", help="only the sunlight on the ground")
    read.add_argument("--ruined", action="store_true", help="after towers and nexus have fallen")
    read.add_argument("--samples", type=int, default=24)
    read.add_argument("--threads", type=int, default=12)
    read.add_argument("--crowd", type=float, default=1.0)
    read.add_argument("--relief", type=float, default=0.05)
    order = read.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    start = time.time()
    forge.studio(order.threads, order.samples)
    if order.tiles and order.part:
        forge.VIEW += [pieces_of(order.ruined)[i] for i in part_of(order)]
    import land

    land.build(order.relief, order.crowd, order.ruined)
    light()
    print(f"built in {time.time() - start:.0f} s")
    if order.sun:
        return sunlight(order.out / "sun.exr")
    if order.tiles:
        return tiles(order)
    pieces = order.at or [(*PICTURE,)]
    for i, (x, y, wide, high) in enumerate(pieces):
        out = order.out if len(pieces) == 1 else order.out.with_stem(f"{order.out.stem}_{i}")
        forge.shoot(out, (x, y), (wide, high), order.fine)
    print(f"done after {time.time() - start:.0f} s")


if __name__ == "__main__":
    main()
