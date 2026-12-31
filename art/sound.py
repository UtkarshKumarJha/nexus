"""Every sound of the game, from numbers (see synth.py), and its music.

uv run python art/sound.py godot_client/assets/sounds [NAME ...]

Each sound has a few variants, so that ten arrows in a row do not sound like a machine. Files are
NAME_1.wav and so on. How loud they are to each other is decided here, in LIST. Music and the forest
are loops, in Ogg Vorbis, which needs ffmpeg.
"""

import math
import subprocess
import sys
import wave as wav
from collections.abc import Callable
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))

import music
from synth import (
    RATE,
    Wave,
    add,
    boom,
    crumbs,
    drum,
    fall,
    finished,
    hiss,
    horn,
    luck,
    pluck,
    ring,
    room,
    shape,
    swell,
    through,
    time,
    voices,
    whoosh,
)

D3, F3, A3, C4, D4, F4, G4, A4 = (440 * 2 ** (n / 12) for n in (-19, -16, -12, -9, -7, -4, -2, 0))


def bell(seconds: float, pitch: float, soon: float = 0.6) -> Wave:
    """Clear and soft, for everything that heals or rewards."""
    parts = (
        (1.0, 1.0, 1.0),
        (2.0, 0.45, 0.6),
        (2.99, 0.22, 0.4),
        (4.1, 0.12, 0.25),
        (6.8, 0.05, 0.12),
    )
    return ring(seconds, [(pitch * r, loud, soon * last) for r, loud, last in parts])


def glitter(seconds: float, seed: int, count: int, low: float = 2500, high: float = 7000) -> Wave:
    chance = luck(seed)
    at = np.sort(chance.random(count)) * (seconds - 0.25)
    return add(
        *((a, chance.uniform(0.2, 0.8), bell(0.25, chance.uniform(low, high), 0.07)) for a in at)
    )


# ------------------------------------------------------------------------------------------ attacks


def bow(i: int) -> Wave:
    string = pluck(0.30, 128 + 9 * i, i, 0.75, 0.05) * fall(time(0.30), 0.07)
    snap = ring(0.08, shape(i, 7, 500, 3200, 0.018))
    flight = whoosh(0.22, i, [1800, 4200, 2600], 0.45) * swell(time(0.22), 0.03, 0.17)
    return add((0, 0.9, string), (0, 0.6, snap), (0.012, 0.55, flight))


def arrow_hit(i: int) -> Wave:
    dull = boom(0.16, 210 + 20 * i, 95, 0.035)
    flesh = hiss(0.12, i, 250, 2600, 0.8) * fall(time(0.12), 0.022)
    wood = ring(0.12, shape(40 + i, 6, 380, 1900, 0.025))
    return add((0, 0.7, dull), (0, 0.8, flesh), (0.004, 0.5, wood))


def hammer(i: int) -> Wave:
    swing = whoosh(0.16, i, [350, 900, 1500], 0.6) * swell(time(0.16), 0.10, 0.05)
    blow = add(
        (0, 1.0, boom(0.45, 170, 58 + 4 * i, 0.11)),
        (0, 0.8, hiss(0.20, i, 150, 3800, 0.8) * fall(time(0.20), 0.03)),
        (0, 0.55, ring(0.55, shape(60 + i, 14, 260, 4200, 0.22))),
        (0.02, 0.35, crumbs(0.35, i, 9, 300, 2200, 0.02)),
    )
    return add((0, 0.35, swing), (0, 1.0, blow))  # the client shows an attack from the blow on


def staff(i: int) -> Wave:
    pitch = (D4, F4, G4)[i % 3]
    note = add((0, 1.0, bell(0.40, 2 * pitch, 0.10)), (0, 0.5, pluck(0.4, pitch, i, 0.4, 0.12)))
    air = whoosh(0.28, i, [900, 3000, 5200], 0.5) * swell(time(0.28), 0.05, 0.22)
    return add((0, 0.7, note), (0, 0.5, air))


def leaf_hit(i: int) -> Wave:
    leaves = hiss(0.22, i, 1400, 8000, 0.2) * fall(time(0.22), 0.05, 0.004)
    return add(
        (0, 0.7, leaves), (0, 0.6, boom(0.14, 240, 130, 0.03)), (0, 0.4, bell(0.2, 2 * A4, 0.05))
    )


