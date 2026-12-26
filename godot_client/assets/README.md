# Models and pictures

Characters, weapons, buildings, trees and rocks are by **Kay Lousberg**, [kaylousberg.com](https://www.kaylousberg.com), licensed [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/): free for every use.

- [registry.toml](registry.toml) says for every file who made it, where it is from, its licence, and what was changed. A file without an entry fails the tests.
- [licences/](licences) holds the licence texts as they came with the packs.
- [characters.py](characters.py) builds everything in `characters/` from the original packs and `parts.npz`.
- [parts.py](parts.py) models the parts that only NEXUS has, such as the beak of Kestrel, and writes `parts.npz`. It runs in Blender without a window. Blender is needed only to change these shapes.
