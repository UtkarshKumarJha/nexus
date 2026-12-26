"""Every model has a known origin and fits the client. Needs no Godot and no original packs."""

import json
import struct
import tomllib
from fnmatch import fnmatch
from pathlib import Path

import pytest

ASSETS = Path(__file__).parent.parent / "godot_client" / "assets"
WORKS = tomllib.loads((ASSETS / "registry.toml").read_text())["work"]
ABOUT = ("README.md", "registry.toml", "licences/*", "*.py", "*.import")  # not assets themselves
CHARACTERS = sorted((ASSETS / "characters").glob("*.glb"))
# The skeleton that all characters share. Bones without weight may be missing.
BONES = {"root", "hips", "spine", "chest", "head"} | {
    f"{bone}.{side}"
    for side in "lr"
    for bone in "upperarm lowerarm wrist hand handslot upperleg lowerleg foot toes".split()
}
MOST_TRIANGLES = 10_000


def files() -> list[str]:
    every = (p.relative_to(ASSETS).as_posix() for p in ASSETS.rglob("*") if p.is_file())
    return [name for name in every if not any(fnmatch(name, about) for about in ABOUT)]


def test_every_file_has_one_known_origin() -> None:
    for name in files():
        origins = [w["title"] for w in WORKS if any(fnmatch(name, f) for f in w["files"])]
        assert len(origins) == 1, f"{name} comes from {origins}: see assets/registry.toml"


@pytest.mark.parametrize("work", WORKS, ids=lambda work: str(work["title"]))
def test_every_licence_allows_a_public_repository(work: dict[str, str]) -> None:
    assert work["licence"] in ("CC0-1.0", "CC-BY-4.0", "own")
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
    assert {"root", "hips", "chest", "head", "handslot.r"} <= bones
    (mesh,) = model["meshes"]
    (piece,) = mesh["primitives"]
    assert model["accessors"][piece["indices"]]["count"] // 3 <= MOST_TRIANGLES
    place = model["accessors"][piece["attributes"]["POSITION"]]
    assert abs(place["min"][1]) < 0.02, "it does not stand on the ground"
    assert 2.0 < place["max"][1] < 3.0, "all have about the same height; the client sets the size"
