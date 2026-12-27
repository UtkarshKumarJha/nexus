"""Joins the pieces of world.py --tiles into the files that the client shows.

blender -b --python finish.py -- PIECES CLIENT_FOLDER [--map threes]

world.webp       the picture
height.png       how high a pixel is above the ground, up to 12 units: it hides who walks behind
ruins.webp       what changes when a building has fallen, with soft edges: towers, then nexuses
place.json       what the picture shows, which fields of it hide units, where fires, ruins and
                 treetops are
"""

import json
import sys
from pathlib import Path

import numpy as np
import OpenImageIO as oiio

sys.path.insert(0, str(Path(__file__).parent))
from compose import blur, develop, read, write
from forge import UP, smooth
from place import FALL_FAR, FALL_NEAR, FIELD, FIRES, PICTURE, WIDER, buildings
from place import ruins as ruined

HIGHEST = 12.0
CELL = 2.0  # size of a field of the picture
LEAVES = 0.1  # in the air at a time, for each square unit of the picture
SLOT = 9.2, 9.8  # room for one building in ruins.webp
LEAF, WATER, CLOTH = 1, 2, 3
FALLS = [
    (FALL_NEAR - 1.1, FALL_NEAR + 0.3),
    (FALL_FAR - 0.4, FALL_FAR + 0.7),
    (27.4 + WIDER, 28.6 + WIDER),
]


def soft(shape: tuple[int, int], rim: int) -> np.ndarray:
    """1 inside, 0 at the edge."""
    down = np.minimum(np.arange(shape[0]) + 0.5, shape[0] - np.arange(shape[0]) - 0.5)
    right = np.minimum(np.arange(shape[1]) + 0.5, shape[1] - np.arange(shape[1]) - 0.5)
    return (smooth(0, rim, down)[:, None] * smooth(0, rim, right)[None]).astype(np.float32)


