"""What sounds are made of: strings, metal, glass, stone, wind, horns and drums, all from numbers.

Nothing here is recorded. A plucked string is a wave that runs to and fro in a loop, struck things
ring with the tones of their shape, and wind is noise that is let through at a moving pitch.
"""

import numpy as np
import numpy.typing as npt

type Wave = npt.NDArray[np.float64]

RATE = 32_000  # samples per second: up to 16 kHz, which is all that these sounds have


def time(seconds: float) -> Wave:
    return np.arange(round(seconds * RATE)) / RATE


def luck(seed: int) -> np.random.Generator:
    return np.random.default_rng(seed)


def add(*parts: tuple[float, float, Wave]) -> Wave:
    """Sounds on top of each other: when each begins, how loud, and what."""
    whole = np.zeros(max(round(at * RATE) + len(wave) for at, _, wave in parts))
    for at, loud, wave in parts:
        start, end = round(at * RATE), min(round(0.08 * RATE), len(wave) // 3)
        part = loud * wave
        part[len(part) - end :] *= np.cos(np.linspace(0, np.pi / 2, end)) ** 2  # else it clicks
        whole[start : start + len(part)] += part
    return whole


def fall(t: Wave, soon: float, attack: float = 0.002) -> Wave:
    """Loud at once, and down to a third after `soon` seconds."""
    return np.minimum(t / attack, 1.0) * np.exp(-t / soon)


def swell(t: Wave, up: float, down: float) -> Wave:
    """Slowly there and slowly gone, within the length of `t`."""
    end = t[-1] if len(t) else 0.0
    rise, sink = np.clip(t / up, 0, 1), np.clip((end - t) / down, 0, 1)
    return np.sin(rise * np.pi / 2) ** 2 * np.sin(sink * np.pi / 2) ** 2


def through(wave: Wave, low: float, high: float, soft: float = 0.35) -> Wave:
    """Only the pitches from `low` to `high`. `soft` is how gently it ends there, in octaves."""
    size = 2 * len(wave)
    pitch = np.log2(np.maximum(np.fft.rfftfreq(size, 1 / RATE), 1.0))
    gain = 1 / (1 + np.exp((np.log2(low) - pitch) / (soft / 3)))
    gain *= 1 / (1 + np.exp((pitch - np.log2(high)) / (soft / 3)))
    return np.fft.irfft(np.fft.rfft(wave, size) * gain, size)[: len(wave)]


def hiss(seconds: float, seed: int, low: float, high: float, dark: float = 0.5) -> Wave:
    """Noise. The higher `dark`, the less of the high pitches."""
    size = round(seconds * RATE)
    pitch = np.maximum(np.fft.rfftfreq(2 * size, 1 / RATE), 20.0)
    chance = luck(seed)
    tones = chance.normal(size=len(pitch)) + 1j * chance.normal(size=len(pitch))
    wave = through(np.fft.irfft(tones * pitch**-dark, 2 * size)[:size], low, high)
    return wave / (np.abs(wave).max() + 1e-9)


def whoosh(seconds: float, seed: int, path: list[float], width: float = 0.5) -> Wave:
    """Wind whose pitch goes along `path`, evenly in time. `width` is in octaves."""
    frame, hop = 1024, 256
    size = round(seconds * RATE) + frame
    noise, wave = luck(seed).normal(size=size + frame), np.zeros(size + frame)
    window = np.hanning(frame)
    pitch = np.log2(np.maximum(np.fft.rfftfreq(frame, 1 / RATE), 1.0))
    way = np.log2(path)
    for start in range(0, size, hop):
        middle = np.interp(start / size, np.linspace(0, 1, len(way)), way)
        tones = np.fft.rfft(noise[start : start + frame] * window)
        tones *= np.exp(-(((pitch - middle) / width) ** 2)) * 2 ** (-0.5 * middle)
        wave[start : start + frame] += np.fft.irfft(tones, frame) * window
    wave = wave[: round(seconds * RATE)]
    return wave / (np.abs(wave).max() + 1e-9)


def ring(seconds: float, tones: list[tuple[float, float, float]]) -> Wave:
    """Something that was struck: pitch, loudness, and how many seconds each tone lasts."""
    t = time(seconds)
    wave = np.zeros_like(t)
    for pitch, loud, soon in tones:
        if pitch < 0.47 * RATE:
            wave += loud * np.sin(2 * np.pi * pitch * t) * np.exp(-t / soon)
    return wave * np.minimum(t / 0.0006, 1.0)


def shape(
    seed: int, count: int, low: float, high: float, soon: float, dull: float = 0.7
) -> list[tuple[float, float, float]]:
    """The tones of a thing without a clear pitch: metal, glass or stone. High ones end sooner."""
    chance = luck(seed)
    pitch = np.exp(chance.uniform(np.log(low), np.log(high), count))
    loud = chance.uniform(0.35, 1.0, count) * (low / pitch) ** 0.35 / np.sqrt(count)
    last = soon * chance.uniform(0.5, 1.4, count) * (low / pitch) ** dull
    return list(zip(pitch.tolist(), loud.tolist(), last.tolist(), strict=True))


def boom(seconds: float, start: float, end: float, soon: float, drop: float = 0.04) -> Wave:
    """A deep blow whose pitch falls. Overdriven, so that small loudspeakers have something, too."""
    t = time(seconds)
    pitch = end + (start - end) * np.exp(-t / drop)
    wave = np.sin(2 * np.pi * np.cumsum(pitch) / RATE) * fall(t, soon, 0.001)
    return np.tanh(2.6 * wave) * 0.8


def pluck(seconds: float, pitch: float, seed: int, bright: float = 0.5, soon: float = 1.0) -> Wave:
    """A string (Karplus and Strong): one period of noise that is blurred each time it comes by."""
    period = max(round(RATE / pitch), 2)
    loop = luck(seed).uniform(-1, 1, period)
    for _ in range(round(4 * (1 - bright))):  # a soft finger
        loop = 0.5 * (loop + np.roll(loop, 1))
    loop -= loop.mean()
    turns = int(seconds * RATE / period) + 1
    keep, whole = np.exp(-period / RATE / soon), np.empty((turns, period))
    for turn in range(turns):
        whole[turn] = loop
        loop = keep * ((0.5 + 0.45 * bright) * loop + (0.5 - 0.45 * bright) * np.roll(loop, 1))
    wave = whole.ravel()[: round(seconds * RATE)]
    # Whole samples make high strings a little out of tune: stretch it to the true pitch.
    true = np.arange(len(wave)) * pitch * period / RATE
    return np.interp(true, np.arange(len(wave)), wave, right=0.0) / (np.abs(wave).max() + 1e-9)


def voices(
    seconds: float, pitch: float, seed: int, high: float, count: int = 5, spread: float = 0.006
) -> Wave:
    """Many players on one tone, none quite in tune: the sound of strings or a choir."""
    t, chance = time(seconds), luck(seed)
    wave = np.zeros_like(t)
    for _ in range(count):
        own = pitch * (1 + chance.normal(0, spread))
        sway = 0.0022 * np.sin(2 * np.pi * (chance.uniform(4.2, 5.8) * t + chance.random()))
        phase = 2 * np.pi * (own * t + own * np.cumsum(sway) / RATE + chance.random())
        for k in range(1, int(min(3.0 * high, 0.46 * RATE) / own) + 1):
            wave += np.sin(k * phase + chance.uniform(0, 6.28)) / k / (1 + (k * own / high) ** 2)
    return wave / (np.abs(wave).max() + 1e-9)


def horn(
    seconds: float, pitch: float, seed: int, bright: float = 1.0, attack: float = 0.09
) -> Wave:
    """Brass: the louder it is blown, the more high tones it has."""
    t, chance = time(seconds), luck(seed)
    blown = swell(t, attack, 0.30 * seconds) * (0.86 + 0.14 * np.clip(t / 0.5, 0, 1))
    wave = np.zeros_like(t)
    for player in range(3):
        bend = 1 - 0.03 * np.exp(-t / 0.035) + 0.0025 * np.sin(2 * np.pi * 4.8 * t + player)
        own = pitch * bend * (1 + chance.normal(0, 0.0025))
        phase = 2 * np.pi * np.cumsum(own) / RATE + chance.uniform(0, 6.28)
        for k in range(1, int(min(7000.0, 0.46 * RATE) / pitch) + 1):
            wave += (
                blown * np.sin(k * phase) * np.exp(-(k - 1) * pitch / (bright * 900 * blown + 60))
            )
    return wave / (np.abs(wave).max() + 1e-9)


def drum(seconds: float, pitch: float, seed: int, soon: float = 0.35) -> Wave:
    """A large drum: its skin has tones that do not fit together, and the stick gives a slap."""
    skin = ring(
        seconds,
        [(pitch * r, 1.0 / (1 + i), soon / r) for i, r in enumerate((1.59, 2.14, 2.3, 2.65, 2.92))],
    )
    slap = hiss(0.05, seed, 300, 5000) * fall(time(0.05), 0.012)
    return add((0, 1.0, boom(seconds, 1.9 * pitch, pitch, soon)), (0, 0.45, skin), (0, 0.5, slap))


def crumbs(
    seconds: float, seed: int, count: int, low: float, high: float, soon: float, late: float = 1.0
) -> Wave:
    """Many small pieces that fall and break. Most of them early; `late` spreads them out."""
    chance, parts = luck(seed), []
    for i in range(count):
        at = (seconds - 0.12) * chance.random() ** (1.8 / late)
        size = chance.random() ** 2  # a few large ones
        base = low * (high / low) ** (1 - size) * 0.7
        piece = ring(0.12, shape(seed * 1000 + i, 5, base, 3.0 * base, soon))
        parts.append((at, (0.25 + size) * np.exp(-1.2 * at / seconds), piece))
    return add(*parts, (0, 0.0, time(seconds)))


def room(wave: Wave, seconds: float, share: float, high: float = 5000.0, seed: int = 9) -> Wave:
    """The echo of a valley. High pitches are gone first."""
    t = time(seconds)
    echo = hiss(seconds, seed, 180, high, 0.6) * np.exp(-6.0 * t / seconds)
    echo[: round(0.008 * RATE)] = 0.0
    size = len(wave) + len(echo)
    wet = np.fft.irfft(np.fft.rfft(wave, size) * np.fft.rfft(echo, size), size)
    wet *= share * np.sqrt((wave**2).sum() / max((wet**2).sum(), 1e-12))
    wet[: len(wave)] += wave
    return wet


def loudness(wave: Wave) -> float:
    """How loud the loudest tenth of a second is for an ear, in decibels below the most there is."""
    size = 2 * len(wave)
    pitch = np.fft.rfftfreq(size, 1 / RATE)
    ear = pitch**2 / (pitch**2 + 110.0**2) * (1 + 0.6 * pitch**2 / (pitch**2 + 1700.0**2))
    heard = np.fft.irfft(np.fft.rfft(wave, size) * ear, size)[: len(wave)] ** 2
    width = min(RATE // 10, len(wave))
    sums = np.cumsum(np.concatenate([[0.0], heard]))
    return float(10 * np.log10((sums[width:] - sums[:-width]).max() / width + 1e-12))


def finished(wave: Wave, loud: float) -> Wave:
    """As loud as asked, without clicks and silence at its end, and nothing beyond the limit."""
    wave = through(wave, 45.0, 15_000.0)
    heard = np.nonzero(np.abs(wave) > 0.005 * np.abs(wave).max())[0][-1]
    wave = wave[: heard + 1]
    edge = min(round(0.012 * RATE), len(wave) // 4)
    wave[-edge:] *= np.linspace(1, 0, edge)
    for _ in range(3):  # holding back the peaks makes it quieter again
        wave = wave * 10 ** ((loud - loudness(wave)) / 20)
        over = np.abs(wave) > 0.7
        wave[over] = np.sign(wave[over]) * (0.7 + 0.28 * np.tanh((np.abs(wave[over]) - 0.7) / 0.28))
    return wave
