"""The pictures on the buttons of abilities: twelve small scenes, each with its own light.

blender -b --factory-startup --python art/icons.py -- godot_client/assets/panels [NAME ...]

With names it only shows those, in tries.webp. `Nexus` alone is the sign of the game itself, in
icon.webp, and `Crest` what the winner gets, in crest_0.webp for blue and crest_1.webp for red.
"""

import math
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))

import forge
from compose import blur, read
from finish import save, smaller
from forge import Array, fbm, mix, smooth

SIDE = 128  # pixels of a button in the sheet
FINE = 2  # it is painted this much larger
ROOM = 2.5  # world units that a button shows
COLUMNS = 4
FRONT = np.array([0.0, -1.0, 0.0])  # towards the camera; x is to the right and z upwards


# ----------------------------------------------------------------------------------------- pieces


def stuff(colour, rough=0.45, metal=0.0, glow=0.0):
    made = bpy.data.materials.new("stuff")
    made.use_nodes = True
    body = made.node_tree.nodes["Principled BSDF"]
    body.inputs["Base Color"].default_value = (*colour, 1)
    body.inputs["Roughness"].default_value = rough
    body.inputs["Metallic"].default_value = metal
    body.inputs["Emission Color"].default_value = (*colour, 1)
    body.inputs["Emission Strength"].default_value = glow
    return made


def steel():
    return stuff((0.55, 0.60, 0.68), 0.26, 1.0)


def gold():
    return stuff((0.85, 0.56, 0.20), 0.30, 1.0)


def wood():
    return stuff((0.16, 0.085, 0.04), 0.6)


def pipe(path, radius, paint, sides=12, flat=None):
    path = np.asarray(path, float)
    points, faces, _ = forge.tube(path, np.broadcast_to(radius, len(path)), sides, flat)
    return forge.mesh("pipe", points, faces, paint)


def streak(start, end, radius, paint, bend=0.0):
    """A line of light that is thin at both ends."""
    t = np.linspace(0, 1, 24)[:, None]
    start, end = np.asarray(start, float), np.asarray(end, float)
    side = np.cross(end - start, FRONT)
    path = start + (end - start) * t + side * bend * np.sin(math.pi * t)
    return pipe(path, radius * np.sin(math.pi * np.clip(t[:, 0], 0.02, 0.98)) ** 0.7, paint, 8)


def ring(middle, radius, thick, paint, tilt=0.0, wobble=None):
    turn = np.linspace(0, math.tau, 97)
    far = radius * (1 + (wobble(turn) if wobble else 0))
    flat = np.stack(
        [far * np.cos(turn), far * np.sin(turn) * math.sin(tilt), far * np.sin(turn)], 1
    )
    flat[:, 2] *= math.cos(tilt)
    return pipe(np.asarray(middle) + flat, thick, paint, 10)


def block(middle, half, paint, turn=0.0, cut=0.04):
    bpy.ops.mesh.primitive_cube_add(size=2, location=middle, rotation=(0, -turn, 0))
    made = bpy.context.object
    made.scale = half
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    edge = made.modifiers.new("edge", "BEVEL")
    edge.width, edge.segments = cut, 2
    made.data.materials.append(paint)
    return made


def leaf(root, tip, wide, paint, cup=0.12, rib=None, full=0.42):
    """A leaf, a petal or a feather that looks at the camera. `full` is where it is widest."""
    root, tip = np.asarray(root, float), np.asarray(tip, float)
    along, long = tip - root, np.linalg.norm(tip - root)
    aside = np.cross(along / long, FRONT)
    t = np.linspace(0, 1, 19)
    shape = np.where(
        t < full, np.sin(t / full * math.pi / 2), np.cos((t - full) / (1 - full) * math.pi / 2)
    )
    shape = np.maximum(shape, 0.02) ** 0.8 * wide
    across = np.linspace(-1, 1, 9)
    points = root + along * t[:, None, None] + aside * (shape[:, None] * across)[..., None]
    lift = cup * long * (0.8 * np.abs(across) ** 1.5 + 0.9 * (t[:, None] - 0.5) ** 2)
    points = points + FRONT * lift[..., None]
    made = forge.mesh("leaf", points.reshape(-1, 3), forge.squares(19, 9), paint)
    if rib:
        middle = (
            root + along * t[:, None] + FRONT * (cup * long * 0.9 * (t[:, None] - 0.5) ** 2 + 0.012)
        )
        pipe(middle[:-1], np.linspace(0.022, 0.006, 18), rib, 6)
    return made


