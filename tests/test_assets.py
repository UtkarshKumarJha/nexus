"""Every model has a known origin and fits the client. Needs no Godot and no original packs."""

import json
import runpy
import struct
import tomllib
from fnmatch import fnmatch
from pathlib import Path

import numpy as np
import pytest

ASSETS = Path(__file__).parent.parent / "godot_client" / "assets"
WORKS = tomllib.loads((ASSETS / "registry.toml").read_text())["work"]
ABOUT = ("README.md", "registry.toml", "licences/*", "*.py", "*.import")  # not assets themselves
CHARACTERS = sorted((ASSETS / "characters").glob("*.glb"))
PEOPLE = [path for path in CHARACTERS if path.with_suffix(".webp").exists()]  # from art/people.py
PACKED = [path for path in CHARACTERS if path not in PEOPLE]  # from the packs, by characters.py
# The skeleton that all characters share. Bones without weight may be missing.
BONES = {"root", "hips", "spine", "chest", "neck", "head"} | {
    f"{bone}.{side}"
    for side in "lr"
    for bone in "shoulder upperarm lowerarm wrist hand handslot upperleg lowerleg foot toes".split()
}
MOST_TRIANGLES = 15_000
HEROES = ("kestrel", "knight", "mage")
BUILD = runpy.run_path(str(ASSETS / "characters.py"))


def files() -> list[str]:
    every = (p.relative_to(ASSETS).as_posix() for p in ASSETS.rglob("*") if p.is_file())
    return [name for name in every if not any(fnmatch(name, about) for about in ABOUT)]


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


@pytest.mark.parametrize("source", tomllib.loads((ASSETS / "registry.toml").read_text())["source"])
def test_what_our_own_characters_are_built_on_is_free(source: dict[str, str]) -> None:
    assert source["licence"] == "CC0-1.0"
    assert source["author"] and source["version"] and source["source"].startswith("https://")
    assert (ASSETS / source["text"]).stat().st_size > 0


@pytest.mark.parametrize("path", PACKED, ids=lambda path: path.stem)
def test_characters_wear_what_was_modelled_for_them_and_have_shaded_folds(path: Path) -> None:
    model = BUILD["Model"](path)
    piece = model.json["meshes"][0]["primitives"][0]["attributes"]
    points, notes = model.read(piece["POSITION"]), model.read(piece["COLOR_0"])
    known = {tuple(point) for point in points.round(3).tolist()}
    parts = BUILD["own_parts"](path.stem)
    assert parts or path.stem in ("barbarian", "skeleton_warrior")  # not in duels
    for _, rows, _ in parts:
        assert {tuple(point) for point in rows[:, :3].round(3).tolist()} <= known
    light = notes[:, 2]
    assert light.min() < 0.4 < 0.9 < light.max(), "folds are dark and open places are not"
    swings = notes[:, 3]
    caped = path.stem in (*HEROES, "barbarian")
    assert swings.max() == pytest.approx(1.0 if caped else 0.0)
    assert not swings[(points[:, 1] > 1.15) | (points[:, 2] > -0.22)].any(), "only a cape swings"


@pytest.mark.parametrize("path", CHARACTERS, ids=lambda path: path.stem)
def test_clips_keep_the_promises_that_the_client_relies_on(path: Path) -> None:
    model = BUILD["Model"](path)
    clips = {film["name"]: BUILD["Film"](model, film["name"]) for film in model.json["animations"]}
    attacks = {"attack"} | ({"ability_1", "ability_2"} if path.stem in HEROES else set())
    assert set(clips) == {"idle", "run", "cheer", "hit", "death"} | attacks
    # Feet do not slide: at the speed of 1 unit per second, they stay where they are.
    assert clips["run"].stride() == pytest.approx(1.0, rel=0.1)
    if path.stem == "kestrel":  # the arrow is on the string at first, and gone when the blow lands
        node = next(i for i, n in enumerate(model.json["nodes"]) if n["name"] == "handslot.r")
        size = clips["attack"].at((node, "scale"), np.array([0.0, 0.03, 0.1]))[:, 0]
        assert size[0] == size[1] == 1.0 and size[2] < 0.01
    else:
        assert clips["attack"].blow() <= 0.06, "the server tells of a blow when it has landed"
    for (node, path), (_, values) in clips["hit"].tracks.items():
        rest = model.json["nodes"][node].get(path, BUILD["REST"][path])
        assert np.allclose(values[0], rest, atol=0.01), "a flinch is added to what the body does"
    for name in ("idle", "run", "cheer"):
        first, last = clips[name].path("hand.r", np.array([0.0, clips[name].length]))
        assert np.allclose(first, last, atol=0.02), f"{name} jumps when it repeats"