def steel(i: int) -> Wave:
    clash = ring(0.22, shape(80 + i, 12, 900, 7500, 0.09))
    return add(
        (0, 0.9, clash),
        (0, 0.5, hiss(0.05, i, 900, 6000) * fall(time(0.05), 0.01)),
        (0, 0.4, boom(0.1, 220, 120, 0.02)),
    )


def spark(i: int) -> Wave:
    t = time(0.22)
    pitch = 700 + 1500 * np.exp(-t / 0.05) + 60 * i
    zap = np.sin(2 * np.pi * np.cumsum(pitch) / RATE + 1.6 * np.sin(2 * np.pi * 310 * t)) * fall(
        t, 0.05
    )
    return add((0, 0.7, zap), (0, 0.5, whoosh(0.2, i, [2500, 5000], 0.4) * fall(time(0.2), 0.06)))


def tower(i: int) -> Wave:
    t = time(0.75)
    pitch = 150 + (1500 - 120 * i) * np.exp(-t / 0.07)
    phase = 2 * np.pi * np.cumsum(pitch) / RATE
    beam = np.tanh(2.2 * (np.sin(phase) + 0.5 * np.sin(2.01 * phase))) * fall(t, 0.16)
    glass = ring(0.6, shape(100 + i, 10, 1300, 6500, 0.22))
    return add(
        (0, 0.6, beam),
        (0, 0.55, glass),
        (0, 0.7, boom(0.4, 220, 70, 0.10)),
        (0, 0.4, whoosh(0.5, i, [5000, 1200, 500], 0.6) * fall(time(0.5), 0.14)),
    )


def tower_hit(i: int) -> Wave:
    burst = hiss(0.5, i, 120, 5500, 0.9) * fall(time(0.5), 0.09)
    return add(
        (0, 0.9, boom(0.45, 190, 62, 0.12)),
        (0, 0.8, burst),
        (0.01, 0.4, crumbs(0.45, i, 12, 1500, 6000, 0.04)),
    )


def wall(i: int) -> Wave:
    knock = ring(0.2, shape(120 + i, 10, 170, 1700, 0.035))
    return add(
        (0, 1.0, knock),
        (0, 0.6, boom(0.15, 160, 85, 0.035)),
        (0.03, 0.55, crumbs(0.42, 7 + i, 12, 350, 2600, 0.018)),
    )


def soldier_down(i: int) -> Wave:
    rattle = add(
        *(
            (0.05 * k + 0.02 * i, 0.7**k, ring(0.12, shape(200 + 7 * i + k, 8, 700, 5000, 0.04)))
            for k in range(4)
        )
    )
    return add(
        (0, 0.9, boom(0.22, 150, 75, 0.05)),
        (0.01, 0.5, rattle),
        (0, 0.5, hiss(0.2, i, 200, 2000, 0.8) * fall(time(0.2), 0.05)),
    )


# ---------------------------------------------------------------------------------------- abilities


def lance(i: int) -> Wave:
    throw = whoosh(0.42, i, [500, 1800, 6000], 0.55) * swell(time(0.42), 0.20, 0.18)
    glass = add(
        (0, 1.0, ring(0.7, shape(140 + i, 9, 1500, 7000, 0.35))), (0, 0.6, bell(0.7, 2 * D4, 0.25))
    )
    return room(
        add((0, 0.9, throw), (0.10, 0.6, glass), (0.10, 0.6, boom(0.3, 260, 90, 0.06))), 0.7, 0.25
    )


def lance_hit(i: int) -> Wave:
    shatter = add(
        (0, 1.0, ring(0.35, shape(160 + i, 16, 1400, 9000, 0.12))),
        (0.015, 0.9, crumbs(0.55, 20 + i, 22, 2200, 8000, 0.05)),
    )
    return room(
        add(
            (0, 0.9, shatter),
            (0, 0.9, boom(0.32, 210, 68, 0.08)),
            (0, 0.6, hiss(0.1, i, 400, 7000) * fall(time(0.1), 0.02)),
        ),
        0.6,
        0.2,
    )