def spear(tail, tip, size=1.0, blade=None, shaft=None):
    """Its blade has four faces, so that one of them always catches the light."""
    tail, tip = np.asarray(tail, float), np.asarray(tip, float)
    along = (tip - tail) / np.linalg.norm(tip - tail)
    aside = np.cross(along, FRONT)
    aside /= np.linalg.norm(aside)
    out = np.cross(aside, along)
    rows = [
        (0, 0.05, 0.05),
        (0.10, 0.07, 0.06),
        (0.17, 0.21, 0.07),
        (0.32, 0.17, 0.07),
        (0.80, 0.002, 0.002),
    ]
    neck = tip - along * 0.80 * size
    points = [
        neck + (along * s + aside * w * x + out * d * y) * size
        for s, w, d in rows
        for x, y in ((1, 0), (0, 1), (-1, 0), (0, -1))
    ]
    forge.mesh(
        "blade", np.array(points), forge.squares(5, 4, ring=True), blade or steel(), soft=False
    )
    pipe([tail, neck + along * 0.05 * size], 0.045 * size, shaft or wood())
    for d in (-0.02, -0.10, -0.18):
        at = neck + along * d * size
        pipe([at - along * 0.022 * size, at + along * 0.022 * size], 0.072 * size, gold())


def rock(seed, middle, size, paint, turn=0.0):
    made = forge.rock("rock", seed, paint, detail=5, cuts=14, flat=0.9)
    bpy.context.scene.collection.objects.link(made)
    made.location, made.scale, made.rotation_euler = (
        middle,
        (size,) * 3,
        (turn, turn * 0.7, turn * 1.3),
    )
    return made


# ----------------------------------------------------------------------------------------- scenes


def lance():
    light = stuff((0.18, 0.60, 1.0), glow=5)
    spear((-1.25, 0.7, -1.25), (1.05, -0.7, 1.05), 1.55, stuff((0.45, 0.62, 0.85), 0.2, 1.0))
    for off, long in ((0.30, 0.9), (-0.30, 0.9), (0.52, 0.55), (-0.52, 0.55)):
        side = np.array([off, 0, -off]) * 0.707
        streak(
            side + [-0.95 * long - 0.2, 0.3, -0.95 * long - 0.2],
            side + [0.35 * long, -0.2, 0.35 * long],
            0.035,
            light,
        )
    for size, turn in ((0.30, 0.25), (0.20, 0.55)):  # rings of wind that it has gone through
        middle = np.array([turn - 0.62, 0.0, turn - 0.62])
        angle = np.linspace(0, math.tau, 49)
        flat = np.cos(angle)[:, None] * np.array([0.707, 0, -0.707]) + 0.32 * np.sin(angle)[
            :, None
        ] * np.array([0.707, 0, 0.707])
        pipe(middle + flat * size * 1.5, 0.020, light, 8)


def slipstep():
    blue, tan, brown = (
        stuff((0.05, 0.20, 0.50)),
        stuff((0.60, 0.36, 0.16)),
        stuff((0.16, 0.09, 0.05)),
    )
    bone, light = stuff((0.8, 0.72, 0.55)), stuff((0.55, 0.85, 1.0), glow=4)
    root = np.array([-0.45, 0, -0.62])
    for count, long, wide, paint, near, low, high in (
        (9, 1.75, 0.15, blue, 0.0, 6, 84),
        (8, 1.22, 0.14, brown, -0.10, 8, 88),
        (7, 0.80, 0.14, tan, -0.2, 8, 95),
    ):
        for k, turn in enumerate(np.radians(np.linspace(low, high, count))):
            way = np.array([math.cos(turn), 0, math.sin(turn)])
            start = root + way * 0.16 + [0, near - 0.012 * k, 0]
            leaf(
                start,
                start + way * long * (0.80 + 0.20 * math.sin(turn * 1.4)),
                wide,
                paint,
                0.05,
                bone,
                0.62,
            )
    for z, long in ((-0.80, 1.0), (-0.45, 0.7), (0.05, 0.62), (0.55, 0.6), (-1.02, 0.6)):
        streak((-1.25, -0.5, z), (-1.25 + long, -0.5, z + 0.10), 0.032, light, 0.05)


def lancefall():
    light, hot = stuff((0.18, 0.60, 1.0), glow=5), stuff((1.0, 0.62, 0.18), glow=5)
    for x, low, size, y in (
        (0.05, -0.80, 1.05, -0.4),
        (-0.72, -0.35, 0.8, 0.3),
        (0.76, -0.25, 0.8, 0.3),
    ):
        spear((x + 0.22, y, low + 2.2), (x, y, low), size)
        for off in (-0.17, 0.17):
            streak(
                (x + off * size + 0.06, y, low + 0.55),
                (x + off * size + 0.24, y, low + 1.75),
                0.03,
                light,
            )
    for far, thick in ((0.42, 0.030), (0.78, 0.022)):
        ring((0.05, -0.3, -0.86), far, thick, hot, tilt=1.22)
    for k in range(9):
        turn = math.pi * (k + 0.5) / 9
        way = np.array([math.cos(turn), -0.2, 0.55 * math.sin(turn) + 0.05])
        streak(
            [0.05, -0.5, -0.84] + way * 0.16,
            [0.05, -0.5, -0.84] + way * (0.5 + 0.2 * (k % 2)),
            0.028,
            hot,
        )


