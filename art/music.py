"""The music: a calm layer, and a battle that comes on top of it. Both are 24 bars in D minor.

They have the same length and the same chords, so the client can play them at once and only turn the
second one up. What rings on after the last bar is laid under the first one, so nobody hears a seam.
"""

import numpy as np
from synth import (
    RATE,
    Wave,
    add,
    drum,
    fall,
    hiss,
    horn,
    loudness,
    luck,
    pluck,
    ring,
    room,
    swell,
    time,
    voices,
    whoosh,
)

BEAT = 60 / 84  # seconds
BAR = 4 * BEAT
# One chord for each bar, as steps above D: its root, and the tones on top. A sentence of eight bars
# comes three times, and each time something is new.
CHORDS = [
    (0, (0, 3, 7)),  # D minor
    (-4, (-4, 0, 3)),  # B flat
    (3, (3, 7, 10)),  # F
    (-2, (-2, 2, 5)),  # C
    (0, (0, 3, 7)),
    (5, (5, 8, 12)),  # G minor
    (-4, (-4, 0, 3)),
    (-5, (-5, -1, 2)),  # A, which leads back
]
BARS = 3 * len(CHORDS)
# The melody: bar, beat, length in beats, steps above D.
TUNE = [
    *((0, 0, 3, 7), (0, 3, 1, 5), (1, 0, 2, 3), (1, 2, 2, 0)),
    *((2, 0, 3, 3), (2, 3, 1, 5), (3, 0, 4, 2)),
    *((4, 0, 2, 7), (4, 2, 1, 10), (4, 3, 1, 12), (5, 0, 3, 8), (5, 3, 1, 7)),
    *((6, 0, 2, 3), (6, 2, 2, 5), (7, 0, 4, 2)),
]


def tone(steps: float, octave: int = 0) -> float:
    return 146.83 * 2 ** (steps / 12 + octave)


def flute(seconds: float, pitch: float, seed: int) -> Wave:
    t = time(seconds)
    sway = 0.004 * np.sin(2 * np.pi * 5.0 * t) * np.clip((t - 0.25) / 0.4, 0, 1)
    phase = 2 * np.pi * np.cumsum(pitch * (1 + sway)) / RATE
    body = (
        np.sin(phase)
        + 0.30 * np.sin(2 * phase)
        + 0.10 * np.sin(3 * phase)
        + 0.03 * np.sin(4 * phase)
    )
    breath = whoosh(seconds, seed, [pitch * 2, pitch * 2], 0.25)
    return (body + 0.10 * breath) * swell(t, 0.08, min(0.25, 0.4 * seconds))


def around(wave: Wave) -> Wave:
    """What is longer than the piece goes to its beginning, so that it can be played in a circle."""
    size = round(BARS * BAR * RATE)
    whole = np.zeros(size)
    for start in range(0, len(wave), size):
        part = wave[start : start + size]
        whole[: len(part)] += part
    return whole


def wide(left: Wave, right: Wave) -> Wave:
    """Two channels: each side also hears a little of the other."""
    return np.stack([left + 0.35 * right, right + 0.35 * left], 1)


def calm() -> Wave:
    left, right = [(0.0, 0.0, time(1.0))], [(0.0, 0.0, time(1.0))]
    for bar in range(BARS):
        root, chord = CHORDS[bar % 8]
        at, part = bar * BAR, bar // 8
        long = BAR + 1.6
        for k, step in enumerate(chord):  # strings: a warm carpet
            pad = voices(long, tone(step, 0), bar % 8 * 10 + k, 750) * swell(time(long), 1.1, 1.6)
            (left if k % 2 else right).append((at, 0.13, pad))
        low = voices(long, tone(root, -1), 100 + bar % 8, 380, 3) * swell(time(long), 0.7, 1.5)
        left.append((at, 0.16, low))
        right.append((at, 0.16, low))
        tones = [root, *chord, *(s + 12 for s in chord)]
        way = (0, 2, 4, 5, 6, 5, 4, 2) if bar % 2 else (0, 1, 3, 4, 5, 4, 3, 1)
        for k, which in enumerate(way):  # a harp: up and down again
            string = pluck(1.9, tone(tones[which], 1), 500 + which, 0.55, 0.7)
            loud = (0.20 if part else 0.15) * (1.15 if k == 0 else 0.85)
            (left if k % 2 else right).append((at + k * BEAT / 2 + 0.012 * (k % 3), loud, string))
    for part in (1, 2):  # the flute waits for the second time
        for bar, beat, long, step in TUNE:
            note = flute(long * BEAT + 0.12, tone(step, 1 if part == 1 else 2), bar)
            at = (8 * part + bar) * BAR + beat * BEAT
            right.append((at, 0.17 if part == 1 else 0.10, note))
            if part == 2:
                left.append((at, 0.15, flute(long * BEAT + 0.12, tone(step - 12, 2), 50 + bar)))
    return wide(
        *(around(room(add(*side), 2.6, 0.55, 4200, seed)) for seed, side in ((3, left), (4, right)))
    )