def slipstep(i: int) -> Wave:
    there = whoosh(0.30, i, [700, 3800, 1500], 0.5) * swell(time(0.30), 0.08, 0.20)
    flutter = there * (0.65 + 0.35 * np.sin(2 * np.pi * 34 * time(0.30)))  # wings
    return add(
        (0, 1.0, flutter),
        (0.07, 0.35, whoosh(0.3, 30 + i, [2500, 6500, 3500], 0.35) * swell(time(0.3), 0.06, 0.22)),
    )


def lancefall(i: int) -> Wave:
    chance = luck(i)
    parts = [(0.0, 0.9, whoosh(0.55, i, [6500, 2500, 900], 0.55) * swell(time(0.55), 0.35, 0.15))]
    for k in range(17):  # they come down for two seconds
        at = 0.34 + 0.112 * k + chance.uniform(-0.03, 0.03)
        strike = add(
            (0, 0.7, ring(0.3, shape(300 + k, 11, 1300, 8000, 0.10))),
            (0, 0.8, boom(0.22, 230, 80 + 9 * (k % 4), 0.05)),
            (0.01, 0.4, crumbs(0.25, 300 + k, 8, 1800, 7000, 0.03)),
        )
        parts.append((at, chance.uniform(0.45, 0.8), strike))
    return room(add(*parts), 1.1, 0.35)


def quake(i: int) -> Wave:
    crack = hiss(0.25, i, 200, 6000, 0.7) * fall(time(0.25), 0.04)
    return room(
        add(
            (0, 1.0, boom(0.8, 150, 44, 0.24, 0.05)),
            (0, 0.9, crack),
            (0.03, 0.9, crumbs(0.95, i, 34, 160, 2400, 0.03)),
            (0, 0.35, ring(0.5, shape(180 + i, 9, 300, 2600, 0.18))),
        ),
        0.9,
        0.3,
    )


def avalanche(i: int) -> Wave:
    leap = whoosh(0.62, i, [220, 700, 1800, 900], 0.7) * swell(time(0.62), 0.30, 0.20)
    return add(
        (0, 0.9, leap),
        (0, 0.7, boom(0.35, 120, 60, 0.08)),
        (0.02, 0.5, crumbs(0.45, i, 12, 250, 1800, 0.02)),
    )


def avalanche_land(i: int) -> Wave:
    return room(
        add(
            (0, 1.0, boom(1.2, 170, 40, 0.36, 0.06)),
            (0.0, 1.0, hiss(0.4, i, 120, 5000, 0.9) * fall(time(0.4), 0.09)),
            (0.03, 1.0, crumbs(1.5, 5 + i, 60, 120, 2000, 0.04, 1.3)),
            (0.10, 0.5, boom(0.6, 110, 48, 0.16)),
        ),
        1.3,
        0.35,
    )


def bulwark(i: int) -> Wave:
    plate = ring(
        1.1,
        [
            (196, 1.0, 0.5),
            (293, 0.8, 0.45),
            (440, 0.5, 0.35),
            (587, 0.5, 0.3),
            (1175, 0.3, 0.2),
            (1870, 0.2, 0.12),
            (2960, 0.15, 0.08),
        ],
    )
    rise = whoosh(0.5, i, [300, 1200, 2800], 0.5) * swell(time(0.5), 0.12, 0.35)
    return room(
        add(
            (0, 0.8, plate),
            (0, 0.6, boom(0.4, 130, 65, 0.09)),
            (0, 0.5, rise),
            (0.1, 0.25, glitter(0.7, i, 10)),
        ),
        0.9,
        0.3,
    )


def snare(i: int) -> Wave:
    whip = whoosh(0.34, i, [350, 900, 5500, 1500], 0.4) * swell(time(0.34), 0.18, 0.12)
    leaves = hiss(0.3, 40 + i, 1800, 9000, 0.1) * swell(time(0.3), 0.05, 0.22)
    return add(
        (0, 1.0, whip),
        (0.06, 0.4, leaves),
        (0.16, 0.5, ring(0.1, shape(220 + i, 6, 500, 2500, 0.02))),
    )