def quake():
    stone = forge.paint("rock", bump=0.03)
    hot = stuff((1.0, 0.30, 0.03), glow=6)
    chance = np.random.default_rng(4)
    turn = 0.42
    along, up = (
        np.array([math.cos(turn), 0, math.sin(turn)]),
        np.array([-math.sin(turn), 0, math.cos(turn)]),
    )
    head = np.array([-0.12, 0, 0.02])
    block(head, (0.44, 0.40, 0.62), stuff((0.16, 0.16, 0.19), 0.6), turn, 0.07)
    for d in (-0.52, 0.52):
        block(head + up * d, (0.50, 0.46, 0.13), steel(), turn, 0.04)
    block(head, (0.475, 0.435, 0.09), gold(), turn, 0.03)
    pipe([head + along * 0.4, head + along * 1.7], 0.085, wood())
    pipe([head + along * 0.40, head + along * 0.55], 0.15, gold())
    floor = np.array([[-4, -2, -0.72], [4, -2, -0.72], [4, 1.2, -0.72], [-4, 1.2, -0.72]])
    dark = stuff((0.035, 0.026, 0.022), 0.9)
    ground = forge.mesh("ground", floor, np.array([[0, 1, 2, 3]]), dark)
    ground.rotation_euler = (0.32, 0, 0)
    for k in range(11):
        way = math.tau * k / 11 + chance.uniform(-0.2, 0.2)
        at, path = np.array([0.22, -0.30]), []
        for _ in range(7):
            path.append([at[0], at[1], -0.70 + 0.31 * at[1]])
            way += chance.normal(0, 0.35)
            at = at + 0.2 * np.array([math.cos(way), math.sin(way)])
        pipe(path, np.linspace(0.05, 0.008, 7), hot, 6)
    for k in range(10):
        side = chance.uniform(-1.1, 1.1)
        rock(
            k,
            (side, -0.7, -0.62 + 0.5 * chance.random() * (1.2 - abs(side))),
            chance.uniform(0.05, 0.13),
            stone,
            k,
        )


def bulwark():
    blue, trim, light = (
        stuff((0.025, 0.10, 0.32), 0.3, 0.5),
        gold(),
        stuff((0.25, 0.62, 1.0), glow=5),
    )
    z = np.linspace(-1.05, 0.72, 25)
    half = 0.80 * np.clip((z + 1.12) / 0.75, 0, 1) ** 0.55
    across = np.linspace(-1, 1, 17)
    x = half[:, None] * across
    points = np.stack(
        [x, -0.42 + 0.55 * x**2 - 0.05 * np.abs(across) ** 0.5, np.repeat(z[:, None], 17, 1)], -1
    )
    forge.mesh("plate", points.reshape(-1, 3), forge.squares(25, 17), blue)
    edge = np.concatenate([points[::-1, 0], points[1:, -1]])
    pipe(edge, 0.062, trim)
    pipe(points[-1], 0.062, trim)
    for k in range(4):  # battlements
        x0 = -0.60 + 0.40 * k
        block((x0, -0.42 + 0.55 * x0**2, 0.86), (0.125, 0.06, 0.13), trim, 0, 0.025)
    pipe([[0, -0.50, -1.0], [0, -0.52, 0.70]], 0.045, trim)
    pipe([[x, -0.49 + 0.55 * x * x, 0.10] for x in np.linspace(-0.78, 0.78, 15)], 0.045, trim)
    gem, faces = forge.ball(1)
    forge.mesh(
        "gem",
        gem * [0.20, 0.13, 0.26] + [0, -0.58, 0.10],
        faces,
        stuff((0.25, 0.65, 1.0), 0.1, 0, 2.2),
        soft=False,
    )
    ring((0, -0.60, 0.10), 0.27, 0.045, trim)
    for far, thick in ((1.10, 0.035), (1.19, 0.014)):
        ring((0, 0.4, -0.02), far, thick, light)


