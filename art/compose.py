"""Develops what world.py rendered, like a photograph: air, exposure, colour.

blender -b --python compose.py -- IN.exr OUT.png
"""

import sys
from pathlib import Path

import numpy as np
import OpenImageIO as oiio

sys.path.insert(0, str(Path(__file__).parent))
from forge import SIDE, fbm

LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def read(path: Path) -> dict[str, np.ndarray]:
    """Every pass of a rendered file by its name."""
    file = oiio.ImageInput.open(str(path))
    passes: dict[str, np.ndarray] = {}
    part = 0
    while file.seek_subimage(part, 0):
        spec = file.spec()
        pixels = file.read_image(part, 0, 0, spec.nchannels, "float")
        for i, channel in enumerate(spec.channelnames):
            *_, name, axis = channel.split(".")
            passes.setdefault(name, {})[axis] = pixels[..., i]  # type: ignore[index]
        part += 1
    order = {"R": 0, "G": 1, "B": 2, "X": 0, "Y": 1, "Z": 2, "A": 3}
    return {
        n: np.stack([v for _, v in sorted(p.items(), key=lambda kv: order.get(kv[0], 9))], -1)
        for n, p in passes.items()
    }


def blur(field: np.ndarray, reach: int) -> np.ndarray:
    """The mean over a square, twice, which comes close to a round blur."""
    for _ in range(2):
        for axis in (0, 1):
            wide = np.pad(
                field, [(reach + 1, reach) if a == axis else (0, 0) for a in (0, 1)], mode="edge"
            )
            total = np.cumsum(wide, axis=axis, dtype=np.float64)
            low = np.take(total, range(0, field.shape[axis]), axis=axis)
            field = (
                np.take(total, range(2 * reach + 1, 2 * reach + 1 + field.shape[axis]), axis=axis)
                - low
            ) / (2 * reach + 1)
    return field.astype(np.float32)


def develop(light: np.ndarray, spot: np.ndarray, fine: float, exposure: float = 0.95) -> np.ndarray:
    """From light to the colours of a screen. `spot` is where each pixel is in the world."""
    height = spot[..., 2:3]
    # Mist lies in the gorge, and a little of it in the distance.
    x, y = spot[..., 0], spot[..., 1]
    drift = 0.75 + 0.9 * fbm(x * 0.10, y * 0.10, octaves=5, seed=91)[..., None]
    mist = 1 - np.exp(-np.clip(-1.6 - height, 0, 12) * 0.13 * np.clip(drift, 0.1, 2))
    mist = blur(mist[..., 0], max(round(0.10 * fine), 1))[
        ..., None
    ]  # one ray a pixel knows the height: noisy in leaves
    air = np.array([0.36, 0.52, 0.66], dtype=np.float32) * 0.62
    light = light * (1 - mist) + air * mist
    x = np.maximum(light * exposure, 0)
    luma = (x * LUMA).sum(-1, keepdims=True)
    x = np.maximum(luma + (x - luma) * 1.12, 0)
    # A film curve: soft in the lights, a little contrast in the darks.
    y = (x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14)
    y = np.clip(y, 0, 1) ** (1 / 2.2)
    shade = np.array([-0.012, 0.0, 0.022], dtype=np.float32)
    lit = np.array([0.018, 0.006, -0.020], dtype=np.float32)
    tone = (y * LUMA).sum(-1, keepdims=True)
    return np.clip(y + shade * (1 - tone) ** 2 + lit * tone**2, 0, 1)


def write(path: Path, picture: np.ndarray) -> None:
    pixels = np.ascontiguousarray((np.clip(picture, 0, 1) * 255 + 0.5).astype(np.uint8))
    spec = oiio.ImageSpec(
        pixels.shape[1], pixels.shape[0], 1 if pixels.ndim == 2 else pixels.shape[2], "uint8"
    )
    file = oiio.ImageOutput.create(str(path))
    file.open(str(path), spec)
    file.write_image(pixels if pixels.ndim == 3 else pixels[..., None])
    file.close()


if __name__ == "__main__":
    source, target = (Path(a) for a in sys.argv[sys.argv.index("--") + 1 :][:2])
    found = read(source)
    spot = found["Position"]
    a, b = spot[0, 0], spot[0, -1]  # both in the picture plane, so their distance gives the scale
    fine = (spot.shape[1] - 1) / max(abs((b - a) @ SIDE), 1.0)
    write(target, develop(found["Combined"][..., :3], spot, fine))