def snare_hit(i: int) -> Wave:
    creaks, at, gap = [], 0.0, 0.030  # wood that bends gives way in small steps, ever faster
    for k in range(20):
        creaks.append(
            (
                at,
                0.5 + 0.5 * math.sin(math.pi * k / 20),
                ring(0.07, shape(240 + k % 3, 7, 330 + 14 * k, 2100, 0.018)),
            )
        )
        at += gap
        gap *= 0.93
    leaves = hiss(0.5, i, 1500, 8000, 0.2) * swell(time(0.5), 0.02, 0.4)
    return room(
        add((0, 0.9, boom(0.25, 180, 80, 0.06)), (0, 1.0, add(*creaks)), (0, 0.35, leaves)),
        0.5,
        0.2,
    )


def mend(i: int) -> Wave:
    notes = add(
        *(
            (0.075 * k, 0.9, bell(0.9, pitch, 0.35))
            for k, pitch in enumerate((2 * F4, 2 * A4, 4 * C4, 4 * F4))
        )
    )
    breath = whoosh(0.8, i, [1500, 3500, 5000], 0.4) * swell(time(0.8), 0.2, 0.5)
    return room(add((0, 0.8, notes), (0, 0.25, breath), (0.15, 0.3, glitter(0.7, i, 12))), 1.0, 0.4)


def wildbloom(i: int) -> Wave:
    t = time(3.6)
    pad = sum(voices(3.6, pitch, k, 1600) for k, pitch in enumerate((F3, C4, F4, A4)))
    harp = add(
        *(
            (0.10 + 0.055 * k, 0.8 - 0.03 * k, pluck(1.4, F3 * 2 ** (n / 12), k, 0.7, 0.5))
            for k, n in enumerate((0, 4, 7, 12, 16, 19, 24, 28, 31, 36))
        )
    )
    growing = (
        hiss(1.6, i, 1200, 7500, 0.3)
        * swell(time(1.6), 0.25, 1.2)
        * (0.7 + 0.3 * np.sin(2 * np.pi * 9 * time(1.6)))
    )
    return room(
        add(
            (0, 0.30, pad * swell(t, 0.5, 2.0)),
            (0, 0.9, harp),
            (0, 0.35, growing),
            (0.0, 0.6, boom(0.5, 130, 60, 0.12)),
            (0.7, 0.3, glitter(2.4, i, 26)),
        ),
        1.4,
        0.4,
    )


def renew(i: int) -> Wave:
    beat = add((0, 1.0, boom(0.2, 120, 62, 0.06)), (0.17, 0.7, boom(0.2, 105, 56, 0.06)))
    warm = sum(voices(1.1, pitch, 3 + k, 1400) for k, pitch in enumerate((D4, A4))) * swell(
        time(1.1), 0.25, 0.7
    )
    return room(
        add(
            (0, 0.9, beat),
            (0.08, 0.25, warm),
            (0.2, 0.5, bell(0.8, 2 * A4, 0.3)),
            (0.28, 0.4, bell(0.8, 4 * D4, 0.3)),
        ),
        0.9,
        0.35,
    )


def wellspring(i: int) -> Wave:
    chance, drops = luck(i), []
    for _ in range(26):  # a bubble rings higher while it closes
        t, base = time(0.09), chance.uniform(420, 1500)
        drop = np.sin(2 * np.pi * np.cumsum(base * (1 + 7 * t)) / RATE) * fall(t, 0.025)
        drops.append((1.1 * chance.random() ** 1.3, chance.uniform(0.2, 0.7), drop))
    chord = add(
        *(
            (0.05 * k, 0.6, bell(1.4, pitch, 0.55))
            for k, pitch in enumerate((D4, A4, 2 * D4, 2 * F4))
        )
    )
    flow = (
        hiss(1.3, i, 700, 5000, 0.5)
        * swell(time(1.3), 0.15, 0.9)
        * (0.75 + 0.25 * np.sin(2 * np.pi * 13 * time(1.3)))
    )
    return room(add((0, 0.6, add(*drops)), (0, 0.8, chord), (0, 0.35, flow)), 1.2, 0.4)


def recall(i: int) -> Wave:
    t = time(3.0)
    done = t / 3.0
    hum = np.zeros_like(t)
    for k, pitch in enumerate((D3, A3, D4, A4)):
        climbing = pitch * 2 ** (0.5 * done**2)
        hum += np.sin(2 * np.pi * np.cumsum(climbing) / RATE + k) / (1 + k)
    turning = 0.65 + 0.35 * np.sin(2 * np.pi * np.cumsum(2 + 10 * done**2) / RATE)
    air = whoosh(3.0, i, [600, 1000, 2000, 4500], 0.45)
    return (0.5 * hum * turning + 0.5 * air) * (0.12 + 0.88 * done**1.5) * swell(t, 0.3, 0.05)


