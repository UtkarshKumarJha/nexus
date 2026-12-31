# Sources of the art

Scripts that build NEXUS in [Blender](https://www.blender.org) 5.1 without a window. Nothing here is needed to play or to build the game: the client only loads the finished files. **State: the worlds of both maps and all characters in the game come from here.**

| File | What it makes |
|---|---|
| `forge.py` | The tools: noise, shapes, crowds of copies, materials, camera |
| `paint.osl` | The materials as shader code: ground, rock, hewn stone, bark, leaves, slate, water |
| `flora.py` | Trees, firs, bushes, ferns, grass, flowers |
| `masonry.py` | Towers, nexus, castles, walls, columns, stone by stone |
| `place.py` | Which map is painted, and where its lanes, buildings and camps are |
| `land.py` | The land of a map, and what stands where |
| `world.py` | Sun, sky, and the render of any piece of the map |
| `compose.py` | Mist, exposure and colour of the finished picture |
| `finish.py` | Joins the rendered pieces into the files that the client loads |
| `duel.json`, `threes.json` | The maps as the simulation describes them |
| `body.py` | The free body of MakeHuman, our skeleton, and movements carried over to it |
| `tailor.py` | Clothes and armour on a body: shells, cuffs, sheets, feathers |
| `wardrobe.py` | What characters have in common: materials, boots, faces, hair, skirts, feathers |
| `kestrel.py`, `bastion.py`, `willow.py`, `minions.py`, `creatures.py` | What each one wears and carries |
| `people.py` | Who there is, how they are built, and which movements they have |
| `title.py` | The picture at the start: the heroes before the castle of blue |
| `effects.py` | Dust and broken ground for the effects of abilities, and the fire of torches and burning buildings |
| `icons.py` | The pictures on the buttons of abilities: twelve small scenes, and the sign of the game |
| `synth.py` | An instrument for everything: strings, bells, horns, drums, wind, breaking glass and stone, echo |
| `sound.py` | Every sound of the game, a few variants of each, and how loud they are to each other |
| `music.py` | The calm music, the battle that is laid on top of it, the forest, victory and defeat |
| `panels.py` | Plates, frames, coin and bar of the display |
| `figure.py` | Bakes a character's light and colours, and writes its model |
| `slim.py`, `slim.gd` | Take out triangles that nobody sees, for bodies that are many and small |

A rough view of the whole map takes about a minute on a laptop:

```bash
blender -b --factory-startup --python art/world.py -- /tmp/view.exr --fine 14 --samples 8 --crowd 0.4 --relief 0.09
blender -b --factory-startup --python art/compose.py -- /tmp/view.exr /tmp/view.png
```

`--map threes` anywhere in the command makes it the 3v3 map instead of the duel.

The finished map is rendered in pieces, 24 for the duel and 48 for the 3v3 map, then once more around the fallen buildings, and joined. `--part K N` builds and renders only part K of N, which takes much less memory. For the duel, six parts one after the other need 3.5 GB and about 40 minutes on a laptop. It goes on where it stopped:

```bash
for k in 0 1 2 3 4 5; do
  blender -b --factory-startup --python art/world.py -- PIECES --tiles --part $k 6 --fine 60 --samples 20 --relief 0.035
done
blender -b --factory-startup --python art/world.py -- PIECES --sun --crowd 0.01 --relief 0.12
blender -b --factory-startup --python art/world.py -- PIECES --tiles --ruined --fine 60 --samples 20 --relief 0.035
blender -b --factory-startup --python art/finish.py -- PIECES godot_client/assets/world/duel
```

The 3v3 map takes eight parts. `--sun` is the sunlight on the ground, which comes at the end by itself if there are no parts:

```bash
blender -b --factory-startup --python art/world.py -- PIECES --map threes --tiles --part 0 8 --fine 50 --samples 20 --relief 0.05
blender -b --factory-startup --python art/world.py -- PIECES --map threes --sun --crowd 0.01 --relief 0.12
```

A character takes half a minute. `BODY` is an unpacked copy of [MPFB 2.0.18](https://extensions.blender.org/add-ons/mpfb/) and `CLIPS` the animations of [Mesh2Motion](https://github.com/Mesh2Motion/mesh2motion-app). [registry.toml](../godot_client/assets/registry.toml) has their exact versions:

```bash
blender -b --factory-startup --python art/people.py -- BODY CLIPS make godot_client/assets/characters kestrel 1024 64
blender -b --factory-startup --python art/people.py -- BODY CLIPS make godot_client/assets/characters kestrel_2 1024 64   # only the picture of the second costume
blender -b --factory-startup --python art/people.py -- BODY CLIPS move godot_client/assets/characters kestrel bastion   # only their movements
```

Minions (`guard`, `veteran`, `bulwark`, `acolyte`) are small in the picture, so 512 is enough for them.

Soldiers then lose a tenth of their triangles and creatures up to a half of them. Godot does the work, Blender is not needed. Run it once on a new model, never on its own result. `tests/test_assets.py` then looks for holes:

```bash
uv run python art/slim.py .godot-bin/godot godot_client/assets/characters/guard.glb
```