def smaller(field: np.ndarray, times: int) -> np.ndarray:
    high, wide = (n // times * times for n in field.shape[:2])
    cut = field[:high, :wide].reshape(high // times, times, wide // times, times, *field.shape[2:])
    return cut.mean((1, 3))


def join(source: Path, target: Path) -> None:
    from world import pieces_of

    pieces = pieces_of(False)
    first = read(source / "piece_00.exr")["Combined"]
    fine = first.shape[1] / pieces[0][2]
    wide, high = round(PICTURE[2] * fine), round(PICTURE[3] * fine)
    light = np.zeros((high, wide, 3), dtype=np.float32)
    height, sway, water, falls, weight = (
        np.zeros((high, wide), dtype=np.float32) for _ in range(5)
    )
    for i, (x, y, w, h) in enumerate(pieces):
        found = read(source / f"piece_{i:02d}.exr")
        spot, kind = found["Position"], found["IndexMA" if "IndexMA" in found else "Material Index"]
        picture = develop(found["Combined"][..., :3], spot, fine)
        share = soft(picture.shape[:2], round(fine))
        left = round((x - w / 2 - PICTURE[0] + PICTURE[2] / 2) * fine)
        top = round((PICTURE[1] + PICTURE[3] / 2 - y - h / 2) * fine)
        a, b = max(top, 0), max(left, 0)
        rows, columns = (
            slice(a, min(top + len(picture), high)),
            slice(b, min(left + picture.shape[1], wide)),
        )
        inner = (
            slice(rows.start - top, rows.stop - top),
            slice(columns.start - left, columns.stop - left),
        )
        kind = np.round(kind[..., 0])
        falling = sum(((spot[..., 1] > low) & (spot[..., 1] < top_)) for low, top_ in FALLS)
        wet = (kind == WATER) * smooth(-7, -3, spot[..., 2])
        for total, value in (
            (height, np.where(spot[..., 2] > 0.35, spot[..., 2], 0)),
            (sway, np.where(kind == LEAF, 1.0, np.where(kind == CLOTH, 0.6, 0.0))),
            (water, wet),
            (falls, wet * falling),
            (weight, np.ones_like(share)),
        ):
            total[rows, columns] += (value * share)[inner]
        light[rows, columns] += (picture * share[..., None])[inner]
        print("joined", i, flush=True)
    weight = np.maximum(weight, 1e-6)
    picture = light / weight[..., None]
    save(target / "world.webp", picture, 93)
    # Only red: then Godot packs it with eight steps for each 16 spots, and otherwise with four.
    packed = smaller(height / weight, 2) / HIGHEST
    write(target / "height.png", np.stack([packed, packed * 0, packed * 0], -1))
    sun = read(source / "sun.exr")["Combined"][..., 0]
    sun = np.clip(blur(sun, 2) / np.percentile(sun, 97), 0, 1)
    size = (high // 4, wide // 4)
    rows = np.minimum((np.arange(size[0]) + 0.5) * sun.shape[0] / size[0], sun.shape[0] - 1).astype(
        int
    )
    columns = np.minimum(
        (np.arange(size[1]) + 0.5) * sun.shape[1] / size[1], sun.shape[1] - 1
    ).astype(int)
    notes = [
        sun[rows][:, columns],
        blur(smaller(sway / weight, 4), 1),
        blur(smaller(water / weight, 4), 1),
    ]
    # How much of the water near a spot is falling: a rock in the fall has no rim of calm river.
    wet, down = (blur(smaller(field / weight, 4), 5) for field in (water, falls))
    notes.append(down / np.maximum(wet, 1e-3))
    write(target / "notes.png", np.stack(notes, -1))
    describe(target, tall(height / weight), notes[1])


def describe(target: Path, cells: list[list[int]], sway: np.ndarray) -> None:
    """All that the client has to know, with y as in the simulation: towards the camera."""
    x, y, wide, high = PICTURE
    known = {
        "picture": [x - wide / 2, y - high / 2, wide, high],
        "tall": cells,
        "ruins": [
            [a, 0.0 - b, *(round(n, 3) for n in piece)]
            for (a, b), piece in zip(buildings(), ruined(), strict=True)
        ],
        "fires": [[side * a, -b] for side in (-1, 1) for a, b in FIRES],
        "treetops": treetops(sway),
    }
    (target / "place.json").write_text(json.dumps(known) + "\n")


def treetops(sway: np.ndarray) -> list[list[float]]:
    """Where leaves come loose: spots of the picture, from 0 to 1, that move in the wind."""
    spots = np.argwhere(sway > 0.4)[:, ::-1]
    count = round(PICTURE[2] * PICTURE[3] * LEAVES)
    chosen = np.random.default_rng(1).choice(spots, count, replace=False)
    return (chosen / sway.shape[::-1]).round(3).tolist()


def tall(height: np.ndarray) -> list[list[int]]:
    """Fields where something rises that a unit can walk behind, and those of towers and nexuses."""
    cells = []
    fine = height.shape[1] / PICTURE[2]
    size = round(CELL * fine)
    for j in range(round(PICTURE[3] / CELL)):
        for i in range(round(PICTURE[2] / CELL)):
            side = np.linspace(i * CELL, (i + 1) * CELL, 9) + PICTURE[0] - PICTURE[2] / 2
            up = PICTURE[1] + PICTURE[3] / 2 - np.linspace(j * CELL, (j + 1) * CELL, 9)
            side, up = np.meshgrid(side, up)
            ahead = up / (UP[:2] @ [1, 1] / np.sqrt(2))
            x, y = (ahead + side) / np.sqrt(2), (ahead - side) / np.sqrt(2)
            walked = (np.abs(x) < FIELD[0] + 3) & (y > -FIELD[1] - 2) & (y < FIELD[1] + 4)
            changes = any(
                (np.abs(side - a) < w / 2).any() and (np.abs(up - b) < h / 2).any()
                for a, b, w, h in ruined()
            )
            high = height[j * size : (j + 1) * size, i * size : (i + 1) * size].max() > 0.4
            if changes or (high and walked.any()):
                cells.append([i, j])
    return cells


def ruins(source: Path, target: Path) -> None:
    sheet = None
    pieces = ruined()
    for i, piece in enumerate(pieces):
        found = read(source / f"ruin_{i:02d}.exr")
        shape = found["Combined"].shape
        fine = shape[1] / piece[2]
        picture = develop(found["Combined"][..., :3], found["Position"], fine)
        rim = soft(shape[:2], round(0.9 * fine))
        if sheet is None:
            rows = (len(pieces) + 1) // 2
            size = round(rows * SLOT[1] * fine), round(2 * SLOT[0] * fine), 4
            sheet = np.zeros(size, np.float32)
        top, left = round((i // 2) * SLOT[1] * fine), round((i % 2) * SLOT[0] * fine)
        with_rim = np.concatenate([picture, rim[..., None]], -1)
        room = sheet[top : top + shape[0], left : left + shape[1]]
        room[:] = with_rim[: room.shape[0], : room.shape[1]]
    save(target / "ruins.webp", sheet, 90)


def save(path: Path, picture: np.ndarray, quality: int) -> None:
    if picture.shape[2] == 4:  # WebP forgets the colour of what is fully transparent
        picture = np.concatenate([picture[..., :3], np.maximum(picture[..., 3:], 0.01)], -1)
    pixels = np.ascontiguousarray((np.clip(picture, 0, 1) * 255 + 0.5).astype(np.uint8))
    spec = oiio.ImageSpec(pixels.shape[1], pixels.shape[0], pixels.shape[2], "uint8")
    spec.attribute("Compression", f"webp:{quality}")
    spec.attribute("oiio:UnassociatedAlpha", 1)
    file = oiio.ImageOutput.create(str(path))
    if not (file.open(str(path), spec) and file.write_image(pixels)):
        raise RuntimeError(file.geterror())
    file.close()


if __name__ == "__main__":
    pieces_, client = (Path(a) for a in sys.argv[sys.argv.index("--") + 1 :][:2])
    client.mkdir(parents=True, exist_ok=True)
    join(pieces_, client)
    if (pieces_ / f"ruin_{len(ruined()) - 1:02d}.exr").exists():
        ruins(pieces_, client)