def home(i: int) -> Wave:
    flash = whoosh(0.5, i, [6000, 2500, 600], 0.6) * fall(time(0.5), 0.16)
    return room(
        add(
            (0, 0.9, flash),
            (0, 0.8, boom(0.5, 200, 55, 0.12)),
            (0.02, 0.5, bell(1.0, 2 * D4, 0.4)),
            (0.05, 0.4, glitter(0.8, i, 16)),
        ),
        1.0,
        0.35,
    )


def crack(i: int) -> Wave:
    """The best blow there is: glass that breaks, metal that rings, and a fist behind it."""
    glass = add(
        (0, 1.0, hiss(0.03, i, 1500, 9000, 0.1) * fall(time(0.03), 0.006)),
        (0, 0.8, ring(0.4, shape(260 + i, 14, 1900, 9000, 0.15))),
        (0.01, 0.7, crumbs(0.5, 40 + i, 20, 2600, 9000, 0.05)),
    )
    blade = ring(0.8, [(740, 0.6, 0.28), (1108, 0.5, 0.25), (1865, 0.4, 0.2), (2790, 0.3, 0.12)])
    return room(
        add((0, 0.9, glass), (0, 1.0, boom(0.4, 260, 60, 0.11, 0.03)), (0, 0.35, blade)), 0.7, 0.25
    )


# ----------------------------------------------------------------------------------- what happens


def hero_down(i: int) -> Wave:
    toms = add(
        *(
            (0.13 * k, 1.0 - 0.1 * k, drum(0.9, pitch, i + k, 0.30))
            for k, pitch in enumerate((98, 78, 58))
        )
    )
    gong = ring(
        2.0,
        [
            (110, 0.8, 0.9),
            (147, 0.6, 0.8),
            (233, 0.5, 0.6),
            (311, 0.3, 0.5),
            (466, 0.2, 0.35),
            (790, 0.12, 0.2),
        ],
    )
    last = whoosh(0.9, i, [2600, 900, 300], 0.6) * swell(time(0.9), 0.1, 0.7)
    return room(add((0, 0.9, toms), (0.26, 0.5, gong), (0.05, 0.4, last)), 1.5, 0.4)


def beast_down(i: int) -> Wave:
    t = time(0.95)
    pitch = 74 * (1 + 0.35 * np.exp(-t / 0.2) - 0.25 * t) * (1 + 0.06 * np.sin(2 * np.pi * 27 * t))
    throat = 2 * ((np.cumsum(pitch) / RATE) % 1.0) - 1
    growl = sum(
        loud * through(throat, 0.8 * f, 1.25 * f)
        for f, loud in ((330, 1.0), (820, 0.7), (2100, 0.25))
    )
    breath = hiss(0.95, i, 300, 3000, 0.7)
    return room(
        add(
            (0, 1.0, (growl + 0.18 * breath) * swell(t, 0.07, 0.6)),
            (0.45, 0.8, boom(0.4, 120, 50, 0.10)),
        ),
        0.8,
        0.3,
    )


def tower_down(i: int) -> Wave:
    chance = luck(i)
    blows = add(
        *(
            (at, loud, boom(0.8, 150, 42 + 4 * k, 0.2))
            for k, (at, loud) in enumerate(((0, 0.8), (0.32, 0.7), (0.62, 1.0), (1.05, 0.6)))
        )
    )
    stones = add(
        (0, 0.8, crumbs(2.6, i, 120, 110, 1700, 0.045, 1.5)),
        (0.1, 0.5, crumbs(2.4, 60 + i, 60, 900, 4000, 0.02, 1.5)),
    )
    dust = hiss(2.8, i, 90, 2600, 1.0) * swell(time(2.8), 0.12, 2.4) * (0.8 + 0.2 * chance.random())
    glass = ring(1.2, shape(280 + i, 16, 900, 7000, 0.4))
    return room(add((0, 1.0, blows), (0, 1.0, stones), (0, 0.9, dust), (0, 0.5, glass)), 1.8, 0.4)


