"""The sheet for the display: plates with metal edges, frames of buttons, a coin and a bar.

blender -b --factory-startup --python art/panels.py -- godot_client/assets/panels

Nothing is rendered. A shape is how far each pixel is from its edge, and from that follow the slope
of the metal and the light on it.
"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))

from finish import save, smaller
from forge import Array, fbm, mix, smooth

FINE = 4  # painted this much larger
PLATE, SLOT = 96, 64  # pixels of a plate and of a frame; two for each unit on the screen
SHADE = 8  # pixels of shadow around a plate
BELOW = PLATE + 8  # where the second row begins: rows that touch would shine into each other
GOLD, IRON = (0.80, 0.58, 0.27), (0.36, 0.40, 0.47)
BLUE, RED = (0.17, 0.40, 0.74), (0.72, 0.19, 0.13)


def grid(side: int) -> tuple[Array, Array]:
    line = (np.arange(side * FINE) + 0.5) / FINE - side / 2
    return np.meshgrid(line, -line)


def cut_square(x: Array, y: Array, half: float, cut: float) -> Array:
    """How far outside of a square without corners each spot is."""
    return np.maximum(
        np.maximum(abs(x), abs(y)) - half, (abs(x) + abs(y) - 2 * half + cut) / 2**0.5
    )


def metal(far: Array, wide: float, colour, x: Array, y: Array) -> Array:
    """A bevelled band from the edge inwards. Light comes from the upper left."""
    down, right = np.gradient(far, 1 / FINE)
    t = np.clip(-far / wide, 0, 1)  # 0 at the outer edge, 1 at the inner one
    slope = np.where(t < 0.34, 1.0, np.where(t < 0.62, 0.0, -1.0))
    facing = slope * (-0.55 * right - 0.83 * down)
    scratched = fbm(x * 0.9 + y * 0.25, y * 0.9 - x * 0.25, octaves=3, seed=3)
    light = 0.52 + 0.62 * facing + 0.12 * scratched
    light += 0.55 * np.clip(facing, 0, 1) ** 4
    light *= 1 - 0.75 * (np.abs(t - 0.62) < 0.05) - 0.45 * (t > 0.93)
    colour = np.array(colour)
    return np.clip(light, 0.03, 2)[..., None] * mix(
        colour, np.ones(3), 0.35 * smooth(0.8, 1.5, light)[..., None]
    )


def over(below: Array, above: Array, share: Array) -> Array:
    """Paints on something that can be seen through."""
    share = share[..., None]
    full = share + below[..., 3:] * (1 - share)
    colour = (above * share + below[..., :3] * below[..., 3:] * (1 - share)) / np.maximum(
        full, 1e-4
    )
    return np.concatenate([colour, full], -1)


def plate(edge, tint) -> Array:
    x, y = grid(PLATE)
    half = PLATE / 2 - SHADE
    far = cut_square(x, y, half, 13)
    made = np.zeros((*x.shape, 4))
    made[..., 3] = 0.5 * np.clip(1 - far / SHADE, 0, 1) ** 2
    slate = (
        0.030 + 0.012 * fbm(x * 0.10, y * 0.10, octaves=5, seed=8) + 0.016 * smooth(-half, half, y)
    )
    slate = slate[..., None] * (np.array([0.85, 1.0, 1.28]) + 2.2 * np.array(tint))
    slate *= (0.45 + 0.55 * smooth(-4, -13, far))[..., None]  # the edge throws a shadow on it
    made = over(made, slate, 0.92 * (far < 0))
    line = np.exp(-(((far + 7.5) / 0.55) ** 2))  # engraved
    made = over(made, np.array(edge) * 0.55, 0.55 * line)
    band = metal(far, 4.4, edge, x, y)
    return over(made, band, smooth(0.3, -0.3, far) * smooth(-4.7, -4.1, far))


def frame(edge, glow: float) -> Array:
    x, y = grid(SLOT)
    half = SLOT / 2 - 2
    far = cut_square(x, y, half, 9)
    made = np.zeros((*x.shape, 4))
    made[..., 3] = 0.6 * smooth(2, 0, far) * (far > -4)
    made = over(made, np.zeros(3), 0.7 * smooth(-12, -5, far) * (far < 0))  # shadow on the picture
    if glow:
        made = over(made, np.array(edge) * 1.3, glow * np.exp(-(((far + 6) / 2.4) ** 2)))
    # Outside of the frame nothing of the picture may show.
    return over(made, metal(far, 5.6, edge, x, y), smooth(0.4, -0.4, far) * smooth(-5.9, -5.3, far))


def coin() -> Array:
    x, y = grid(SLOT)
    far = np.hypot(x, y) - SLOT / 2 + 3
    made = np.zeros((*x.shape, 4))
    made[..., 3] = 0.7 * smooth(3, 0, far)
    made = over(
        made,
        0.02 + 0.03 * smooth(-20, 20, y)[..., None] * np.array([0.8, 1, 1.3]),
        smooth(0.3, -0.3, far),
    )
    return over(made, metal(far, 7.5, GOLD, x, y), smooth(0.4, -0.4, far) * smooth(-7.8, -7.2, far))


def gloss() -> Array:
    """How bright a bar is from top to bottom. The game gives it the colour of its team."""
    y = np.linspace(1, 0, SLOT * FINE)
    light = 0.50 + 0.15 * smooth(0.0, 0.55, y) + 0.17 * smooth(0.52, 0.60, y)
    light += 0.18 * smooth(0.90, 0.96, y) - 0.20 * smooth(0.14, 0.0, y)
    made = np.ones((len(y), 16 * FINE, 4))
    made[..., :3] = light[:, None, None]
    return made


def tower(x: Array, y: Array) -> Array:
    """How far outside of its outline each spot is, as for the next one."""
    shaft = np.maximum(abs(x) - 7 - 5 * smooth(-10, -24, y), abs(y + 5) - 19)
    crown = np.maximum(abs(x) - 12.5 + 0.35 * np.clip(14 - y, 0, 9), abs(y - 11) - 5)
    teeth = np.maximum(abs(abs(x) - 9.5 * (abs(x) > 5)) - 3, abs(y - 18) - 5)
    return np.minimum(np.minimum(shaft, crown), teeth)


def nexus(x: Array, y: Array) -> Array:
    crystal = (abs(x) * 2.2 + abs(y - 5) - 19) / 2.4
    bowl = np.maximum(abs(x) - 17 - 0.25 * y, abs(y + 17) - 6)
    horn = np.maximum(np.hypot(abs(x) - 2, y - 2) - 20, 16 - np.hypot(abs(x) - 1, y - 6))
    horn = np.maximum(np.maximum(horn, y - 16), -12 - y)
    return np.minimum(np.minimum(crystal, bowl), horn)


def sign(shape) -> Array:
    """A small sign in relief, white. The game gives it the colour of its team."""
    x, y = grid(SLOT)
    far = shape(x, y)
    down, right = np.gradient(far, 1 / FINE)
    facing = (-0.55 * right - 0.83 * down) * smooth(-4.5, -2.5, far)
    light = 0.62 + 0.10 * smooth(-24, 24, y) + 0.40 * facing
    made = np.zeros((*x.shape, 4))
    made[..., 3] = 0.85 * smooth(4.5, 1.5, far)
    return over(made, np.clip(light, 0.12, 1)[..., None] * np.ones(3), smooth(0.4, -0.4, far))


def main() -> None:
    folder = Path(sys.argv[sys.argv.index("--") + 1])
    folder.mkdir(parents=True, exist_ok=True)
    sheet = np.zeros((BELOW + SLOT, 4 * PLATE, 4), np.float32)

    def put(picture: Array, left: int, top: int) -> None:
        picture = np.concatenate([picture[..., :3] * picture[..., 3:], picture[..., 3:]], -1)
        small = smaller(picture, FINE)
        small[..., :3] /= np.maximum(small[..., 3:], 1e-3)
        small[..., :3] = np.clip(small[..., :3], 0, 1) ** (1 / 1.9)
        sheet[top : top + small.shape[0], left : left + small.shape[1]] = small

    for k, (edge, tint) in enumerate(
        (
            (BLUE, (0.0, 0.16, 0.62)),
            (RED, (0.62, 0.02, 0.0)),
            (GOLD, (0.05, 0.03, 0.0)),
            (IRON, (0.0, 0.0, 0.0)),
        )
    ):
        put(plate(edge, tint), k * PLATE, 0)
    put(frame(GOLD, 0.35), 0, BELOW)
    put(frame(IRON, 0.0), SLOT, BELOW)
    put(coin(), 2 * SLOT, BELOW)
    put(gloss(), 3 * SLOT + 8, BELOW)
    sheet[BELOW : BELOW + 16, 3 * SLOT + 32 : 3 * SLOT + 48] = 1  # plain white
    for k, shape in enumerate((tower, nexus)):
        put(sign(shape), 4 * PLATE - (2 - k) * (SLOT + 4), BELOW)
    save(folder / "panels.webp", sheet, 96)


main()
