"""Every model has a known origin and fits the client. Needs no Godot and no original packs."""

import json
import struct
import tomllib
import wave
from fnmatch import fnmatch
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from tests.models import REST, Film, Model, gaps

ASSETS = Path(__file__).parent.parent / "godot_client" / "assets"
WORKS = tomllib.loads((ASSETS / "registry.toml").read_text())["work"]
ABOUT = ("README.md", "registry.toml", "licences/*", "*.import")  # not assets themselves
CHARACTERS = sorted((ASSETS / "characters").glob("*.glb"))
# The skeleton that all characters share. Bones without weight may be missing.
BONES = {"root", "hips", "spine", "chest", "neck", "head"} | {
    f"{bone}.{side}"
    for side in "lr"
    for bone in "shoulder upperarm lowerarm wrist hand handslot upperleg lowerleg foot toes".split()
}
MOST_TRIANGLES = 15_000
HEROES = ("kestrel", "bastion", "willow")


def files() -> list[str]:
    every = (p.relative_to(ASSETS).as_posix() for p in ASSETS.rglob("*") if p.is_file())
    return [name for name in every if not any(fnmatch(name, about) for about in ABOUT)]


@pytest.mark.parametrize("path", sorted((ASSETS / "sounds").glob("*.wav")), ids=lambda p: p.stem)
def test_a_sound_is_small_and_neither_clicks_nor_is_cut_off(path: Path) -> None:
    with wave.open(str(path)) as file:
        assert (file.getnchannels(), file.getsampwidth(), file.getframerate()) == (1, 2, 32000)
        heard = np.frombuffer(file.readframes(file.getnframes()), "<i2") / 32768
    assert 0.02 < np.abs(heard).max() < 0.99
    assert np.abs(heard[-20:]).max() < 0.02


def test_every_file_has_one_known_origin() -> None:
    for name in files():
        origins = [w["title"] for w in WORKS if any(fnmatch(name, f) for f in w["files"])]
        assert len(origins) == 1, f"{name} comes from {origins}: see assets/registry.toml"


@pytest.mark.parametrize("work", WORKS, ids=lambda work: str(work["title"]))
def test_every_licence_allows_a_public_repository(work: dict[str, str]) -> None:
    fonts = all(name.startswith("fonts/") for name in work["files"])
    assert work["licence"] in ("CC0-1.0", "CC-BY-4.0", "own") or (
        fonts and work["licence"] == "OFL-1.1"
    )
    assert work["author"]
    if work["licence"] != "own":
        assert work["source"].startswith("https://")
        assert work["version"]
        assert (ASSETS / work["text"]).stat().st_size > 0
    if work["licence"] == "CC-BY-4.0":
        assert work["credit"] in (ASSETS / "README.md").read_text()


@pytest.mark.parametrize("path", CHARACTERS, ids=lambda path: path.stem)
def test_characters_share_one_skeleton_and_are_drawn_in_one_go(path: Path) -> None:
    data = path.read_bytes()
    model = json.loads(data[20 : 20 + struct.unpack_from("<I", data, 12)[0]])
    bones = {model["nodes"][joint]["name"] for joint in model["skins"][0]["joints"]}
    assert bones <= BONES
    assert {"root", "hips", "spine", "head", "handslot.l", "handslot.r"} <= bones
    (mesh,) = model["meshes"]
    (piece,) = mesh["primitives"]
    assert model["accessors"][piece["indices"]]["count"] // 3 <= MOST_TRIANGLES
    place = model["accessors"][piece["attributes"]["POSITION"]]
    assert abs(place["min"][1]) < 0.02, "it does not stand on the ground"
    assert 2.0 < place["max"][1] < 3.0, "all have about the same height; the client sets the size"


@pytest.mark.parametrize("path", CHARACTERS, ids=lambda path: path.stem)
def test_bodies_have_no_holes(path: Path) -> None:
    holes, through = gaps(Model(path))
    assert holes < (2.4 if path.stem in HEROES else 1.35)  # feathers and locks of hair are thin
    assert through < 0.25


