# Models and pictures

The world of the 1v1 map (`world/duel/`), Kestrel and the minions are our own: the scripts in [`art/`](../../art/README.md) make them in Blender. They stand on the free body of [MakeHuman](http://www.makehumancommunity.org) and move with clips of [Mesh2Motion](https://mesh2motion.org), both CC0.

The other characters, and the buildings, trees and rocks of the 3v3 map, are by **Kay Lousberg**, [kaylousberg.com](https://www.kaylousberg.com), licensed [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/): free for every use.

- [registry.toml](registry.toml) says for every file who made it, where it is from, its licence, and what was changed. A file without an entry fails the tests.
- [licences/](licences) holds the licence texts as they came with the packs.
- [characters.py](characters.py) builds the other characters from the original packs and `parts.npz`.
- [parts.py](parts.py) models the parts that only NEXUS has, such as the battlements of Bastion, and writes `parts.npz`. It runs in Blender without a window. Blender is needed only to change these shapes.
