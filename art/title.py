"""The title picture: the three heroes before the castle of blue, late in the day.

blender -b --factory-startup --python art/title.py -- OUT.png CHARACTERS [--wide 1920] [--alone]

`CHARACTERS` is a folder with the finished models and their pictures, see people.py. Baked with 2048
pixels instead of the 1024 of the game they stand a look from this close. `--alone` leaves the world
away, to try poses in seconds.
"""

import argparse
import math
import sys
from pathlib import Path

import bpy
import numpy as np
import OpenImageIO as oiio
from mathutils import Euler, Vector

sys.path.insert(0, str(Path(__file__).parent))
import forge
from compose import LUMA, blur, read, write

EYE, TARGET, LENS = (-31.2, -4.6, 1.15), (-27.2, 13.0, 5.5), 30.0
SUN = (-0.55, -0.72, 0.62)  # over the left shoulder of whoever looks: warm light on every face
# Who, how far to the right of the middle and how far away, turned by how many degrees from the
# look at the camera to the right, size in the game, clip and its share.
CAST = [
    ("bastion", (0.45, 6.4), -32.0, 1.3, "cheer", 0.48),
    ("kestrel", (-1.75, 5.9), -37.0, 1.2, "attack", 0.05),
    ("willow", (1.95, 6.1), -10.0, 1.16, "cheer", 0.4),
]
BLUE = (0.02, 0.13, 0.42)
FONT = Path(__file__).parent.parent / "godot_client/assets/fonts/Cinzel.ttf"


def skin(who: str, folder: Path) -> bpy.types.Material:
    """What person.gdshader does, for a renderer that knows real light."""
    made = bpy.data.materials.new(who)
    made.use_nodes = True
    nodes, links = made.node_tree.nodes, made.node_tree.links
    body = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    # What looks like transparency is the share of the team's colour: nothing may be darkened by it.
    apart = oiio.ImageSpec()
    apart.attribute("oiio:UnassociatedAlpha", 1)
    file = oiio.ImageInput.open(str(folder / f"{who}.webp"), apart)
    pixels = file.read_image(oiio.FLOAT)[::-1]
    share = np.repeat(pixels[..., 3:], 3, 2)
    picture, team = (nodes.new("ShaderNodeTexImage") for _ in range(2))
    for node, part, space in ((picture, pixels[..., :3], "sRGB"), (team, share, "Non-Color")):
        node.image = bpy.data.images.new(who, pixels.shape[1], pixels.shape[0])
        node.image.colorspace_settings.name = space
        node.image.pixels.foreach_set(np.dstack([part, np.ones_like(part[..., :1])]).ravel())
        node.image.pack()
    grey = nodes.new("ShaderNodeRGBToBW")
    links.new(picture.outputs[0], grey.inputs[0])
    dyed = nodes.new("ShaderNodeMix")
    dyed.data_type = "RGBA"
    dyed.inputs[6].default_value = (0, 0, 0, 1)
    dyed.inputs[7].default_value = (*(2.2 * c for c in BLUE), 1)
    links.new(grey.outputs[0], dyed.inputs[0])
    cloth = nodes.new("ShaderNodeMix")
    cloth.data_type = "RGBA"
    links.new(team.outputs[0], cloth.inputs[0])
    links.new(picture.outputs[0], cloth.inputs[6])
    links.new(dyed.outputs[2], cloth.inputs[7])
    links.new(cloth.outputs[2], body.inputs["Base Color"])
    marks, parts = nodes.new("ShaderNodeVertexColor"), nodes.new("ShaderNodeSeparateColor")
    links.new(marks.outputs[0], parts.inputs[0])
    links.new(parts.outputs[0], body.inputs["Metallic"])
    rough = nodes.new("ShaderNodeMapRange")
    rough.inputs[3].default_value, rough.inputs[4].default_value = 0.72, 0.34
    links.new(parts.outputs[0], rough.inputs[0])
    links.new(rough.outputs[0], body.inputs["Roughness"])
    links.new(cloth.outputs[2], body.inputs["Emission Color"])
    glow = nodes.new("ShaderNodeMath")
    glow.operation = "MULTIPLY"
    glow.inputs[1].default_value = 6.0
    links.new(parts.outputs[1], glow.inputs[0])
    links.new(glow.outputs[0], body.inputs["Emission Strength"])
    return made