@pytest.mark.parametrize("path", CHARACTERS, ids=lambda path: path.stem)
def test_what_glows_is_bright(path: Path) -> None:
    model = Model(path)
    (piece,) = model.json["meshes"][0]["primitives"]
    corners = model.read(piece["indices"])[:, 0].reshape(-1, 3)
    glows = model.read(piece["attributes"]["COLOR_0"])[:, 1] > 0.5
    middles = model.read(piece["attributes"]["TEXCOORD_0"])[corners[glows[corners].all(1)]].mean(1)
    for costume in ("", "_2") if path.stem in HEROES else ("",):
        skin = path.with_name(f"{path.stem}{costume}.webp")
        picture = np.asarray(Image.open(skin).convert("RGBA"))
        across, down = (middles % 1.0 * picture.shape[0]).astype(int).T
        # Its brightest colour: every gem was once nearly black, and nobody saw it for long.
        assert np.median(picture[down, across, :3].max(1)) > 150


@pytest.mark.parametrize("source", tomllib.loads((ASSETS / "registry.toml").read_text())["source"])
def test_what_our_own_characters_are_built_on_is_free(source: dict[str, str]) -> None:
    assert source["licence"] == "CC0-1.0"
    assert source["author"] and source["version"] and source["source"].startswith("https://")
    assert (ASSETS / source["text"]).stat().st_size > 0


@pytest.mark.parametrize("path", CHARACTERS, ids=lambda path: path.stem)
def test_clips_keep_the_promises_that_the_client_relies_on(path: Path) -> None:
    model = Model(path)
    clips = {film["name"]: Film(model, film["name"]) for film in model.json["animations"]}
    own = {"ability_1", "ability_2", "ultimate", "heal", "recall"} if path.stem in HEROES else set()
    if path.stem not in ("kestrel", "acolyte"):  # who swings something does it to and fro
        own |= {"attack_2"}
    assert set(clips) == {"idle", "run", "cheer", "hit", "death", "attack"} | own
    # Feet do not slide: at the speed of 1 unit per second, they stay where they are.
    assert clips["run"].stride() == pytest.approx(1.0, rel=0.1)
    assert clips["run"].length < 3.6, (
        "it floats: so much ground with one stride looks like slow motion"
    )
    for name in set(clips) - {"death"}:
        hips = clips[name].path("hips", np.linspace(0, clips[name].length, 40))
        assert np.hypot(hips[:, 0], hips[:, 2]).max() < 0.6, f"{name} leaves the place of its unit"
    if path.stem == "kestrel":  # the arrow is on the string at first, and gone when the blow lands
        node = next(i for i, n in enumerate(model.json["nodes"]) if n["name"] == "handslot.r")
        size = clips["attack"].at((node, "scale"), np.array([0.0, 0.03, 0.1]))[:, 0]
        assert size[0] == size[1] == 1.0 and size[2] < 0.01
        for name in ("attack", "ability_1"):
            string, hand = (clips[name].path(n, np.zeros(1)) for n in ("handslot.r", "hand.r"))
            assert np.linalg.norm(string - hand) < 0.25, "her fingers hold the string"
    else:
        for name in {"attack", "attack_2"} & clips.keys():
            assert clips[name].blow() <= 0.06, "the server tells of a blow when it has landed"
    head = clips["death"].path("head", np.array([0.0, 1.3, 2.0]))[:, 1]
    assert (head[1:] < 0.4 * head[0]).all(), "it must lie before it sinks into the ground"
    for (node, path), (_, values) in clips["hit"].tracks.items():
        rest = model.json["nodes"][node].get(path, REST[path])
        assert np.allclose(values[0], rest, atol=0.01), "a flinch is added to what the body does"
    for name in {"idle", "run", "cheer", "recall"} & clips.keys():
        first, last = clips[name].path("hand.r", np.array([0.0, clips[name].length]))
        assert np.allclose(first, last, atol=0.02), f"{name} jumps when it repeats"
