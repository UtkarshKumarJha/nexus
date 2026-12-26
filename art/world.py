"""Paints the world of the 1v1 map.

blender -b --python world.py -- OUT.exr [--at X Y WIDE HIGH] [--fine N] [--samples N]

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


def main() -> None:
    read = argparse.ArgumentParser()
    read.add_argument("out", type=Path)
    read.add_argument("--at", type=float, nargs=4, default=(0, 3, 84, 64))
    read.add_argument("--fine", type=float, default=12)
    read.add_argument("--samples", type=int, default=24)
    read.add_argument("--threads", type=int, default=12)
    read.add_argument("--crowd", type=float, default=1.0)
    read.add_argument("--relief", type=float, default=0.05)
    order = read.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    start = time.time()
    forge.studio(order.threads, order.samples)
    import land

    land.build(order.relief, order.crowd)
    light()
    print(f"built in {time.time() - start:.0f} s")
    forge.shoot(order.out, tuple(order.at[:2]), tuple(order.at[2:]), order.fine)
    print(f"done after {time.time() - start:.0f} s")


main()
