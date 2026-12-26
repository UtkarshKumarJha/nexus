# Sources of the art

Scripts that build NEXUS in [Blender](https://www.blender.org) 5.1 without a window. Nothing here is needed to play or to build the game, and nothing here is loaded by it. **State: the world of the 1v1 map can be rendered; the client does not show it yet.**

| File | What it makes |
|---|---|
| `forge.py` | The tools: noise, shapes, crowds of copies, materials, camera |
| `paint.osl` | The materials as shader code: ground, rock, hewn stone, bark, leaves, slate, water |
| `flora.py` | Trees, firs, bushes, ferns, grass, flowers |
| `masonry.py` | Towers, nexus, castles, walls, columns, stone by stone |
| `land.py` | The land of the 1v1 map, and what stands where |
| `world.py` | Sun, sky, and the render of any piece of the map |
| `compose.py` | Mist, exposure and colour of the finished picture |
| `duel.json` | The map as the simulation describes it |

A rough view of the whole map takes about a minute on a laptop:

```bash
blender -b --factory-startup --python art/world.py -- /tmp/view.exr --fine 14 --samples 8 --crowd 0.4 --relief 0.09
blender -b --factory-startup --python art/compose.py -- /tmp/view.exr /tmp/view.png
```