def avalanche():
    stone = forge.paint("rock", bump=0.05)
    hot = stuff((1.0, 0.42, 0.10), glow=5)
    down = np.array([-0.5, 0, -0.86])
    for seed, middle, size in (
        (3, (-0.12, -0.4, -0.28), 0.92),
        (8, (0.78, 0.3, 0.42), 0.46),
        (12, (-0.78, 0.5, 0.62), 0.40),
        (15, (0.72, 0.1, -0.72), 0.28),
    ):
        rock(seed, middle, size, stone, seed)
        for off, long in ((-0.62, 1.0), (0.05, 1.5), (0.66, 1.1)):
            start = (
                np.array(middle)
                + np.array([0.86, 0, -0.5]) * off * size
                - down * size * 0.35
                + [0, 0.5, 0]
            )
            streak(start, start - down * (0.5 + size) * long, 0.03 * size + 0.012, hot)
    for k in range(9):
        rock(20 + k, (1.0 - 0.25 * k, 0.2, -0.95 + 0.12 * (k % 3)), 0.07 + 0.02 * (k % 4), stone, k)


def snare():
    vine, thorn = stuff((0.07, 0.15, 0.04), 0.5), stuff((0.42, 0.34, 0.20), 0.4)
    light = stuff((0.35, 1.0, 0.12), glow=5)
    for k in range(3):
        turn = np.linspace(0, math.tau, 121)
        far = 0.74 + 0.13 * np.sin(4 * turn + k * math.tau / 3)
        path = np.stack(
            [far * np.cos(turn), -0.15 * np.cos(4 * turn + k * math.tau / 3), far * np.sin(turn)], 1
        )
        pipe(path, 0.085, vine, 10)
        for i in range(k * 3, 120, 10):
            out = path[i] / np.linalg.norm(path[i])
            lean = np.cross(out, FRONT) * 0.45
            for sign in (1, -0.7):
                pipe(
                    [
                        path[i],
                        path[i] + (out * sign + lean) * 0.13,
                        path[i] + (out * sign + lean * 1.5) * 0.30,
                    ],
                    [0.05, 0.03, 0.002],
                    thorn,
                    7,
                )
    core, faces = forge.ball(3)
    forge.mesh("core", core * 0.17, faces, light)
    for k in range(6):
        turn = k * math.tau / 6
        way = np.array([math.cos(turn), 0, math.sin(turn)])
        streak(way * 0.20, way * 0.55, 0.035, light)


def mend():
    green, stem = stuff((0.035, 0.24, 0.02), 0.3), stuff((0.18, 0.30, 0.08))
    light = stuff((0.45, 1.0, 0.30), glow=6)
    rib = stuff((0.45, 0.75, 0.25))
    t = np.linspace(0, 1, 16)[:, None]
    pipe(
        np.array([0, 0, -1.2]) + t * [0, 0, 1.0] + np.sin(t * 3) * [0.06, 0, 0],
        np.linspace(0.075, 0.05, 16),
        stem,
    )
    for side, high, long in ((1, 0.62, 1.12), (-1, 0.46, 1.08)):
        leaf((0, -0.05, -0.28), (side * long, -0.25, high), 0.34, green, 0.16, rib)
    leaf((0, 0.1, -0.75), (0.72, 0.0, -0.66), 0.17, green, 0.12, rib)
    leaf((0, 0.1, -0.85), (-0.66, 0.0, -0.82), 0.16, green, 0.12, rib)
    core, faces = forge.ball(3)
    forge.mesh("core", core * 0.21 + [0, -0.2, 0.42], faces, light)
    for turn, long in ((90, 0.62), (0, 0.42), (180, 0.42), (270, 0.42)):
        way = np.array([math.cos(math.radians(turn)), 0, math.sin(math.radians(turn))])
        streak(
            np.array([0, -0.4, 0.42]) + way * 0.1,
            np.array([0, -0.4, 0.42]) + way * long,
            0.045,
            light,
        )


def wildbloom():
    pale, pink, deep = (
        stuff((0.55, 0.36, 0.78), 0.4),
        stuff((0.34, 0.06, 0.46), 0.4),
        stuff((0.03, 0.14, 0.03), 0.4),
    )
    light, rib = stuff((1.0, 0.66, 0.16), glow=3), stuff((0.92, 0.80, 1.0), 0.5)
    for count, long, wide, paint, y, first, line in (
        (7, 1.18, 0.24, deep, 0.35, 0.2, None),
        (7, 1.05, 0.33, pink, 0.1, 0.65, rib),
        (7, 0.70, 0.24, pale, -0.15, 0.2, None),
    ):
        for k in range(count):
            turn = first + math.tau * k / count
            way = np.array([math.cos(turn), 0, math.sin(turn)])
            leaf(
                way * 0.08 + [0, y - 0.01 * k, 0],
                way * long + [0, y - 0.18, 0],
                wide,
                paint,
                0.14,
                line,
                0.60,
            )
    chance = np.random.default_rng(2)
    core, faces = forge.ball(3)
    forge.mesh("core", core * [0.19, 0.12, 0.19] + [0, -0.30, 0], faces, light)
    for k in range(14):
        turn, far = math.tau * k / 14, chance.uniform(0.27, 0.36)
        at = np.array([math.cos(turn) * far, -0.42, math.sin(turn) * far])
        pipe([at * [0.4, 0.8, 0.4], at], 0.010, light, 5)
        forge.mesh("dust", core * 0.034 + at, faces, light)