def nexus_down(i: int) -> Wave:
    charge = whoosh(0.5, i, [300, 1500, 7000], 0.5) * swell(time(0.5), 0.45, 0.04)
    burst = add(
        (0, 1.0, boom(1.8, 210, 36, 0.55, 0.07)),
        (0, 1.0, hiss(1.2, i, 80, 7000, 0.8) * fall(time(1.2), 0.22)),
        (0, 0.8, ring(2.2, shape(290 + i, 26, 700, 9000, 0.8))),
        (0.02, 0.9, crumbs(2.8, i, 90, 1500, 8000, 0.09, 1.4)),
        (0.05, 0.8, crumbs(2.6, 70 + i, 70, 120, 1600, 0.05, 1.3)),
    )
    choir = sum(
        voices(3.2, pitch, 20 + k, 1500, 6, 0.008) for k, pitch in enumerate((D3, A3, D4, F4))
    ) * swell(time(3.2), 0.05, 2.8)
    return room(add((0, 0.5, charge), (0.46, 1.0, burst), (0.46, 0.16, choir)), 2.4, 0.45)


def level(i: int) -> Wave:
    notes = add(
        *(
            (0.07 * k, 0.8, bell(1.0, pitch, 0.35))
            for k, pitch in enumerate((D4, A4, 2 * D4, 2 * F4, 2 * A4))
        )
    )
    return room(
        add(
            (0, 0.9, notes),
            (0, 0.4, whoosh(0.6, i, [800, 5000], 0.5) * swell(time(0.6), 0.35, 0.2)),
            (0.25, 0.4, glitter(0.8, i, 16)),
            (0, 0.4, boom(0.3, 180, 90, 0.07)),
        ),
        1.1,
        0.35,
    )


def coin(i: int) -> Wave:
    pitch = 3300 + 260 * i
    one = ring(0.30, [(pitch, 1.0, 0.07), (1.47 * pitch, 0.7, 0.05), (2.09 * pitch, 0.4, 0.03)])
    return add(
        (0, 0.7, one),
        (
            0.055,
            1.0,
            ring(
                0.35,
                [(1.19 * pitch, 1.0, 0.10), (1.75 * pitch, 0.6, 0.06), (2.5 * pitch, 0.3, 0.04)],
            ),
        ),
    )


def buy(i: int) -> Wave:
    chance = luck(i)
    coins = add(
        *((0.22 * chance.random(), chance.uniform(0.3, 0.8), coin(k % 4)) for k in range(7))
    )
    return room(
        add(
            (0, 0.6, coins),
            (0.02, 0.4, hiss(0.2, i, 300, 2500, 0.6) * swell(time(0.2), 0.05, 0.12)),
            (0.20, 0.7, bell(0.7, 2 * A4, 0.25)),
            (0.29, 0.7, bell(0.8, 4 * D4, 0.3)),
        ),
        0.7,
        0.25,
    )


def siege(i: int) -> Wave:
    """War horns in the valley."""
    call = [
        (0.0, 1.0, D3, 1.3),
        (0.0, 0.6, D3 / 2, 1.3),
        (1.15, 1.0, A3, 1.9),
        (1.15, 0.7, D3, 1.9),
        (1.15, 0.6, D3 / 2, 1.9),
    ]
    horns = add(
        *(
            (at, loud, horn(long, pitch, k, 1.1, 0.14))
            for k, (at, loud, pitch, long) in enumerate(call)
        )
    )
    drums = add(*((at, 1.0, drum(1.0, 55, k, 0.4)) for k, at in enumerate((0.0, 1.15, 1.45))))
    return room(add((0, 0.8, horns), (0, 0.8, drums)), 2.6, 0.55, 3500)


def fanfare(i: int) -> Wave:
    """A kill for the own side: a drum, and brass that goes up."""
    blow = [
        (0.0, D4, 0.30),
        (0.0, A3, 0.30),
        (0.17, A4, 0.75),
        (0.17, F4, 0.75),
        (0.17, D4, 0.75),
        (0.17, D3, 0.75),
    ]
    brass = add(
        *((at, 0.8, horn(long, pitch, k, 1.4, 0.03)) for k, (at, pitch, long) in enumerate(blow))
    )
    return room(
        add((0, 0.6, brass), (0, 0.9, drum(0.8, 62, i)), (0.17, 1.0, drum(1.0, 52, i + 1))),
        1.5,
        0.45,
    )


