"""Pictures for effects: a cloud of dust from birth to end, broken ground and an endless fire.

blender -b --factory-startup --python art/effects.py -- godot_client/assets/effects [NAME]

The names are dust, crater and fire. Without one it makes all three.
"""

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))

import forge
from compose import blur, develop, read
from finish import save
from forge import fbm, mix, noise, smooth

FRAMES, SIDE = 4, 256  # frames in a row and in a column, and pixels of each
WIDE, HIGH, FINE = 7.5, 6.5, 64  # the crater: its room in the picture plane, pixels for each unit
REACH = 2.9  # its radius
CRACK = 7  # number of its material


# ------------------------------------------------------------------------------------------- dust


def dust(target: Path) -> None:
    """Light falls through a cloud from the upper left. It is calculated layer by layer."""
    deep = 72
    line = np.linspace(-1, 1, SIDE, dtype=np.float32)
    across, up, near = np.meshgrid(
        line, -line, np.linspace(-1, 1, deep, dtype=np.float32), indexing="xy"
    )
    far = np.sqrt(across**2 + up**2 + near**2) + 1e-4
    sheet = np.zeros((FRAMES * SIDE, FRAMES * SIDE, 4), np.float32)
    step = 2.0 / deep
    for k in range(FRAMES**2):
        age = (k + 0.5) / FRAMES**2
        size = 0.40 + 0.42 * age**0.5
        # Lumps that roll outwards: noise on a ball, and it moves slower than the ball grows.
        q = [v / (0.32 + 0.45 * age**0.5) * 1.25 for v in (across, up, near)]
        lumps = sum(
            0.5**i * np.abs(noise(*[2.05**i * v + 9.1 * i for v in q], seed=40 + i))
            for i in range(5)
        )
        thin = fbm(*[1.7 * v + 4.0 for v in q], octaves=3, seed=77)
        full = smooth(0.0, 0.26 + 0.30 * age, size * (0.62 + 0.66 * lumps) - far * (1 - 0.25 * age))
        full *= smooth(-0.45, 0.1, thin + 0.75 - 1.35 * age)
        dense = full * (11 * (1 - age) ** 1.5 + 0.8)
        light = np.ones_like(dense)  # what is left of the sun: from above, the left and the front
        gone = np.zeros((SIDE, deep), np.float32)
        for row in range(SIDE):
            gone = 0.5 * gone + 0.25 * np.roll(gone, 1, 0) + 0.25 * np.roll(gone, -1, 1)
            light[row] = np.exp(-0.55 * gone * 2.0 / SIDE * 2.2)
            gone += dense[row]
        passed = np.cumsum(dense[..., ::-1], 2)[..., ::-1] * step
        seen = np.exp(-(passed - dense * step)) * (1 - np.exp(-dense * step))
        alpha = seen.sum(2)
        sky = 0.5 + 0.5 * smooth(-0.8, 0.8, up)
        bright = 0.34 * sky + 0.92 * light
        shown = (seen * bright).sum(2) / np.maximum(alpha, 1e-4)
        shown = np.where(alpha > 0.004, shown, 0.8)
        colour = mix(
            np.array([0.50, 0.53, 0.62]),
            np.array([1.0, 0.97, 0.91]),
            smooth(0.15, 1.15, shown)[..., None],
        )
        rim = smooth(1.0, 0.86, np.maximum(abs(across), abs(up))[..., 0])
        top, left = SIDE * (k // FRAMES), SIDE * (k % FRAMES)
        sheet[top : top + SIDE, left : left + SIDE] = np.dstack([colour, alpha * rim])
    save(target / "dust.webp", sheet, 88)


# ----------------------------------------------------------------------------------------- crater


def shards(chance: np.random.Generator) -> tuple[np.ndarray, list[np.ndarray]]:
    """The ground in pieces: each spot gets the area that is nearest to it."""
    r = REACH * np.sqrt(chance.random(95)) ** 1.15
    turn = chance.random(95) * math.tau
    spots = np.stack([r * np.cos(turn), r * np.sin(turn)], 1)
    for _ in range(6):  # push those apart that are too near
        gap = spots[:, None] - spots[None]
        far = np.linalg.norm(gap, axis=2) + np.eye(len(spots)) * 9
        spots += (gap / far[..., None] * np.clip(0.50 - far, 0, None)[..., None]).sum(1) * 0.4
    pieces = []
    for spot in spots:
        area = [
            spot + 0.62 * np.array([math.cos(a), math.sin(a)])
            for a in np.linspace(0, math.tau, 13)[:-1]
        ]
        for j in np.argsort(np.linalg.norm(spots - spot, axis=1))[1:14]:
            out = spots[j] - spot
            limit = out @ (spot + spots[j]) / 2
            cut = []
            for a, b in zip(area, area[1:] + area[:1], strict=True):
                x, y = a @ out - limit, b @ out - limit
                if x <= 0:
                    cut.append(a)
                if x * y < 0:
                    cut.append(a + (b - a) * x / (x - y))
            area = cut or area
        pieces.append(np.array(area))
    return spots, pieces


def crater(target: Path) -> None:
    import bpy
    from world import light

    forge.studio(6, 96)
    chance = np.random.default_rng(12)
    stone = forge.paint("rock", bump=0.03, moss=0.05)
    dark = forge.paint("plain", one=(0.020, 0.015, 0.011), two=(0.045, 0.034, 0.025), rough=0.95)
    dark.pass_index = CRACK
    spots, pieces = shards(chance)
    points, faces, tone = [], {}, []
    for spot, area in zip(spots, pieces, strict=True):
        far = np.linalg.norm(spot) / REACH
        if len(area) < 3 or chance.random() < smooth(0.45, 1.0, far) * 0.95:
            continue
        middle = area.mean(0)
        top = middle + (area - middle) * chance.uniform(0.66, 0.84)
        high = 0.05 + 0.16 * (1 - far) * chance.random() + 0.04
        out = np.append(spot, 0) / max(np.linalg.norm(spot), 0.1)
        lean = (0.62 * np.exp(-(((far - 0.42) / 0.22) ** 2)) + 0.10) * chance.uniform(0.3, 1.2)
        solid = np.concatenate(
            [np.c_[middle + (area - middle) * 0.84, np.full(len(area), -0.12)],
             np.c_[middle + (area - middle) * 0.84, np.full(len(area), high - 0.035)],
             np.c_[top, np.full(len(area), high)]]
        )  # fmt: skip
        solid[:, 2] += chance.normal(0, 0.008, len(solid))
        # It leans away from the middle, as if something had burst out below it.
        away = (solid[:, :2] - middle) @ out[:2]
        solid[:, 2] += -away * lean * -1 * 0.9 + 0.10 * lean
        n, first = len(area), sum(map(len, points))
        for low in (0, n):
            for a in range(n):
                b = (a + 1) % n
                faces.setdefault(4, []).append(
                    [first + low + a, first + low + b, first + low + n + b, first + low + n + a]
                )
        faces.setdefault(n, []).append([first + 2 * n + a for a in range(n)])
        points.append(solid)
        tone.append(np.full(len(solid), chance.random()))
    forge.mesh(
        "shards",
        np.concatenate(points),
        [np.array(f) for f in faces.values()],
        stone,
        soft=False,
        tone=np.concatenate(tone),
    )
    # Dark earth below them, with long cracks that run out of it.
    turns = np.linspace(0, math.tau, 181)[:-1]
    rim = REACH * (0.70 + 0.30 * fbm(3 * np.cos(turns), 3 * np.sin(turns), octaves=4, seed=5))
    ring = np.c_[rim * np.cos(turns), rim * np.sin(turns), np.full(180, 0.012)]
    fan = np.array([[0, 1 + k, 1 + (k + 1) % 180] for k in range(180)])
    forge.mesh("earth", np.concatenate([[[0, 0, 0.012]], ring]), fan, dark, soft=False)
    for k in range(13):
        turn, at = math.tau * (k + chance.uniform(-0.3, 0.3)) / 13, np.zeros(2)
        at = 0.55 * REACH * np.array([math.cos(turn), math.sin(turn)])
        path, long = [at], chance.integers(7, 12)
        for _ in range(long):
            turn += chance.normal(0, 0.38)
            at = at + 0.19 * np.array([math.cos(turn), math.sin(turn)])
            path.append(at)
        path = np.array(path)
        along = np.gradient(path, axis=0)
        aside = np.stack([-along[:, 1], along[:, 0]], 1) / np.linalg.norm(
            along, axis=1, keepdims=True
        )
        wide = np.linspace(0.13, 0.006, len(path))[:, None] * chance.uniform(
            0.6, 1.3, (len(path), 1)
        )
        both = np.concatenate([path + aside * wide, path - aside * wide])
        m = len(path)
        forge.mesh(
            f"crack {k}",
            np.c_[both, np.full(2 * m, 0.014)],
            np.array([[i, m + i, m + i + 1, i + 1] for i in range(m - 1)]),
            dark,
            soft=False,
        )
    floor = forge.mesh(
        "floor",
        np.array([[-9, -9, 0], [9, -9, 0], [9, 9, 0], [-9, 9, 0.0]]),
        np.array([[0, 1, 2, 3]]),
    )
    floor.is_shadow_catcher = True
    bpy.context.scene.render.film_transparent = True
    pebbles = [forge.rock(f"pebble {i}", 60 + i, stone, detail=3, cuts=9) for i in range(4)]
    r, turn = REACH * chance.uniform(0.25, 1.12, 120), chance.random(120) * math.tau
    forge.scatter(
        "pebbles",
        pebbles,
        np.c_[r * np.cos(turn), r * np.sin(turn), np.full(120, 0.02)],
        chance.random(120) * 6.3,
        chance.uniform(0.02, 0.085, 120),
        chance.integers(4, size=120),
    )
    light()
    raw = target / "crater.exr"
    forge.shoot(raw, (0.0, 0.15), (WIDE, HIGH), FINE)
    found = read(raw)
    raw.unlink()
    alpha = found["Combined"][..., 3:]
    colour = develop(
        found["Combined"][..., :3] / np.maximum(alpha, 1e-3), found["Position"] * 0, FINE
    )
    # The lower half tells how hot each spot is.
    heat = blur((found["Material Index"][..., 0] == CRACK).astype(np.float32), 1)
    glow = np.maximum(heat, 0.8 * blur(heat, 5))
    save(
        target / "crater.webp",
        np.concatenate([np.dstack([colour, alpha]), np.dstack([glow] * 3 + [glow * 0 + 1])]),
        90,
    )


# ------------------------------------------------------------------------------------------- fire


FLAMES, FLAME = (8, 4), (96, 160)  # moments across and down in the sheet, and pixels of each
RATE = 24  # moments in a second
ROUND = [(1, 0), (-1, 0), (1, 1), (-1, 1)]  # the four neighbours: how far, and along which axis


def look(field: np.ndarray, y: np.ndarray, x: np.ndarray) -> np.ndarray:
    """The field between its points."""
    high, wide = field.shape
    y, x = np.clip(y, 0, high - 1.001), np.clip(x, 0, wide - 1.001)
    j, i = y.astype(int), x.astype(int)
    a, b, at, flat = x - i, y - j, j * wide + i, field.ravel()
    above = flat[at + wide] * (1 - a) + flat[at + wide + 1] * a
    return (flat[at] * (1 - a) + flat[at + 1] * a) * (1 - b) + above * b


def slope(field: np.ndarray, axis: int) -> np.ndarray:
    return (np.roll(field, -1, axis) - np.roll(field, 1, axis)) / 2


def fire(target: Path) -> None:
    """Gas that burns while it rises: a small simulation of a flow. One unit is the picture's width.
    The room is wider and higher than the picture, or the air would come back down at its walls."""
    chance = np.random.default_rng(5)
    wide, high, fine, step = 224, 272, 128, 1 / 150
    wind, lift, burn, curl = 1.6, 7.0, 2.4, 8.0
    y, x = np.mgrid[0:high, 0:wide].astype(np.float32)
    across, above = (x + 0.5 - wide / 2) / fine, (y + 0.5) / fine
    wave = np.sin(np.fft.rfftfreq(wide) * math.tau) ** 2
    wave = -(wave + np.sin(np.fft.fftfreq(high)[:, None] * math.tau) ** 2)
    wave[np.abs(wave) < 1e-6] = 1
    calm = np.clip((high - y) / 50, 0, 1) * np.clip((x + 0.5) / 14, 0, 1)
    calm *= np.clip((wide - x - 0.5) / 14, 0, 1)
    up, side, gas = np.zeros((3, high, wide), np.float32)
    pace, start = chance.uniform(5, 15, (5, 3)), chance.random((5, 3)) * math.tau

    def carried(field: np.ndarray) -> np.ndarray:
        dy, dx = (up + wind) * step * fine, side * step * fine
        once = look(field, y - dy, x - dx)
        fixed = once + 0.5 * (field - look(once, y + dy, x + dx))
        return np.clip(fixed, once - 0.12, once + 0.12)

    count, extra, every, before = FLAMES[0] * FLAMES[1], 12, round(1 / step / RATE), 450
    seen = []
    for k in range(before + every * (count + extra)):
        source = np.zeros_like(up)
        for jet in range(5):  # they flicker, each in its own way
            strong = 0.68 + 0.2 * np.sin(pace[jet] * k * step + start[jet]).sum()
            at = 0.08 * (jet - 2) + 0.035 * math.sin(0.6 * pace[jet, 0] * k * step + start[jet, 1])
            size = 0.06 + 0.03 * strong
            far = (across - at) ** 2 + ((above - 0.12) * 1.1) ** 2
            source = np.maximum(source, strong * np.exp(-far / size**2))
        gas = np.maximum(gas, np.clip(1.5 * source, 0, 1))
        up += step * lift * gas * (1.15 - 0.3 * gas)
        up = np.where(source > 0.3, np.maximum(up, 1.1 * source), up)
        side -= step * (2.2 * side + 2.0 * across * np.exp(-(((above - 0.35) / 0.35) ** 2)))
        # Small whirls get lost between the points, so they are made stronger.
        turn = slope(up, 1) - slope(side, 0)
        east, north = slope(np.abs(turn), 1), slope(np.abs(turn), 0)
        steep = np.hypot(east, north) + 1e-5
        side += step * curl * north / steep * turn
        up -= step * curl * east / steep * turn
        # What flows in must flow out, except where gas comes from.
        press = np.fft.rfft2(slope(side, 1) + slope(up, 0) - 0.05 * source) / wave
        press = np.fft.irfft2(press, (high, wide))
        side, up = side - slope(press, 1), up - slope(press, 0)
        # Points with even and odd numbers hardly know of each other, so mix them a little.
        side, up = (v + 0.06 * sum(np.roll(v, *r) - v for r in ROUND) for v in (side, up))
        side, up, gas = carried(side) * calm, carried(up) * calm, carried(gas)
        up[:4] = np.maximum(up[:4], 0)
        gas = np.clip(gas - burn * step * (1.25 - 0.5 * np.clip(gas, 0, 1)), 0, 1) * calm
        if k >= before and (k - before) % every == 0:
            seen.append(gas)
    for k in range(extra):  # its end flows into its beginning
        seen[k] = mix(seen[count + k], seen[k], k / extra)
    left, tall = (wide - fine) // 2, fine * FLAME[1] // FLAME[0]
    shots = np.array(seen[:count])[:, :tall, left : left + fine][:, ::-1]
    shots = shots * smooth(0, 0.12, np.linspace(0, 1, tall))[:, None]
    down, right = (np.linspace(0, n - 1, m) for n, m in zip((tall, fine), FLAME[::-1], strict=True))
    down, right = np.meshgrid(down, right, indexing="ij")
    tiles = np.array([look(shot, down, right) for shot in shots])
    sheet = tiles.reshape(FLAMES[1], FLAMES[0], *FLAME[::-1]).swapaxes(1, 2)
    sheet = sheet.reshape(FLAMES[1] * FLAME[1], FLAMES[0] * FLAME[0])
    save(target / "fire.webp", np.dstack([sheet] * 3), 92)


if __name__ == "__main__":
    folder, *wanted = sys.argv[sys.argv.index("--") + 1 :]
    Path(folder).mkdir(parents=True, exist_ok=True)
    for work in (dust, crater, fire):
        if not wanted or work.__name__ in wanted:
            work(Path(folder))