def renew():
    turn = np.linspace(0, math.tau, 25)[:-1]
    x = 16 * np.sin(turn) ** 3
    z = 13 * np.cos(turn) - 5 * np.cos(2 * turn) - 2 * np.cos(3 * turn) - np.cos(4 * turn)
    line = np.stack([x, z + 2.0], 1) / 17.0
    rows = [
        np.c_[line[:, 0] * k, np.full(24, -d), line[:, 1] * k]
        for k, d in ((0.98, -0.1), (1.0, 0.05), (0.74, 0.36), (0.40, 0.46))
    ]
    points = np.concatenate([*rows, [[0, -0.46, 0.0]]])
    q = forge.squares(4, 24, ring=True)
    top = np.array([[72 + k, 72 + (k + 1) % 24, 96] for k in range(24)])
    forge.mesh(
        "heart",
        points,
        [np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]), top],
        stuff((0.60, 0.006, 0.02), 0.16, 0, 0.18),
        soft=False,
    )
    pipe(
        np.c_[line[:, 0], np.full(24, 0.02), line[:, 1]][list(range(24)) + [0]] * [1.05, 1, 1.05],
        0.055,
        gold(),
    )
    light = stuff((1.0, 0.55, 0.45), glow=4)
    for turn in np.arange(12) * math.tau / 12:
        way = np.array([math.cos(turn), 0, math.sin(turn)])
        streak(
            way * 0.95 + [0, 0.5, 0],
            way * (1.30 + 0.12 * math.cos(4 * turn)) + [0, 0.5, 0],
            0.035,
            light,
        )


def wellspring():
    water, light = stuff((0.02, 0.32, 0.42), 0.05, 0, 0.35), stuff((0.12, 0.90, 0.85), glow=4)
    t = np.linspace(0, math.pi, 30)
    drop = [(0.44 * math.sin(a) * math.sin(a / 2) ** 1.6, 0.62 * math.cos(a)) for a in t]
    forge.spun("drop", [(max(r, 0.001), h + 0.38) for r, h in drop], water)
    for side, high, size in ((-0.62, 0.02, 0.36), (0.60, 0.12, 0.30)):
        forge.spun("drop", [(max(r * size, 0.001), h * size) for r, h in drop], water).location = (
            side,
            -0.1,
            high,
        )
    for far, thick in ((0.36, 0.050), (0.70, 0.040), (1.06, 0.028)):
        ring((0, -0.1, -0.66), far, thick, light, tilt=1.18)
    pool = np.stack(
        [
            1.2 * np.cos(np.linspace(0, math.tau, 65)[:-1]),
            1.2 * np.sin(np.linspace(0, math.tau, 65)[:-1]),
            np.zeros(64),
        ],
        1,
    )
    made = forge.mesh("pool", pool, np.arange(64)[None], stuff((0.01, 0.16, 0.20), 0.08))
    made.location, made.rotation_euler = (0, -0.1, -0.68), (0.39, 0, 0)


def recall():
    stone, light = stuff((0.17, 0.17, 0.19), 0.7), stuff((0.10, 0.32, 0.95), glow=1.1)
    for side in (-1, 1):
        for k in range(4):
            block(
                (side * 0.72, 0, -0.80 + 0.27 * k),
                (0.17 + 0.03 * (k == 0), 0.2, 0.125),
                stone,
                0,
                0.03,
            )
    for k in range(9):
        turn = math.pi * (k + 0.5) / 9
        block(
            (0.72 * math.cos(turn), 0, 0.16 + 0.72 * math.sin(turn)),
            (0.17, 0.2 + 0.05 * (k == 4), 0.115),
            gold() if k == 4 else stone,
            turn,
            0.03,
        )
    for k in range(3):
        block((0, -0.15 - 0.16 * k, -0.95 - 0.10 * k), (0.95 + 0.10 * k, 0.2, 0.05), stone, 0, 0.02)
    turn = np.linspace(0, math.pi, 25)
    door = np.concatenate(
        [
            np.stack([0.56 * np.cos(turn), 0 * turn + 0.1, 0.16 + 0.56 * np.sin(turn)], 1),
            [[-0.56, 0.1, -0.92], [0.56, 0.1, -0.92]],
        ]
    )
    forge.mesh("door", door, np.arange(27)[None], light)
    for k in range(3):
        t = np.linspace(0, 1, 40)
        way = k * math.tau / 3 + 5.0 * t
        far = 0.50 * (1 - t) ** 0.8
        pipe(
            np.stack([far * np.cos(way), 0 * t, 0.02 + far * np.sin(way) * 1.25], 1),
            0.045 * (1 - t) + 0.006,
            stuff((0.45, 0.78, 1.0), glow=7),
            6,
        )