def stand(who: str, at: tuple[float, float], turn: float, size: float, clip: str, share: float,
          folder: Path) -> None:  # fmt: skip
    """One hero, stopped in the middle of a movement."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(folder / f"{who}.glb"))
    new = [o for o in bpy.data.objects if o not in before]
    bones = next(o for o in new if o.type == "ARMATURE")
    for o in new:
        if o.type == "MESH":
            o.data.materials.clear()
            o.data.materials.append(skin(who, folder))
            o.data.color_attributes.render_color_index = 0
    for track in [*bones.animation_data.nla_tracks]:
        if track.name == clip or track.strips[0].action.name.startswith(clip):
            action = track.strips[0].action
        track.mute = True
    bones.animation_data.action = action
    first, last = action.frame_range
    frame = first + share * (last - first)
    bones["pose"] = frame
    root = bpy.data.objects.new(who, None)
    bpy.context.scene.collection.objects.link(root)
    for o in new:
        if o.parent is None:
            o.parent = root
    root.location, root.scale = (*at, 0.02), (size,) * 3
    root.rotation_euler = Euler((0, 0, math.radians(turn)))
    bpy.context.scene.frame_set(int(frame), subframe=frame % 1)
    # The next hero needs another frame: keep this pose without the clip.
    pose = [(b, b.matrix_basis.copy()) for b in bones.pose.bones]
    bones.animation_data_clear()
    for bone, basis in pose:
        bone.matrix_basis = basis


def name(camera: bpy.types.Object, far: float, up: float, wide: float) -> None:
    """The name of the game in gold, `far` away and as wide as this share of the picture."""
    letters = bpy.data.curves.new("name", "FONT")
    letters.body, letters.font = "NEXUS", bpy.data.fonts.load(str(FONT))
    letters.align_x, letters.space_character = "CENTER", 1.12
    letters.offset, letters.extrude = 0.008, 0.05  # the plain weight of the font is thin
    letters.bevel_depth, letters.bevel_resolution = 0.012, 3
    gold = bpy.data.materials.new("gold")
    gold.use_nodes = True
    body = next(n for n in gold.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    body.inputs["Base Color"].default_value = (1.0, 0.70, 0.32, 1)
    body.inputs["Metallic"].default_value, body.inputs["Roughness"].default_value = 1.0, 0.3
    letters.materials.append(gold)
    sign = bpy.data.objects.new("name", letters)
    bpy.context.scene.collection.objects.link(sign)
    bpy.context.view_layer.update()
    sign.scale = (wide * far * 36.0 / LENS / sign.dimensions.x,) * 3
    turn = camera.rotation_euler.to_matrix()
    sign.location = camera.location + turn @ Vector((0, up * far * 36.0 / LENS, -far))
    sign.rotation_euler = camera.rotation_euler
    sign.visible_shadow = False


def spark(at: Vector, half: tuple[float, float, float], color: tuple[float, float, float],
          strength: float, along: Vector | None = None) -> None:  # fmt: skip
    """A small body of light."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, location=at, scale=half)
    ball = bpy.context.object
    if along:
        ball.rotation_euler = along.to_track_quat("X", "Z").to_euler()
    light = bpy.data.materials.new("spark")
    light.use_nodes = True
    body = next(n for n in light.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    body.inputs["Base Color"].default_value = (0, 0, 0, 1)
    body.inputs["Emission Color"].default_value = (*color, 1)
    body.inputs["Emission Strength"].default_value = strength
    ball.data.materials.append(light)


def sparks(camera: bpy.types.Object) -> None:
    """The arrow is about to fly, and there is something in the air."""
    bpy.context.view_layer.update()
    bones = next(o for o in bpy.data.objects["kestrel"].children_recursive if o.type == "ARMATURE")
    string, bow = (
        bones.matrix_world @ bones.pose.bones[f"handslot.{side}"].head for side in ("r", "l")
    )
    way = (bow - string).normalized()
    tip = string + way * 0.96 * CAST[1][3] * 1.75
    spark(tip, (0.16, 0.022, 0.022), (0.25, 0.65, 1.0), 40, way)
    lamp = bpy.data.lights.new("arrow", "POINT")
    lamp.energy, lamp.color, lamp.shadow_soft_size = 25, (0.35, 0.7, 1.0), 0.1
    glow = bpy.data.objects.new("arrow", lamp)
    glow.location = tip + Vector((0, -0.3, 0))
    bpy.context.scene.collection.objects.link(glow)
    chance, turn = np.random.default_rng(3), camera.matrix_world
    for _ in range(70):
        far = chance.uniform(2.5, 11)
        place = Vector((chance.uniform(-0.6, 0.6) * far, chance.uniform(-0.33, 0.12) * far, -far))
        size = 0.0022 * far * chance.uniform(0.4, 1.0)
        spark(turn @ place, (size,) * 3, (1.0, 0.62, 0.22), 14)


def sky(camera: bpy.types.Object) -> None:
    """A warm low sun, clouds that catch it, and a soft lamp beside the camera for the faces."""
    fill = bpy.data.lights.new("fill", "AREA")
    fill.energy, fill.size, fill.color = 330, 2.5, (1.0, 0.86, 0.70)
    soft = bpy.data.objects.new("fill", fill)
    soft.location = camera.matrix_world @ Vector((-3.0, 1.6, 0.5))
    soft.rotation_euler = (
        (soft.location - camera.matrix_world @ Vector((0, 0, -6)))
        .to_track_quat("Z", "Y")
        .to_euler()
    )
    bpy.context.scene.collection.objects.link(soft)
    lamp = bpy.data.lights.new("sun", "SUN")
    lamp.energy, lamp.color, lamp.angle = 5.5, (1.0, 0.74, 0.46), math.radians(1.0)
    sun = bpy.data.objects.new("sun", lamp)
    sun.rotation_euler = Vector(SUN).to_track_quat("Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(sun)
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
    low, middle, high = (0.95, 0.62, 0.40), (0.55, 0.52, 0.62), (0.10, 0.19, 0.42)
    stops = [(0.0, low), (0.16, middle), (0.55, high)]
    ramp.color_ramp.elements.new(0.5)
    for stop, (place, color) in zip(ramp.color_ramp.elements, stops, strict=True):
        stop.position, stop.color = place, (*color, 1)
    # Clouds lie flat: seen towards the horizon they are closer together.
    flat = nodes.new("ShaderNodeMapping")
    flat.inputs["Scale"].default_value = (1.6, 1.6, 5.0)
    links.new(where.outputs["Generated"], flat.inputs[0])
    puffs = nodes.new("ShaderNodeTexNoise")
    puffs.inputs["Scale"].default_value, puffs.inputs["Detail"].default_value = 1.7, 9.0
    puffs.inputs["Roughness"].default_value = 0.58
    links.new(flat.outputs[0], puffs.inputs["Vector"])
    some = nodes.new("ShaderNodeMapRange")
    some.inputs[1].default_value, some.inputs[2].default_value = 0.50, 0.72
    links.new(puffs.outputs[0], some.inputs[0])
    both = nodes.new("ShaderNodeMix")
    both.data_type = "RGBA"
    both.inputs[7].default_value = (1.0, 0.72, 0.55, 1)
    links.new(some.outputs[0], both.inputs[0])
    links.new(ramp.outputs[0], both.inputs[6])
    links.new(both.outputs[2], nodes["Background"].inputs[0])
    nodes["Background"].inputs[1].default_value = 0.8


def develop(light: np.ndarray, spot: np.ndarray) -> np.ndarray:
    """Air between what is near and far, a glow around bright things, and the colours of film."""
    wide = light.shape[1]
    far = np.linalg.norm(spot - np.array(EYE, np.float32), axis=-1, keepdims=True)
    land = np.abs(spot).sum(-1, keepdims=True) > 0  # the sky is nowhere
    haze = land * (1 - np.exp(-np.maximum(far - 9.0, 0) * 0.008))
    haze = blur(haze[..., 0], 1 + wide // 1500)[
        ..., None
    ]  # places have hard edges, leaves have not
    light = light * (1 - haze) + np.array([0.80, 0.62, 0.55], np.float32) * haze
    glow = np.maximum(light - 1.1, 0)
    for share, reach in ((0.30, wide // 300), (0.22, wide // 90), (0.14, wide // 30)):
        light = light + share * np.stack([blur(glow[..., c], max(reach, 1)) for c in range(3)], -1)
    x = np.maximum(light * 0.9, 0)
    luma = (x * LUMA).sum(-1, keepdims=True)
    x = np.maximum(luma + (x - luma) * 1.15, 0)
    y = np.clip((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0, 1) ** (1 / 2.2)
    down, across = np.meshgrid(*(np.linspace(-1, 1, n) for n in y.shape[:2]), indexing="ij")
    return y * (1 - 0.30 * np.clip(np.hypot(across, down) - 0.55, 0, 1)[..., None])


def main() -> None:
    asks = argparse.ArgumentParser()
    asks.add_argument("out", type=Path)
    asks.add_argument("characters", type=Path)
    asks.add_argument("--wide", type=int, default=1920)
    asks.add_argument("--samples", type=int, default=64)
    asks.add_argument("--threads", type=int, default=11)
    asks.add_argument("--relief", type=float, default=0.05)
    asks.add_argument("--alone", action="store_true")
    asks.add_argument("--pose", nargs=4, action="append", default=[], help="WHO CLIP SHARE TURN")
    order = asks.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    forge.studio(order.threads, order.samples)
    if order.alone:
        bpy.ops.mesh.primitive_plane_add(size=200)
    else:
        import land

        forge.VIEW += [(-9.0, -11.0, 34.0, 40.0)]
        land.build(order.relief, 1.0)
    poses = {who: (clip, float(share), float(turn)) for who, clip, share, turn in order.pose}
    scene = bpy.context.scene
    camera = scene.camera
    camera.data.type, camera.data.lens = "PERSP", LENS
    camera.location = EYE
    camera.rotation_euler = (Vector(TARGET) - Vector(EYE)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    sky(camera)
    ahead = Vector(TARGET).to_2d() - Vector(EYE).to_2d()
    ahead.normalize()
    yaw = math.degrees(math.atan2(ahead.y, ahead.x)) - 90
    for who, (side, far), turn, size, clip, share in CAST:
        clip, share, turn = poses.get(who, (clip, share, turn))
        at = Vector(EYE).to_2d() + ahead * far + Vector((ahead.y, -ahead.x)) * side
        stand(who, tuple(at), yaw + turn, size, clip, share, order.characters)
    sparks(camera)
    name(camera, 9.0, 0.175, 0.42)
    camera.data.dof.use_dof, camera.data.dof.aperture_fstop = True, 1.4
    camera.data.dof.focus_distance = 6.1
    scene.render.resolution_x, scene.render.resolution_y = order.wide, order.wide * 9 // 16
    light = order.out.with_suffix(".exr")
    scene.render.filepath = str(light)
    bpy.ops.render.render(write_still=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)  # to have room for the rest
    found = read(light)
    write(order.out, develop(found["Combined"][..., :3], found["Position"]))
    print("title done")


if __name__ == "__main__":
    main()