def battle() -> Wave:
    left, right = [(0.0, 0.0, time(1.0))], [(0.0, 0.0, time(1.0))]
    beats = {"low": (0, 1.5, 2, 3.5), "high": (0.5, 1, 2.5, 3, 3.25, 3.75)}
    for bar in range(BARS):
        root, chord = CHORDS[bar % 8]
        at, part = bar * BAR, bar // 8
        for beat in beats["low"]:  # drums of war
            both = drum(1.1, 52, int(10 * beat), 0.34)
            left.append((at + beat * BEAT, 0.42, both))
            right.append((at + beat * BEAT, 0.42, both))
        for k, beat in enumerate(beats["high"]):
            (left if k % 2 else right).append(
                (at + beat * BEAT, 0.20, drum(0.5, 104 + 9 * (k % 3), k, 0.12))
            )
        if bar % 4 == 3:  # a roll that leads on
            for k in range(8):
                right.append((at + (3 + k / 8) * BEAT, 0.10 + 0.03 * k, drum(0.4, 86, k, 0.1)))
        for k in range(8):  # low strings, bowed short
            step = root if k % 4 else root - 12
            bow = voices(0.30, tone(step, 0), 900 + k % 4, 1300, 4) * fall(time(0.30), 0.13, 0.012)
            left.append((at + k * BEAT / 2, 0.26 if k % 4 else 0.32, bow))
            if k in (0, 3, 6):
                high = voices(0.28, tone(chord[k // 3], 1), 950 + k, 2200, 4) * fall(
                    time(0.28), 0.11, 0.012
                )
                right.append((at + k * BEAT / 2, 0.20, high))
        if part:  # horns hold the chord, and in the end they have the melody
            for k, step in enumerate(chord[:2] if part == 1 else (root,)):
                (left if k else right).append(
                    (at, 0.15, horn(BAR + 0.2, tone(step, 0), k, 0.6, 0.12))
                )
    for bar, beat, long, step in TUNE:
        note = horn(long * BEAT + 0.15, tone(step, 0), bar, 1.0, 0.05)
        for side, loud in ((left, 0.24), (right, 0.17)):
            side.append(((16 + bar) * BAR + beat * BEAT, loud, note))
    return wide(
        *(around(room(add(*side), 1.9, 0.40, 5000, seed)) for seed, side in ((5, left), (6, right)))
    )


def forest() -> Wave:
    """Wind in the leaves, a river far away, and birds. 32 seconds in a circle."""
    seconds, seam, sides = 32.0, 4.0, []
    for side in range(2):
        t = time(seconds + seam)
        gusts = 0.55 + 0.45 * np.sin(2 * np.pi * 2 * t / seconds + side) * np.sin(
            2 * np.pi * 5 * t / seconds
        )
        wind = hiss(seconds + seam, 10 + side, 180, 1500, 0.8) * gusts
        leaves = hiss(seconds + seam, 20 + side, 2200, 9000, 0.4) * gusts**2
        river = hiss(seconds + seam, 30 + side, 350, 2600, 0.7)
        bed = 0.55 * wind + 0.16 * leaves + 0.16 * river
        size, over = round(seconds * RATE), round(seam * RATE)
        fade = np.linspace(0, 1, over)
        bed[:over] = bed[:over] * np.sqrt(fade) + bed[size : size + over] * np.sqrt(1 - fade)
        sides.append(bed[:size])
    chance = luck(77)
    for _ in range(26):
        song, far = _bird(int(chance.integers(1000))), chance.uniform(0.02, 0.10)
        song = room(song, 0.9, 0.7, 5000)
        start, place = int(chance.integers(0, len(sides[0]))), chance.random()
        spots = (start + np.arange(len(song))) % len(sides[0])
        for side in range(2):
            sides[side][spots] += far * (place if side else 1 - place) * song
    return np.stack(sides, 1)


def _bird(seed: int) -> Wave:
    """A few chirps: a whistle that jumps up and down, faster than one can follow."""
    chance = luck(seed)
    base, kind, parts, at = chance.uniform(2300, 4600), chance.integers(3), [], 0.0
    for _ in range(int(chance.integers(2, 7))):
        long = chance.uniform(0.05, 0.16)
        t = time(long)
        bend = {
            0: 1 + 0.35 * t / long,
            1: 1.3 - 0.4 * t / long,
            2: 1 + 0.16 * np.sin(2 * np.pi * 26 * t),
        }[int(kind)]
        parts.append(
            (
                at,
                1.0,
                np.sin(2 * np.pi * np.cumsum(base * bend) / RATE)
                * swell(t, 0.3 * long, 0.5 * long),
            )
        )
        at += long + chance.uniform(0.03, 0.14)
    return add(*parts)


def levelled(wave: Wave, loud: float) -> Wave:
    """Both channels as loud as asked, held below the limit."""
    wave = wave * 10 ** ((loud - loudness(wave.mean(1))) / 20)
    return np.tanh(wave / 0.95) * 0.95


def victory(_: int) -> Wave:
    brass = [
        (0, 0.5, (0, 7)),
        (0.5, 0.25, (5, 9)),
        (0.75, 0.25, (7, 11)),
        (1.0, 1.0, (9, 14)),
        (2.0, 1.0, (7, 12)),
        (3.0, 3.6, (6, 9, 14, 18)),
    ]
    parts = [
        (at * BEAT, 0.7, horn(long * BEAT + 0.2, tone(step, 0), k, 1.4, 0.03))
        for k, (at, long, chord) in enumerate(brass)
        for step in chord
    ]
    parts += [
        (3 * BEAT, 0.35, voices(3.0, tone(step, 0), step + 40, 1800) * swell(time(3.0), 0.1, 2.0))
        for step in (-12, 2, 6, 9)
    ]
    parts += [(at * BEAT, 0.9, drum(1.2, 50, k)) for k, at in enumerate((0, 1, 2, 2.5, 2.75, 3))]
    parts += [
        ((3 + k / 6) * BEAT, 0.5, pluck(1.8, tone(step, 1), k, 0.7, 0.7))
        for k, step in enumerate((2, 6, 9, 14, 18, 21, 26))
    ]
    parts.append(
        (3 * BEAT, 0.35, ring(2.5, [(f, 0.3, 0.9) for f in (3100, 4270, 5230, 6890, 8020)]))
    )
    return room(add(*parts), 2.6, 0.5)


def defeat(_: int) -> Wave:
    chords = [(0, 1.5, (0, 3, 7)), (1.5, 1.5, (-2, 2, 5)), (3.0, 4.0, (-7, -4, 0, 5))]
    parts = [
        (
            at * BEAT,
            0.45,
            voices(long * BEAT + 0.8, tone(step, 0), k * 9 + step, 900)
            * swell(time(long * BEAT + 0.8), 0.15, 0.9),
        )
        for k, (at, long, chord) in enumerate(chords)
        for step in chord
    ]
    parts += [
        (at * BEAT, 0.5, horn(long * BEAT + 0.3, tone(step, -1), k, 0.6, 0.1))
        for k, (at, long, step) in enumerate(((0, 1.5, 0), (1.5, 1.5, -2), (3.0, 4.0, -7)))
    ]
    parts += [(at * BEAT, 0.9, drum(1.4, 44, k, 0.5)) for k, at in enumerate((0, 1.5, 3.0))]
    return room(add(*parts), 3.0, 0.55, 3000)