def gem(middle, size, hue=(0.03, 0.20, 0.95), more=(0.0, 0.12, 0.0)):
    """A crystal whose faces shine unequally."""
    chance = np.random.default_rng(4)
    turn = np.arange(6) * math.tau / 6 + chance.uniform(-0.15, 0.15, 6)
    belt = [
        np.stack([far * np.cos(turn), far * np.sin(turn), 0 * turn + up], 1)
        for far, up in ((0.40, -0.10), (0.36, 0.42))
    ]
    points = np.concatenate([[[0.02, 0, -0.72]], *belt, [[-0.03, 0, 1.06]]]) * size + middle
    glass = [
        stuff(tuple(np.array(hue) + g * np.array(more)), 0.08, 0.0, g) for g in (0.04, 0.45, 1.3)
    ]
    for i in range(6):
        j = (i + 1) % 6
        rows = [0, 1 + j, 1 + i], [1 + i, 1 + j, 7 + i], [1 + j, 7 + j, 7 + i], [7 + i, 7 + j, 13]
        for k, face in enumerate(rows):
            forge.mesh("facet", points[face], np.arange(3)[None], glass[(2 * i + k) % 3])


def nexus():
    """The heart of a base: a crystal over its bowl, held by four horns of gold."""
    chance = np.random.default_rng(4)
    chance.uniform(size=6)
    gem((0, 0, 0), 1.0)
    for side in (-1, 1):
        for front in (-1, 1):
            t = np.linspace(0, 1, 30)
            way = np.array([side * 0.80, front * 0.5, 0.0])
            path = way * (0.62 + 0.55 * np.sin(2.3 * t) - 0.30 * t)[:, None]
            path[:, 2] = -0.92 + 1.55 * t
            pipe(path, 0.115 * (1 - t) ** 0.6 + 0.008, gold(), 10)
    # The bowl lies a little tilted, so that one looks into it.
    turn = np.linspace(0, math.tau, 65)
    lying = np.stack([np.cos(turn), np.sin(turn), 0.30 * np.sin(turn)], 1)
    pipe(0.74 * lying + [0, 0, -0.84], 0.08, gold(), 12)
    pipe(0.90 * lying + [0, 0, -0.96], 0.11, stuff((0.20, 0.21, 0.24), 0.6), 12)
    pool = 0.70 * lying[:-1] + [0, 0, -0.84]
    forge.mesh("pool", pool, np.arange(64)[None], stuff((0.08, 0.38, 1.0), glow=1.6))
    for _ in range(5):
        a = chance.uniform(0, math.tau)
        spot = np.array([0.62 * math.cos(a), -0.3, 0.2 + 0.75 * math.sin(a)])
        streak(spot - [0, 0, 0.09], spot + [0, 0, 0.09], 0.022, stuff((0.5, 0.8, 1.0), glow=8))