def dirge(i: int) -> Wave:
    """A kill for the other side: the same, going down."""
    blow = [(0.0, A3, 0.32), (0.0, F3, 0.32), (0.20, D3, 1.0), (0.20, F3, 1.0), (0.20, D3 / 2, 1.0)]
    brass = add(
        *((at, 0.8, horn(long, pitch, k, 0.8, 0.05)) for k, (at, pitch, long) in enumerate(blow))
    )
    return room(
        add((0, 0.6, brass), (0, 0.9, drum(0.8, 58, i)), (0.20, 1.0, drum(1.1, 46, i + 1))),
        1.6,
        0.45,
    )


def no(i: int) -> Wave:
    """A button that does nothing now."""
    knocks = (
        (0, 1.0, ring(0.10, shape(320, 6, 150, 700, 0.022))),
        (0.07, 0.8, boom(0.10, 120, 90, 0.03)),
    )
    return add(*knocks)


# What makes the sound, how many variants there are, and how loud it is. 0 would be the most.
LIST: dict[str, tuple[Callable[[int], Wave], int, float]] = {
    "bow": (bow, 4, -25),
    "arrow_hit": (arrow_hit, 4, -26),
    "hammer": (hammer, 3, -21),
    "staff": (staff, 3, -26),
    "leaf_hit": (leaf_hit, 3, -27),
    "steel": (steel, 5, -35),
    "spark": (spark, 3, -35),
    "tower": (tower, 3, -21),
    "tower_hit": (tower_hit, 3, -23),
    "wall": (wall, 4, -26),
    "soldier_down": (soldier_down, 4, -32),
    "lance": (lance, 2, -19),
    "lance_hit": (lance_hit, 3, -18),
    "slipstep": (slipstep, 2, -21),
    "lancefall": (lancefall, 1, -17),
    "quake": (quake, 2, -16),
    "avalanche": (avalanche, 1, -19),
    "avalanche_land": (avalanche_land, 1, -14),
    "bulwark": (bulwark, 1, -19),
    "snare": (snare, 2, -20),
    "snare_hit": (snare_hit, 2, -19),
    "mend": (mend, 1, -20),
    "wildbloom": (wildbloom, 1, -17),
    "renew": (renew, 1, -20),
    "wellspring": (wellspring, 1, -19),
    "recall": (recall, 1, -24),
    "home": (home, 1, -20),
    "crack": (crack, 3, -16),
    "hero_down": (hero_down, 1, -16),
    "beast_down": (beast_down, 2, -21),
    "tower_down": (tower_down, 1, -13),
    "nexus_down": (nexus_down, 1, -11),
    "level": (level, 1, -20),
    "coin": (coin, 4, -31),
    "buy": (buy, 1, -21),
    "no": (no, 1, -27),
    "siege": (siege, 1, -15),
    "fanfare": (fanfare, 1, -17),
    "dirge": (dirge, 1, -17),
    "victory": (music.victory, 1, -14),
    "defeat": (music.defeat, 1, -15),
}
LOOPS = {"calm": (music.calm, -24), "battle": (music.battle, -22), "forest": (music.forest, -35)}


def save(path: Path, sound: Wave) -> None:
    """One channel, or two side by side."""
    with wav.open(str(path), "wb") as file:
        file.setnchannels(1 if sound.ndim == 1 else sound.shape[1])
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes((np.clip(sound, -1, 1) * 32767).round().astype("<i2").tobytes())


def main() -> None:
    folder, wanted = Path(sys.argv[1]), sys.argv[2:]
    folder.mkdir(parents=True, exist_ok=True)
    for name, (make, variants, loud) in LIST.items():
        if not wanted or name in wanted:
            for i in range(variants):
                save(folder / f"{name}_{i + 1}.wav", finished(make(i), loud))
    for name, (compose, loud) in LOOPS.items():
        if not wanted or name in wanted:
            raw = folder / "loop.wav"
            save(raw, music.levelled(compose(), loud))
            order = [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                str(raw),
                "-c:a",
                "libvorbis",
                "-q:a",
                "3",
            ]
            subprocess.run([*order, str(folder / f"{name}.ogg")], check=True)
            raw.unlink()


if __name__ == "__main__":
    main()