def crest(red: bool):
    """What the winner gets. It has something of everyone: the castle of Bastion on the shield, the
    wings of Kestrel, the laurel of Willow, and the crystal that all of them fight for."""
    silver, brass = stuff((0.62, 0.66, 0.72), 0.32, 0.9), gold()
    coat = stuff((0.36, 0.012, 0.010) if red else (0.010, 0.065, 0.36), 0.22, 0.35)
    for side in (-1, 1):
        # A wing: an arm that rises from behind the shield, and three rows of feathers along it.
        for row, (count, long, wide, paint) in enumerate(
            ((13, 1.0, 0.085, silver), (11, 0.62, 0.075, silver), (9, 0.34, 0.065, brass))
        ):
            for k in range(count):
                s = k / (count - 1)
                turn = math.radians(-38 + 112 * s)
                way = np.array([side * math.cos(turn), 0.02 * (k % 2), math.sin(turn)])
                root = np.array(
                    [side * (0.36 + 0.30 * s), 0.30 - 0.07 * row, -0.02 + 0.36 * s**1.5]
                )
                leaf(root, root + way * long * (0.50 + 0.24 * s), wide, paint, 0.05, full=0.70)
        t = np.linspace(0, 1, 24)
        branch = np.stack([side * 0.98 * np.sin(1.3 * t), 0 * t - 0.12, 0.80 * t**1.7 - 1.12], 1)
        pipe(branch[:20], 0.020 * (1 - 0.6 * t[:20]), brass, 8, FRONT)
        for k in range(9):
            at, way = branch[2 + 2 * k], branch[4 + 2 * k] - branch[2 + 2 * k]
            way = way / np.linalg.norm(way)
            for turn in (-0.75, 0.75):
                bent = np.array(
                    [
                        way[0] * math.cos(turn) - way[2] * math.sin(turn),
                        -0.25,
                        way[0] * math.sin(turn) + way[2] * math.cos(turn),
                    ]
                )
                leaf(at, at + bent * 0.23, 0.055, stuff((0.10, 0.24, 0.05), 0.4), 0.12, brass)
    # The shield: straight at the top, then round to a point, and bent towards us.
    down = np.linspace(0.52, -0.92, 30)
    half = 0.60 * np.cos(np.clip((0.10 - down) / 1.02, 0, 1) * math.pi / 2) ** 0.85
    top = np.linspace(-0.60, 0.60, 14)[1:-1]
    rim = np.concatenate(
        [
            np.stack([top, 0.52 - 0.05 * np.cos(top / 0.60 * math.pi / 2)], 1),
            np.stack([half, down], 1),
            np.stack([-half, down], 1)[::-1][1:],
        ]
    )
    share = np.linspace(0.02, 1, 12)[:, None, None]
    net = share * (rim - [0, -0.1]) + [0, -0.1]
    bulge = np.broadcast_to(-0.34 + 0.20 * share[..., 0] ** 2, net.shape[:2])
    points = np.stack([net[..., 0], bulge, net[..., 1]], -1)
    forge.mesh("shield", points.reshape(-1, 3), forge.squares(12, len(rim), ring=True), coat)
    for ring_, thick in ((11, 0.050), (9, 0.012)):
        pipe(
            np.concatenate([points[ring_], points[ring_, :1]]) + 0.01 * FRONT,
            thick,
            brass,
            10,
            FRONT,
        )
    front, pale = -0.40, stuff((0.80, 0.70, 0.46), 0.38, 0.35)
    block((0, front, -0.20), (0.20, 0.06, 0.19), pale, 0, 0.012)
    block((0, front - 0.05, -0.28), (0.065, 0.02, 0.11), stuff((0.02, 0.02, 0.03)), 0, 0.02)
    for side in (-1, 1):
        block((side * 0.24, front, -0.10), (0.085, 0.07, 0.29), pale, 0, 0.012)
        block((side * 0.24, front - 0.06, 0.02), (0.018, 0.02, 0.06), stuff((0.02, 0.02, 0.03)))
        for k in (-1, 0, 1):
            block((side * 0.24 + 0.066 * k, front, 0.225), (0.022, 0.07, 0.045), pale, 0, 0.008)
    for k in (-1, 0, 1):
        block((0.085 * k, front, 0.025), (0.026, 0.06, 0.045), pale, 0, 0.008)
    gem((0, -0.15, 0.84), 0.27, *(((0.95, 0.06, 0.02), (0, 0.12, 0.02)) if red else ()))
    for side in (-1, 1):
        t = np.linspace(0, 1, 16)
        horn = np.stack([side * (0.05 + 0.20 * np.sin(2.4 * t)), 0 * t - 0.2, 0.50 + 0.50 * t], 1)
        pipe(horn, 0.045 * (1 - t) ** 0.7 + 0.004, brass, 10, FRONT)


# The name of the ability, how it is made, and the colour behind it.
SCENES = {
    "Lance": (lance, (0.05, 0.16, 0.36)),
    "Slipstep": (slipstep, (0.16, 0.30, 0.42)),
    "Lancefall": (lancefall, (0.08, 0.10, 0.34)),
    "Quake": (quake, (0.40, 0.15, 0.04)),
    "Bulwark": (bulwark, (0.06, 0.18, 0.40)),
    "Avalanche": (avalanche, (0.36, 0.20, 0.08)),
    "Snare": (snare, (0.06, 0.20, 0.07)),
    "Mend": (mend, (0.10, 0.30, 0.12)),
    "Wildbloom": (wildbloom, (0.22, 0.09, 0.30)),
    "Renew": (renew, (0.34, 0.05, 0.08)),
    "Wellspring": (wellspring, (0.03, 0.24, 0.28)),
    "Recall": (recall, (0.06, 0.13, 0.36)),
}


# ---------------------------------------------------------------------------------------- picture


def lamps(colour) -> None:
    """Warm light from the upper left, a cold edge from behind, and the colour of the scene."""
    world = bpy.data.worlds.new("around")
    world.use_nodes = True
    back = world.node_tree.nodes["Background"]
    back.inputs[0].default_value = (*(0.25 + 1.2 * np.array(colour)), 1)
    back.inputs[1].default_value = 0.22
    bpy.context.scene.world = world
    for at, power, size, tone in (
        ((-3.0, -4.0, 4.5), 400, 1.2, (1.0, 0.93, 0.80)),
        ((3.2, 2.6, 2.4), 560, 1.0, (0.65, 0.82, 1.0)),
        ((-3.0, 2.8, -1.0), 260, 1.2, tuple(0.35 + np.array(colour))),
    ):
        lamp = bpy.data.lights.new("lamp", "AREA")
        lamp.energy, lamp.size, lamp.color = power, size, tone
        thing = bpy.data.objects.new("lamp", lamp)
        thing.location = at
        from mathutils import Vector

        thing.rotation_euler = (-Vector(at)).to_track_quat("-Z", "Y").to_euler()
        bpy.context.scene.collection.objects.link(thing)


def shown(name: str, raw: Path, side: int = SIDE, bare: bool = False) -> Array:
    """The picture of a scene. A `bare` one has nothing behind it, and says how much one sees."""
    scene, colour = SCENES[name]
    forge.studio(4, 48)
    view = bpy.context.scene
    view.view_layers[0].use_pass_emit = True
    view.render.film_transparent = True
    scene()
    lamps(colour)
    camera = view.camera
    camera.data.type, camera.data.angle = "PERSP", 2 * math.atan(ROOM / 2 / 7.0)
    camera.location, camera.rotation_euler = (0, -7, 0), (math.pi / 2, 0, 0)
    view.render.resolution_x = view.render.resolution_y = side * FINE
    view.render.filepath = str(raw)
    bpy.ops.render.render(write_still=True)
    found = read(raw)
    raw.unlink()
    body = found["Combined"]
    bright = next(v for k, v in found.items() if k.startswith("Emi"))[..., :3]
    # Behind it: light from the middle that breaks into rays, and darkness at the edge.
    line = np.linspace(-1, 1, side * FINE)
    x, z = np.meshgrid(line, -line)
    far, turn = np.hypot(x, z), np.arctan2(z, x)
    rays = fbm(2.2 * np.cos(turn), 2.2 * np.sin(turn), 0.35 * far, octaves=4, seed=7)
    behind = np.array(colour) * (1.25 * np.exp(-2.2 * far**2) * (1 + 1.3 * rays) + 0.10)[..., None]
    picture = (0 if bare else behind) * (1 - body[..., 3:]) + body[..., :3]
    for reach, share in ((3, 0.16), (9, 0.16), (26, 0.20))[: 2 if bare else 3]:
        picture = picture + share * np.stack(
            [blur(bright[..., i], reach * side // SIDE) for i in range(3)], -1
        )
    if not bare:
        picture = picture * (1 - 0.55 * smooth(0.80, 1.35, far))[..., None]
    # Bright light keeps its colour: the strongest channel is held down, and the others with it.
    top = np.maximum(picture.max(-1, keepdims=True), 1e-4)
    picture = picture / top * (1 - np.exp(-1.15 * top))
    picture = mix(picture, 1 - np.exp(-1.15 * picture), 0.25)
    picture = np.clip(picture + 0.35 * smooth(2.5, 9.0, top), 0, 1) ** (1 / 2.2)
    picture = mix(picture, smooth(0, 1, picture), 0.45)  # more contrast
    if not bare:
        return smaller(picture, FINE)
    seen = np.maximum(body[..., 3:], picture.max(-1, keepdims=True))  # light hides what is behind
    picture = smaller(np.concatenate([picture, seen], -1), FINE)
    return np.concatenate(
        [picture[..., :3] / np.maximum(picture[..., 3:], 1e-3), picture[..., 3:]], -1
    )


def main() -> None:
    folder, *wanted = sys.argv[sys.argv.index("--") + 1 :]
    Path(folder).mkdir(parents=True, exist_ok=True)
    if wanted == ["Nexus"]:
        SCENES["Nexus"] = nexus, (0.04, 0.10, 0.26)
        icon = shown("Nexus", Path(folder) / "raw.exr", 2 * SIDE)
        return save(Path(folder) / "icon.webp", icon, 92)
    if wanted == ["Crest"]:
        for team in range(2):
            SCENES["Crest"] = lambda red=team: crest(red), (0.10, 0.10, 0.12)
            made = shown("Crest", Path(folder) / "raw.exr", 4 * SIDE, bare=True)
            save(Path(folder) / f"crest_{team}.webp", made, 90)
        return None
    names = wanted or list(SCENES)
    rows = math.ceil(len(names) / COLUMNS)
    sheet = np.zeros((rows * SIDE, COLUMNS * SIDE, 3), np.float32)
    for k, name in enumerate(names):
        top, left = SIDE * (k // COLUMNS), SIDE * (k % COLUMNS)
        sheet[top : top + SIDE, left : left + SIDE] = shown(name, Path(folder) / "raw.exr")
    save(Path(folder) / ("tries.webp" if wanted else "icons.webp"), sheet, 92)


main()
