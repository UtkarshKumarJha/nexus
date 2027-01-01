# Changelog

The project is built in lines, one per milestone, and each line finishes before the next begins. Every step inside a line is a version of its own, tagged in git. Newest first.

| Line | About | State |
|---|---|---|
| 1.0.0 | The finished game: 5v5, playable by people and AI | Planned |
| [0.12.x](#012x-a-whole-match) | A whole match: items, a siege that ends it, sound, and teams that play together | **In progress** |
| [0.11.x](#011x-the-whole-hero) | The whole hero: ultimates, heals and recall, then rewards and training for them | Finished, `0.11.33` |
| [0.10.x](#010x-a-world-of-our-own) | A world and characters of our own, realistic, and cheaper to draw | Finished, `0.10.5` |
| [0.9.x](#09x-looks) | Looks: motion, characters and the map of the duel, as polished as a finished game | Finished, `0.9.7` |
| [0.7.x](#07x-full-moba) | Full MOBA: teams, three lanes, jungle, more heroes, fog of war | **In progress** |
| [0.6.x](#06x-playing-it-yourself) | Playing it yourself: human controls, spectator, replays | Finished, `0.6.2` |
| [0.5.x](#05x-seeing-it) | Seeing it: the Godot client | Finished, `0.5.1` |
| [0.4.x](#04x-self-play) | Self-play: agents that improve against each other | Finished with a known limit, `0.4.4` |
| [0.3.x](#03x-learning) | Learning: the first trained agent | Finished, `0.3.5` |
| [0.2.x](#02x-environment) | Environment: what agents see, do and are rewarded for | Finished, `0.2.4` |
| [0.1.x](#01x-game-rules) | Game rules: a complete 1v1 lane | Finished, `0.1.7` |
| [0.0.x](#00x-foundation) | Foundation: contracts, tests, measurements | Finished, `0.0.1` |

## 0.12.x: a whole match

Rules first, because agents have to start again with them. Then sound and looks, while they train.

### 0.12.16 - 2027-01-01: sparks that bounce, and steadier fights

- **Sparks and stones bounce, and stones roll and stay for a moment.** Running heroes raise a little dust where a foot lands, and now and then a leaf. [Pictures](LOOKS.md)
- The graphics chip works out the way of every grain from how it began. Before, each puff was a node of its own, and the processor moved every grain in every picture.
- The panels beside the picture are no longer all painted at the same moment.
- **Bodies have weight.** Who starts to run leans forward, who stops leans back, and a turn is taken like a curve.
- Fixed: a hero who shot while running away ran the wrong way for a tenth of a second.
- **Fixed three causes of jerks in big fights.** Each of Kestrel's ultimates had a shader compiled again, which took 11 ms. Each damage number was painted in up to eight letter sizes while it popped up, and is now painted once and scaled. The letters of headlines are painted when a match begins, not when the first hero dies.
- Measured in a full 5v5 fight on the owner's laptop, three runs each, against 0.12.15. Of 514 pictures, 0, 1 and 12 came later than 20 ms; before, 20, 18 and 21. 4.7 instead of 5.1 ms of the processor for each picture, about 3% less for the graphics chip and 15 MB less graphics memory. Main memory is the same. A duel was even before: about 3% less for the processor and 3% more for the chip, and about 8 MB more memory.
- Waves, beams and balls of light share their shapes, which halves what each of Willow's heals costs.
- A live 5v5 match between scripted players, four minutes, 14 to 22 units in sight: 7 of about 13,400 pictures came later than 20 ms after the first 25 seconds, in which it loads.

### 0.12.15 - 2027-01-01: lighter crowds, capes with weight

- **Capes, hair and moss have weight.** They trail behind a runner, swing past when they stop and fly aside in a turn. Legs and Bastion's shield push his cape instead of going through it. [Pictures](LOOKS.md)
- **Soldiers are drawn a whole kind at a time.** Their movements are worked out once, during the import, and the graphics chip poses them. Outlines and shadows use simple bodies with an eighth of the triangles.
- Measured in a full 5v5 fight on the owner's laptop, two runs each, against 0.12.14: 5.1 instead of 5.7 ms of the processor for each picture, 4.0 instead of 4.6 million cycles of the graphics chip, and 17 instead of 50 of 514 pictures later than 20 ms. A duel gains little, 3% at most. Memory is the same.

### 0.12.14 - 2026-12-31: colours you know from far away

- New paint for Kestrel and Willow and their second costumes, with a few large fields of colour instead of fine stripes. The models are the same. [Pictures](LOOKS.md)
- Bright cloth no longer burns out to white in the sun.
- After this version: **teams of five are judged, and miss their rule by one point of one seed.** All three win 85 to 94% against five hunters and fight side by side, but one of them breaks a base in only 68% of the matches against itself, and 80% was asked. [Experiment](docs/experiments/2026-12-31-whole-match.md#results-of-five-against-five)

### 0.12.13 - 2026-12-31: a calm floor

- Fights are easier to read: a darker and softer floor, richer heroes with a light edge, duller soldiers. [Pictures](LOOKS.md)
- The circle that shows how far a tower or base shoots appears only when an enemy hero is within 3 units of it.
- It costs the graphics chip 0.3 to 0.4 ms for each picture, measured in a 3v3 fight beside a running training.

### 0.12.12 - 2026-12-31: teams that fight side by side

- **Three teams of three learned the whole match,** with items, the siege, fog and three lanes. All three pass the rule that was written before the runs: 74 to 100% against hunters, whom they never met, 95 to 100% against themselves at half the training, and every match against bots ends with a fallen base. 92 to 96% of their kills happen side by side (hunters: 28%). [Experiment](docs/experiments/2026-12-31-whole-match.md)
- They know one plan, a lane with all three, and leave the Wardens alone. None of them is the best: they beat each other in a circle.
- README: new pictures and films from matches of trained agents, and today's numbers. Cranes are smaller.

### 0.12.11 - 2026-12-31: a base falls

- **The lights of a broken nexus fly to the crystal of the winner,** with the same few lines that send a fallen hero home (`Effects._send`). Half of the dust there is gone.

### 0.12.10 - 2026-12-31: gems for items

- **Each item of a hero is a gold gem on its ring** (`ring.gdshader`), those in front first. It is the same drawing as before, so it costs nothing.

### 0.12.9 - 2026-12-31: you see where you aim

- **Players see how far an ability goes and how wide it is** while they hold its key (`aim.gd`), and use it when they let go. A right click, or another window, keeps it. What needs no aim still works at once.
- **Protocol 14:** `welcome` has `aims`, from the numbers of the rules. A test compares them with what the rules aim.
- **Fixed:** the ring of the own reach did not grow with Farsight.
- The shader check of `runs/helpers` had pointed at a recording that was gone. It works again, and found nothing wrong in 0.12.8.

### 0.12.8 - 2026-12-31: the fallen fly home

- **The fallen turn into light** (`person_leaving.gdshader`) instead of sinking into the ground. It shares all its lines with `person.gdshader` through `person_lit.gdshaderinc`, but is a shader of its own, because a `discard` would make every living body slower to draw.
- **The light of a hero flies to the crystal of its team** (`Effects.go_home`).
- **Cranes** cross the map every 27 seconds by day (`birds.gdshader`). Their way follows from the time alone, so no script moves them. Measured with 49 figures, their cost is smaller than the noise of the measurement (0.2 ms).

### 0.12.7 - 2026-12-31: a second costume for every hero

- **Second costumes** for the second hero of a kind in a team. They are only other colours for the paints of a body (`COSTUMES` in `art/wardrobe.py`), baked with `art/people.py make … kestrel_2`. The bodies and movements are shared, so each costs one picture, which is loaded only when somebody wears it.
- **Portraits** are taken from where the head is in its pose, lit from the front.
- **Bars** are 22% smaller when more than two heroes play.
- 5v5 was looked at and measured for the first time in this version line: 47 figures in a fight of six heroes take 5.4 ms of the processor and 9.9 ms of the graphics chip for a picture, with three trainings running beside it. A picture may take 16.7 ms.

### 0.12.6 - 2026-12-31: heroes stand out

- **Light on figures** (`person.gdshader`): a real shadow side, richer colours, darker towards the ground, and a bright edge only where the sun touches it.
- **Heroes and the Warden are drawn 15% larger.** Only the picture: their bodies in the simulation, and so the rings, are the same. Both changes together take 0.4 ms more of the graphics chip with 24 figures (6.7 to 7.1 ms).
- **MSAA was tried again** instead of the smoothing in `contour.gdshader`: no better to look at, and 5.6 ms (2x) or 8.8 ms (4x) more of the graphics chip. It stays off.
- `training.evaluate --blind`: also plays an agent against itself without sight of its teammates, to see whether it uses what it sees of them.

### 0.12.5 - 2026-12-31: evening falls with the siege

- **The hour follows the siege:** golden light after two waves of it, night after six. It is one formula in the shaders (`hour.gdshaderinc`), and costs 0.3 ms of the graphics chip for a picture.
- **Fires and crystals throw light** on ground and people through a small map of lamps, which is painted anew when a building falls.
- **Two swings in turns** for everybody who strikes, and every attack ends with the weapon raised instead of a blow through the air.
- `art/people.py move` gives finished characters other movements in seconds, without painting them again.

### 0.12.4 - 2026-12-31: blows with weight

- **Damage is shown when it arrives.** Arrows, seeds and the light of towers fly 0.13 to 0.2 seconds, and only then the target flinches, sounds and shows its number.
- **Heavy blows** (above 12% of all health, and cracks) stop both heroes for 75 ms if they stand, push the picture, and shake it, less with distance.
- **Danger is visible:** a red rim after a hit and below 30% health, for the hero one plays or follows.
- **Buttons tell why nothing happens:** blue without enough mana, a red flash and a knock for one that is not ready. The server sends what abilities cost (protocol 13).
- **The cost stays the same:** 3.75 ms of the processor and 6.2 ms of the graphics chip for a picture of a 3v3 with 25 figures (Intel Iris Xe, 1920 x 1200, three trainings running beside it).

### 0.12.3 - 2026-12-31: the game can be heard

- **Sound for everything that happens:** attacks, abilities, hits, deaths, falling towers, gold, purchases, the siege, victory and defeat. Two layers of music follow how hot a fight is, over a forest with wind and birds. Everything is computed by `art/synth.py`, `art/sound.py` and `art/music.py`, without any recording.
- **M** switches sound off and on, **N** the music, and both are remembered. At high speed only what matters is heard.
- **It costs 2% of one processor core,** measured without a window: 6.3 instead of 5.2 seconds for a minute of a 3v3. The files take 7 MB.
- **Damage tells which attack or ability it came from** (protocol 12). Before, a hit by a hero who was busy with something else could look like the wrong one.
- **Duel agents for the new rules:** 95% against the pusher, and a base falls in at least 94% of their matches. Only one of three is surely better than the hunter, so [the rule for them is not met yet](docs/experiments/2026-12-31-whole-match.md#results-of-the-duels).
- `training.evaluate --mixed` draws the heroes by chance.
- **Known limit:** the sound was checked with numbers and pictures of its pitches. Nobody has listened to it yet.

### 0.12.2 - 2026-12-31: items, cracks and the siege in the picture

- **A shop for people.** It opens at home and while the hero is away, and sells by click or with the keys 1 to 8. Spectators follow heroes with these keys as before.
- **Everybody's items and gold** are in the panels and in the table at the end. Eight item pictures of our own come from the workshop of the ability pictures (`art/icons.py`).
- **Cracks are visible:** amber splinters circle a hero whom an ability has just hit, and the blow that uses them bursts and shakes the ground.
- **Champions** are half as large again as other soldiers, with a golden ring. The siege is called out, and its strength stands below the clock.
- Gold and purchases rise as words beside the hero one plays or follows.

### 0.12.1 - 2026-12-31: heroes who are equally strong

- **Duels are balanced.** Between bots, every pair of heroes now ends 45% to 55%. Kestrel won 89% against Willow before. [All numbers](docs/GAME_DESIGN.md#are-the-heroes-equally-strong)
- **Bastion's Bulwark covers teammates** within 4 units with 60% of its shield, grows with levels like every other ability, and pays the one who raised it in training.
- **`training/balance.py` measures how strong heroes and items are,** with bots or with a trained agent. `red_roster` in the rules lets the teams have different heroes.
- **Training with `--mixed`** draws the heroes of every match by chance.
- **Known limit:** in teams of three, bots do badly with Bastion.

### 0.12.0 - 2026-12-31: gold, items, and a siege

- **Eight items,** bought at home with gold from kills, four for each hero (`simulation/items.py`, D-027).
- **Matches end with a fallen base.** Waves grow, champions lead them past fallen towers, and from the third minute on buildings suffer more and more (D-028). Between bots a base falls in 88% to 95% of matches.
- **Fractures:** an attack right after an ability strikes harder, also after a teammate's (`simulation/fractures.py`).
- **Ten levels instead of six,** and ultimates reach their full strength at level 6. Passive abilities work on the small map, too.
- **Agents see items, levels, gold and how many attacks a unit can still take,** and can buy. Agents of earlier versions cannot play any more.
- **A stunned hero is offered nothing to do.** Its mask allowed attacks that the rules refuse.
- Protocol 11: gold, items, cracks, champions and the shop for clients.

## 0.11.x: the whole hero

All mechanics come before the next training: agents that learn half the abilities would have to start again.

### 0.11.33 - 2026-12-30: teams that were trained long enough

- **The wise rewards are the recipe for teams too,** with 1000 updates instead of 500. The three teams win 79% against the hunter they never trained against (56% before) and score 98% against the version they began with. [With all numbers](docs/experiments/2026-12-28-wise-rewards.md#results-of-the-longer-training-2026-12-30).

### 0.11.32 - 2026-12-30: soldiers in colours of their own, and legs with light and shadow

- **Soldiers no longer take the colour of their army** (D-026). They wear iron with ochre, chestnut or forest green, the acolyte linen. A clear ring on the ground says whose they are. With that, the share of the team's colour is gone from the shaders, the pictures and `art/paint.osl`.
- **Metal mirrors the sky above and dark woods at its sides** (`person.gdshader`). It had nearly the same brightness everywhere, so plates and legs looked like paper.
- **Boots have creases, dust, straps and buckles,** trousers have folds, and iron shoes are made of plates (`crease` and `lames` in `art/paint.osl`).
- **Soldiers have a tenth fewer triangles again.** The bodies of 0.11.29 had skipped `art/slim.py`.

### 0.11.31 - 2026-12-30: coals in the fire bowls of 1v1

- **The map of the duel is painted again,** with coals in its fire bowls like the one of 3v3. [With a picture](LOOKS.md).
- The test of the calls (`herald.gd`) moves their clock itself. On a busy computer a call ran out before it was counted, and the test failed.

### 0.11.30 - 2026-12-30: the 3v3 map catches up

- **The map of 3v3 is painted again** with everything the duel got since: fallen leaves, moss in cushions, mushrooms with caps, and coals in the bowls. Same size, so it costs the client nothing more. [With a picture](LOOKS.md).

### 0.11.29 - 2026-12-30: three heroes with a face, a costume and a story

- **Heroes no longer take the colour of their team.** Each has materials of its own (`art/wardrobe.py`): Kestrel falcon feathers, blue-green cloth and saffron, Bastion dark steel, old stone and violet, Willow white wool, leaves and copper hair. The ring on the ground, the bar and the light of abilities tell the teams apart (D-026). Soldiers keep the colours of their army.
- **Faces, skin and hair.** Kestrel's hood and mask, Bastion's helmet and Willow's roof of leaves are gone. `face` and `hair` in `art/wardrobe.py` build what is below them.
- **Gems have their colour.** The colour of the shader `gem` was called `stone`, like a field of the ground, and a field that a mesh lacks reads as black. All gems of heroes and soldiers were painted nearly black. It is called `hue` now, seven models are baked again, and a test looks at everything that glows. In `person.gdshader` the sun no longer shines on what glows: it had turned the eyes of the Mossback white.
- **A story** for the world and the three heroes: [docs/STORY.md](docs/STORY.md).
- **The owner's five ideas are the recipe for duels** (`--rewards wise`): their agents score 56.6% against the old ones and needed 55%. It is a narrow pass, one seed of three is weaker ([experiment](docs/experiments/2026-12-28-wise-rewards.md#results-for-duels-2026-12-29)). Teams keep the old rewards: with the ideas they score 67.6% against the old teams, but two of three do not surely beat the hunters, and the rule asked for both.
- A hero still has fewer than 15,000 triangles and one picture of 1024 x 1024.

### 0.11.28 - 2026-12-28: soft shadows, and figures without steps

- **Shadows are sharp at the feet and get softer with the distance,** as in sunlight. A figure leaves the shape of its shadow in the picture of all that is solid (`shade.gdshader`), and the ground is painted over it. A sheet on the ground then asks around each pixel how much of what it finds there is shadow (`shadow.gdshader`). There is no shadow map and no second look at the scene.
- **The world is painted after all that is solid,** its fields with walls and towers too (they were before). Where figures stand, the ground is not painted at all.
- **No steps inside figures.** The pass for the outline now covers the body as well and evens out the edges between its parts (`contour.gdshader`).
- The cost: a picture of a busy 2v2 takes 5.5 ms of the graphics chip and 4.4 ms of the processor, with 5.4 and 4.5 ms before (Intel Iris Xe, 1920 x 1200, three trainings running beside it).
- **The first teams for 2v2 on the lane are trained.** Two of three beat teams of hunters. The rewards for teamwork did not help: teams without them fight together just as often and win 58% of the points against teams with them. They are off now, `--together 1` brings them back ([experiment](docs/experiments/2026-12-27-teamwork.md#results-2026-12-28)).
- After this version: the project has a licence, [MIT](LICENSE). The strongest duel agent, `c1-five102`, is included.

### 0.11.27 - 2026-12-28: a fight that can be read

- **Numbers fly beside the bar they belong to,** behind all bars, and small hits within 0.4 s add up to one number (`_say` and `_count` in `effects.gd`). They used to start on the bar and cover it.
- **Dust hides nobody.** Figures mark their pixels in the stencil, and dust leaves these out (`dust.gdshader`). What dust and sparks share is in `spark.gdshaderinc`.
- **Light that piles up keeps its colour.** Ten flashes at one place added up to white. Now each takes away a part of what is behind it.
- **The engine's physics and path finding are off.** Nothing used them. That saves 5 MB; the work for a picture stays the same (4.4 ms of the processor in a busy 2v2, 5.2 ms of the chip).

### 0.11.26 - 2026-12-27: the creature of the jungle, water that falls, vines, and fire

- **A new Mossback** (`lump` and `rind` in `creatures.py`, the paints `moss` and `rind`).
- **River and waterfall have a value each.** One number said both what is water and how fast it falls, so every rim of a waterfall was drawn as river. `notes.png` has a fourth channel for what falls. The speed also depended on that number while the clock ran, which made the edge more jagged the longer the client was open.
- **Heights in the finer packing.** `height.png` keeps its value in red only, and Godot then packs it with eight steps for each block instead of four, at the same size. A second look at the picture that evened out the steps is gone.
- **Flames** are bent and torn by noise that rises through them (`flame.gdshader`). Those of the bowls stand before the rim, which cut them off.
- **Vines instead of thorns** for whoever is held (`Shapes.thorns`), one mesh for all heroes.
- **Ready for the next painting of the maps, not painted yet:** glowing coals in the bowls (`coals` in `paint.osl`), mushrooms with round caps and spots (`cap`), and the moss of the duel for 3v3.
- After this version: a bot that fights like an archer (`archer`). The owner asked why Kestrel walks up to enemies: the hunter stops at 4 of the 5 units it can shoot, never steps back, and dashes towards its prey. The archer keeps its distance and shoots while it steps back. In 40 matches of 2v2 between the two, an enemy hero was nearer than 3 units to the archer's Kestrel in 12% of the decisions with one around, and to the hunter's in 38%. The archer won 23 and lost 16. In 60 duels it won 35. The hunter stays as it is, because every agent was measured against it.
- After this version: `--rewards wise`, five ideas of the owner for the rewards: minions at the own tower first, weak heroes first, fair odds, regeneration in idle time, no wasted abilities ([prices](docs/RL_DESIGN.md#wise-rewards-on-trial), [trial](docs/experiments/2026-12-28-wise-rewards.md)). `--together` sets the share of the rewards for teamwork.

### 0.11.25 - 2026-12-27: dying costs time, going home is quick

- **A dead hero comes back after 20 s** (8 before), and 2 s more for every level after the first, as it was.
- **Home heals 30% of hp and mana per second** (10% before): from almost nothing to full in little more than three seconds. Before, a badly hurt hero healed for 10 s, while a dead one was back at full strength after 8.
- Both hold on both maps. They are `respawn_time` and `fountain_rate` in `simulation/config.py`.
- **What it changes,** 100 duels per pair, same seeds, old rules and new:

| | Won, old rules | Won, new rules | Own deaths a match |
|---|---|---|---|
| `b4-far103` against the hunter | 99% | 80% | 4.0 to 3.2 |
| `b4-far103` against the pusher | 100% | 100% | 0.4 to 0.3 |
| Hunter against the pusher | 6% | 24% | 2.9 to 2.2 |
| Pusher against a bot that does nothing | 100%, after 2.1 min | 100%, after 2.1 min | none |

- A death costs the enemy more time now, which is probably why the hunter got stronger. The trained agent learned under the old rules and dies too easily for the new ones. New training follows.
- After this version: 2v2 on the single lane is Kestrel and Bastion against the same (`--heroes 2`).
- After this version: rewards for teams. Only who hurt the victim shares in a kill, who hurt a minion gets a little when it dies, and standing by while a teammate is killed costs points. No team has been trained with them yet.
- After this version: `--kill` sets what a kill pays in training ([sixth round](docs/experiments/2026-12-27-win-on-time.md#sixth-round-cheaper-kills-under-new-rules)).

### 0.11.24 - 2026-12-27: moss, fallen leaves, clean edges, and a crest for the winner

- **Smooth edges for figures only.** MSAA treats the whole screen and cost 2.1 ms. Now the rim of each figure looks at the picture drawn so far and works out how much of each pixel the figure would cover with a straight edge (`contour.gdshader`). To know what is a figure, the last bit of blue is 1 for figures and 0 for the world (`marked.gdshaderinc`).
- **No separate pass for depth any more.** The engine drew everything solid twice, the first time only for its depth. For a painted world that costs more than it saves: 0.5 ms of the chip in the duel, 0.7 ms in 3v3. That pays for the edges: a picture of the duel takes 4.8 ms now (4.6 before), one of 3v3 7.0 ms as before, measured at 1920 x 1080 on an Intel UHD chip.
- **The duel's world is painted anew:** moss with cushions and an edge (`cushion` in `paint.osl`), and `_litter` in `land.py` for the leaves.
- **A crest for the winner,** made by `art/icons.py -- FOLDER Crest`. It is only loaded when a match has ended.
- When a match started within three seconds after the end of another, the client could show the result at once. It does not any more.

### 0.11.23 - 2026-12-27: a title, the large map in rock and leaves, and a stun you can see

- **The world of 3v3 is painted anew** with the paints and rocks of 0.11.22, at the same size.
- **A title picture and an icon.** `art/title.py` renders our own characters and world, `art/icons.py -- FOLDER Nexus` the icon. The engine shows the picture as its boot splash, `title.gd` keeps it until the first match has loaded and then frees it, so it costs nothing in a match.
- **Stuns and roots are told apart.** A snapshot had one number, `held`, for both, and the client drew thorns for either. Now `stunned` is on its own and `held` means roots only. The protocol is version 10, so the server and the client have to be of the same version.
- A stunned hero bends forward (`Motion.move`, `hang`) under a whirl of light (`Shapes.whirl`).
- Willow and the acolyte run with the clip for a long weapon that Kestrel already had. Bodies and textures stay.
- **Fixed:** the string of Kestrel's bow and its arrow hung 1.3 units beside the hand that draws it. A place was taken from a table that changed one line later. A test measures the gap in both clips.
- New picture of the ultimates, heals and the recall in the README.

### 0.11.22 - 2026-12-27: cliffs of rock, and a forest of single trees

- **The world of the duel is painted anew.** Slopes have a new paint and rocks by the size of the wall (`land._rocks`), none of which reaches into the field. Trees carry 64,000 leaves in 210 clumps instead of 26,000, and the paint of leaves has a second hue for some trees. Runes go dark in the pictures of fallen buildings.
- The picture has the same size as before, so the game needs no more than before.
- `art/README.md` tells how to render the duel in parts, with 3.5 GB of memory.
- **Fixed:** black dots and lines on the ground where a dead body had just sunk in. Its contour showed through the ground, so it goes before the body sinks.
- **Fixed:** a seam through ruins. Where the pictures of two fallen buildings meet, their fields were drawn twice, once by each. Now a field belongs to the building with the larger share, and a test counts them.
- `panels.webp` holds signs for towers and bases. The kill feed writes a player's name in brackets.

### 0.11.21 - 2026-12-27: a fight that you can read

- **Numbers have lanes** (`Effects._say`): a number takes the first free place beside those that were just written near it. A test covers it. They begin above the health bars.
- **Marks on the ground:** `ring.gdshader` can be ornate, for heroes, or only a glow, for soldiers.
- The light of a new level belongs to the figure and moves with it.
- Smoke has 12 puffs instead of 9 and rises 7 units instead of 4.6.
- The cost stays the same: 7.0 ms of the graphics chip and 3.9 ms of the processor in a 3v3 fight, 7.2 ms and 4.0 ms with burning buildings, 4.6 ms and 2.3 ms in a duel.

### 0.11.20 - 2026-12-27: a display of slate and metal

- **Twelve icons** are small scenes that Blender paints (`art/icons.py`, 47 kB), and **plates, frames, coin and bar** are computed (`art/panels.py`, 10 kB). `Kit` draws all of the display with them, and its hundred lines of drawn signs are gone.
- **The font is Cinzel** (OFL) instead of Lilita One.
- **The display got cheaper:** a picture of a 3v3 fight takes 3.9 ms of the processor instead of 4.2 ms, because a finished painting replaces many drawn lines. The graphics chip (7.0 ms) and the memory (352 MB) stay the same.
- A test checks that every ability of the server has its own picture, in the right order.
- The picture of a player's view in the README is new.

### 0.11.19 - 2026-12-27: real fire, and walls that crack

- **Fire is a small simulation of burning gas** (`fire` in `art/effects.py`), stored as 32 moments that repeat without a seam. `flame.gdshader` reads two of them instead of making a flame from noise. The file has 38 kB.
- **`Backdrop.wear` tells the ground around a building how much of its health is gone,** and `backdrop_falls.gdshader` draws cracks and soot on its walls. It is only called when that health changes. Who comes late sees the same.
- The test for ruins checks that only the building that was hurt has cracks, and that a new match starts without any.
- A picture with burning buildings takes the graphics chip 7.20 ms instead of 7.06 ms. Without them nothing changes: 7.0 ms in 3v3, 4.7 ms in a duel. The processor needs the same as before.

### 0.11.18 - 2026-12-27: soldiers fall

- **The clip `death-a` is cut to what the game has time for** (`KNEES` in `art/people.py`). It took 3.5 seconds, but a body sinks into the ground after 1.5, so the guard, the veteran, the bulwark and Mossback vanished on their feet. Now every head is down within 0.75 seconds.
- The three kinds of soldier have three different clips. The start of Kestrel's fall is twice as fast.
- A test checks that everybody lies before sinking. It fails for the four figures of 0.11.17 that did not.

### 0.11.17 - 2026-12-27: a clear river, and nobody floats

- **The river is drawn anew** in `backdrop.gdshaderinc`: its depth is the map's picture without detail, foam comes from the waves of that picture, and two moving nets of cells are the light on the bottom.
- **Runs cover less ground with each stride** (`Film.shorten`, `STEPS` in `art/people.py`): Bastion 2.6 instead of 7.3 units of the model, Mossback 2.8 instead of 7.3, Kestrel 2.3 instead of 3.6, Willow 2.8 instead of 3.4. The clip `jog`, with both feet in the air for 62% of the time, is not used any more. A test limits the ground of one stride.
- Packing the map in a better format was looked at once more and dropped for the reason in `docs/DECISIONS.md`: without a graphics chip it draws six times slower.
- A picture of a 3v3 fight takes the graphics chip 7.0 ms and the processor 4.2 ms, as before.

### 0.11.16 - 2026-12-27: strikes and spells from close up

- All 17 attacks and abilities were looked at one by one from close up. That showed three mistakes: heroes with a reach above 1 shot arrows, Bastion as well; the arc of a swing did not turn with who swings; every ability that landed shot an arrow.
- `Effects.strikes` tells an attack from an ability that lands. A new test checks who shoots.
- Light leaves from where the staff is at that moment (`Motion.place`), not from a fixed spot.
- New shapes `stone` and `spear`, new thorns, and a new picture of dust (`art/effects.py`).
- A picture of a 3v3 fight takes the graphics chip 7.0 ms and the processor 4.2 ms, as before.

### 0.11.15 - 2026-12-27: armour without holes

- **All nine characters are built again after four mistakes in how they are made:** the cut edges of all boxes faced inwards, large faces were taken away when only their middle was covered, covered metal was painted black, and scratches lay everywhere.
- **A test looks for holes,** all around each body from the height of the camera. It finds the damage of 0.11.11 to 0.11.14 that had to be found by eye. Bastion went from 5.2 to 0.9%, the others lost between a quarter and half of theirs.
- A picture of a 3v3 fight takes the graphics chip 7.1 ms, as before. Processor and memory need as much as before.

### 0.11.14 - 2026-12-27: the stones that walk

- **Warden and Mossback are made anew** in `art/creatures.py`: stones with few broad faces, signs and cracks carved along the surface, thick moss, real bark.
- **Repaired: the Mossback had holes too.** 0.11.13 said that creatures had no such damage. That was wrong, it shows from behind. All bodies are now simplified as gently as the soldiers, and `art/slim.py` needs no setting for it any more.
- A picture of a 3v3 fight takes the graphics chip 7.15 instead of 7.11 ms. Processor and memory need as much as before.

### 0.11.13 - 2026-12-27: three kinds of soldier

- **Two new soldiers,** `veteran` and `bulwark`. Every wave has one of each kind in its front row. Only their looks differ, not what they can do.
- **Repaired: soldiers had dark holes in shoulders and capes since 0.11.11.** Too many triangles had been taken out, and the inside of thin plates and cloth came through. Soldiers now lose a tenth of their triangles instead of 40%. The creatures stay as they are (wrong for the Mossback, see 0.11.14).
- **That takes back half of what 0.11.11 saved:** a picture of a 3v3 fight takes the graphics chip 7.1 instead of 6.8 ms, one of a duel 4.7 instead of 4.6. The processor needs as much as before, the memory 1 to 3 MB more.
- `art/slim.py` now has to be told how far a surface may move.

### 0.11.12 - 2026-12-27: an ending to remember

- **The fall of the last nexus is shown before the result:** the camera goes there, it bursts, and three seconds later the result appears. The next match starts after 9 seconds instead of 6.
- **7 to 9% less work for the processor:** Godot mixed sound for a game that has none. A picture of a 3v3 fight takes 4.1 instead of 4.4 ms, one of a duel 2.4 instead of 2.6.

### 0.11.11 - 2026-12-27: lighter soldiers

- **Soldiers and creatures have 40 to 60% fewer triangles,** taken out where nobody sees them from the height of the camera. Side by side with the old ones, enlarged, no difference could be seen (wrong for soldiers, see 0.11.13). Heroes keep everything.
- **The graphics chip needs a tenth less in a 3v3 fight:** 6.7 instead of 7.4 ms for each picture, and 4.5 instead of 4.7 in a duel. The processor and the memory need as much as before.
- New tool `art/slim.py`.

### 0.11.10 - 2026-12-27: the match has a voice

- **Kills, streaks, fallen towers and Wardens are called out** in a banner with the faces of the heroes. No more drawing time could be measured for it in a recorded fight with one kill.

### 0.11.9 - 2026-12-27: towers that burn

- **Hurt towers and nexuses smoke, and later burn,** more the less health they have. Two towers in flames side by side take 0.3 ms of the graphics chip and 0.1 ms of the processor for each picture; healthy ones cost nothing extra.
- **One more way to train was tried and failed:** practising against agents of other seeds made agents weaker, 41% against strong strangers where 58% was needed. The setting stays as `--guests`, outside the recipe. [The numbers](docs/experiments/2026-12-27-win-on-time.md#fifth-round-guests)

### 0.11.8 - 2026-12-27: leaves in the wind

- **Leaves fall from the trees** of both maps, green on the side of blue and in autumn colours on the side of red. Drawing them takes no time that could be measured; the client needs about 4 MB more memory.

### 0.11.7 - 2026-12-27: a champion, and soldiers that differ

- **The best agent so far is `b4-far103`.** It beats the five other good ones, wins 100 of 100 against the pusher and 99 against the hunter it never met. A longer view in training narrowly missed its rule, because three seeds went from 21 to 79%. [The league](docs/experiments/2026-12-27-win-on-time.md#which-agent-is-the-best)
- **No two soldiers of a wave look quite the same:** height, build, dye and wear differ.

### 0.11.6 - 2026-12-27: what did not help, and what the looks cost

- **Two more ways to train were tried and dropped.** Nothing at all for a win on time loses 93% against half pay. Three times as much self-play leads to kill hunting: more kills, fewer wins. [Both, with their rules](docs/experiments/2026-12-27-win-on-time.md)
- **What the looks since 0.10.4 cost,** measured with the same recordings: in a duel 0.06 ms more on the graphics chip (4.7 in all) and 0.1 ms more on the processor (2.6). In a 3v3 fight 0.6 ms less on the chip (7.5), because the camera is closer, and 0.3 ms more on the processor (4.4). Looking for somebody to watch now takes a tenth of a millisecond less.

### 0.11.5 - 2026-12-27: nobody is a statue

- **Heads turn** to an enemy hero who comes close, and look around when nobody does. The bones do it, on top of every clip.

### 0.11.4 - 2026-12-27: agents that attack

- **A win on time can pay less than a destroyed base** (`--on-time 0.5`), and self-play uses that now. Three agents trained with it win 100% against the pusher, 99% against the hunter they never met, instead of 81%, and beat the agents trained without it 79 to 21. They destroy the base in 25% of the measured matches instead of 3%. [The experiment](docs/experiments/2026-12-27-win-on-time.md), with its rule written first.
- **Three seeds of the first training for the whole hero,** instead of one. [The numbers](docs/experiments/2026-12-26-whole-hero.md)
- **Health bars of heroes make room for each other.**

### 0.11.3 - 2026-12-27: a first agent for the whole hero

- **The first agents trained with ultimates, heals and recall.** After 14 minutes on one core, one wins 100 of 100 matches against the pusher and 72 of 100 against the hunter. It heals and goes home when it is hurt, long after its lessons ended. It hardly ever destroys a base. One seed only. [The experiment](docs/experiments/2026-12-26-whole-hero.md)
- **Blows push bodies back,** the last one throws them, and heavy ones kick up dust.

### 0.11.2 - 2026-12-26: close to the fight

- **In team matches the camera chooses a scene:** the largest fight or an ultimate, for at least four seconds. Showing all heroes at once made them tiny. A duel still shows both.
- **Health bars no longer hide faces,** and team cloth is deep blue and red with darker folds. [With a picture](LOOKS.md).

### 0.11.1 - 2026-12-26: rewards for the new abilities

- **Healing pays by need:** a little below half hp, twice as much below 30%, and a wasted Renew costs something. Healing a teammate pays more than healing oneself. [The whole table](docs/RL_DESIGN.md#the-careful-rewards), with how each price could be cheated.
- **Holding an enemy hero pays** for each second, and a Bulwark pays for what it absorbs. Before, the enemy was paid for that damage and Bastion got nothing.
- **Exploration can start high and fade out** (`--explore`), and every update logs which share of decisions explored.
- Evaluations report how many Renews were used below half hp. Rewards have a part of their own for abilities, so cheating would show.
- Nothing is trained with these yet.

### 0.11.0 - 2026-12-26: ultimates, heals and the way home

- **Every hero has an ultimate,** from level 3. Kestrel's Lancefall rains on a place for two seconds. Bastion's Avalanche leaps into the enemies and stuns them. Willow's Wildbloom holds enemies and heals its team in a garden. `simulation/ultimates.py`.
- **Every hero can heal:** Renew gives itself a quarter of its hp, Wellspring gives 15% to all heroes and minions of the team close by. A heal that would do nothing is refused and stays ready.
- **Every hero can recall:** three seconds without a step or a hit, and it is at home. [All numbers](docs/GAME_DESIGN.md#heroes)
- **Each has an animation and an effect of its own.** Three new clips per hero, made from the same free movements; falling lances, a garden, and a circle of signs that fills up while light rises around the hero.
- **People have six buttons:** Q, W and R for the hero, D and F to heal, B to recall. Buttons show the level at which an ultimate is learnt.
- **Agents see and can do all of it:** 122 numbers instead of 111 in a duel, 25 outputs instead of 21. **Agents trained before cannot play any more.** Training starts again once rewards for the new abilities exist, which they do not yet. Two safeguards for beginners are described in [D-025](docs/DECISIONS.md).
- **Bots use everything, and no longer play like mirror images.** Each has habits of its own that come from the seed: when it retreats, when it saves an ability, which lane it prefers. Hunters walk out of a Lancefall.
- **The rules run twice as fast through `step`:** 6.1 us for a tick instead of 10.2 in 0.10.5 and 11.9 with the new abilities. More than half was Numba looking at each rule whenever it was called. Training already avoided that, so it is not faster than before.
- **Matches between bots are shorter,** because Wellspring keeps minions alive. A Kestrel pusher breaks an idle bot's base in 121 s instead of 176 s (median of 20 matches). In 20 duels between Kestrel's hunter and pusher, the pusher now wins 18, where the hunter won all before.
- Protocol 9.

## 0.10.x: a world of our own

How it is made: [art](art/README.md). Why: [D-023 and D-024](docs/DECISIONS.md).

### 0.10.5 - 2026-12-26: the large map in full detail

- **The 3v3 map is painted sharply,** at 6000 x 4400 pixels instead of a draft of 1440 x 1056: 48 pieces, joined by `art/finish.py`. So are the ruins of its buildings. The client needs 10 MB more memory for it.
- **Teams get the panels of the duel:** kills, towers and bases on top, a list of portraits at each side with hp, mana, level and countdown, and one large card for the hero in view. They were plain boxes of text.
- **Every hero in the list shows its abilities,** with a clock while they wait. Only the hero in view did.
- **Panels are only painted again when something in them has changed,** and portraits and badges are one picture each. The script of the display takes 3.4 ms for a repaint instead of 6.0 ms in 3v3, 4.0 instead of 8.5 ms in 5v5, and 2.9 instead of 3.3 ms in a duel (measured before portraits became one picture, laptop busy). `piece.gd`, `portrait.gd`.
- **Quake, Bulwark, Snare and Mend have pictures** on their buttons instead of two letters.
- **Fog of war is mist now.** It drifts, has soft edges, and lies over the land around the map too. It was a dark diamond. An update takes 0.3 ms instead of 0.8 ms, because only fields near a living unit are looked at (5v5, 999 snapshots, laptop busy with rendering).
- A new test plays a 3v3 as a player of the blue team sees it. No test had looked at team panels and fog before.
- **The hearts of the bases live:** molten stone turns in the red one, light in deep water in the blue one. They were flat discs of one colour. `pool.gdshader`.
- **Crystals look cut:** an uneven shape with a shoulder, and every facet shows another part of the inside.
- **Who joins late sees ruins** where towers have fallen before. They still stood until now.
- The README shows the game as it looks today: three films and seven pictures are new.

### 0.10.4 - 2026-12-26: abilities with weight

- **All effects are new:** light, dust, leaves and feathers instead of flat shapes with hard edges. `spark`, `trail`, `slash`, `beam`, `bubble` and `ring` are rewritten; `wave` and `crater` are new.
- **Dust and broken ground are painted ahead of time,** like the world. `art/effects.py` follows the light through a growing cloud, 16 moments of it, and lets Blender break stone once. 185 kB for both.
- **Quake** breaks the ground open, and the picture trembles for a third of a second. The same when a building falls.
- **Snare looks different from Lance** now. The client knows from the hero who threw it.
- **Whoever is held** stands between thorns that grow out of the ground, instead of below a circle of stars.
- **The 3v3 map is painted** in the same way as the duel: three lanes, three bridges, towers on round squares, camps with stone rings, two rune stones in the river. `art/place.py` reads from the map of the simulation where everything stands, and `tests/test_art.py` compares both maps with the rules. **Still a rough painting:** the sharp one follows.
- **The two creatures are our own,** made by `art/creatures.py`: Mossback in the camps, 10,861 triangles, and the Warden in the river, 11,128. At rest they look at the camera.
- **All models from the KayKit packs are gone,** and with them `arena.gd`, `iso.gd`, `characters.py`, three shaders and the second way to draw the world.
- The minimap shows the painted world on both maps.

### 0.10.3 - 2026-12-26: a castle and a tree

- **Bastion is modelled anew** by `art/bastion.py`: plate, towers of stone on the shoulders and the helmet, a shield like a gate, a stone hammer. 11,969 triangles. Quake brings the hammer down to the ground, Bulwark braces behind the shield.
- **Willow is modelled anew** by `art/willow.py`: a healer under hanging willow leaves, with branches that grow like antlers and a living staff. 14,176 triangles. Her shots leave the light in the staff.
- **Small boxes had the wrong colour** on all our characters: buckles and fittings were painted as if they were nothing but edge, almost white. Kestrel and the minions are painted again.
- The two old models are gone, and with them `parts.py`, `parts.npz` and the code for them.
- **Cost:** 2% more work for the chip on the 3v3 map: 3.12 instead of 3.05 million cycles for a picture, three runs each in turn, the same frozen fight with all six heroes in the match. The duel has only Kestrel, so nothing changes there.

### 0.10.2 - 2026-12-26: soldiers

- **The minions are modelled anew** by `art/minions.py`, with real proportions and new movements: a guard in plate and mail with sword and shield, and an acolyte in a robe, whose shots leave the tip of the staff. 6,809 and 5,177 triangles.
- **No more dark spots on cloth.** Both sides of a sheet are now cut along the same diagonal, so the back no longer comes through the front. Baked shadows on cloth are never black, and the outline of an inner side lies deeper. Kestrel is baked again with all of it, and has 14,873 triangles.
- The two KayKit skeletons that were minions before are gone. The 3v3 map still uses the others.
- **Cost:** no difference that can be measured. The chip needs 1.28 to 1.59 million cycles for a picture with the old minions and 1.29 to 1.39 with the new ones, three runs each in turn, the same frozen fight.

### 0.10.1 - 2026-12-26: no more lag

- **The game was drawn 2.5 times too large.** On a desktop scaled to 125%, a window of the old X11 kind gets 3072 x 1782 pixels on a screen of 1920 x 1200. The client now asks for Wayland first; where there is none, it still uses X11. Pictures above 2.4 million pixels are drawn smaller and stretched.
- **Units walk evenly.** Snapshots never arrive exactly on time, and each early or late one was a jerk. The client now runs on a clock of its own, 1.7 snapshots (85 ms) behind the server, about 35 ms more than before.
- **No more freezes in the first fights.** Every effect and every kind of unit is drawn once, unseen, while the match begins.
- **Less for the chip to do:** the wide circles are only their edge, the ground has a depth only where something stands on it, and at high speed the server sends 30 snapshots a second instead of 60.
- The thin frame around a fallen building is gone.
- **Measured** on an Intel UHD, screen of 1920 x 1200 at 125%. The first three rows are both versions side by side in the same 15 seconds, each with a live match of its own (0.10.0 had been open for half an hour); the last two are one version after the other:

  | | 0.10.0 | 0.10.1 |
  |---|---|---|
  | Graphics chip, busy | 41% | 15% |
  | Memory of the program | 406 MB | 325 MB |
  | Processor, of one core | 19% | 17% |
  | Steps of walking units that are a quarter too long or short, at speed 1 and 5 | 6.2%, 22.2% | 0.3%, 4.5% |
  | Pictures later than 20 ms in the first 25 seconds of a match | 9 | 1 (loading) |

  The loading at the start is one longer stop of about 0.4 seconds instead of two of 0.15 and 0.06.

### 0.10.0 - 2026-12-26: a painted world, and Kestrel

- **The 1v1 map is a painted picture** with height, sun, wind and water, made by `art/` in Blender from nothing but numbers. The camera has no perspective any more, so the map does not shift when it moves.
- **Kestrel is modelled anew** on a free body, with bow, quiver, feathers and new movements.
- **Models are loaded when they first appear.** Before, a duel loaded the scenery of the 3v3 map and all characters too.
- **Cost,** 0.9.7 and 0.10.0 in turn in the same frozen fight, Intel UHD, 1920 x 1200:

  | | 0.9.7 | 0.10.0 |
  |---|---|---|
  | Graphics chip for a picture | 7.0 to 8.7 ms | 4.2 ms |
  | Processor for a picture | 2.2 to 2.4 ms | 2.2 to 2.4 ms |
  | Drawings, triangles | 77, 221,000 | 45, 95,000 |
  | Building the map | 332 to 345 ms | 19 to 21 ms |
  | Video memory | 116 to 120 MB | 91 MB |
  | Memory of the program | 305 MB | 312 MB, of which an empty Godot window is 232 |
  | A picture without any graphics chip, 1280 x 720 | 98 to 105 ms | 24 to 28 ms |

## 0.9.x: looks

The plan and what it is based on: [asset pipeline audit](docs/ASSET_PIPELINE_AUDIT.md).

### 0.9.7 - 2026-12-26: wind

- **The map moves.** Flags wave, treetops sway, the wheel of the mill turns, now in the stream, and the smithies smoke.
- **Capes fly** behind a hero that runs and hang loosely behind one that stands. `characters.py` notes for each corner how freely it swings, and the graphics chip does the rest.
- **Blades leave an arc** in the colour of their team.
- **Cost,** 0.9.6 and 0.9.7 in turn in the same match: 2.59 ms of the processor for a picture both times (two runs each). The graphics chip took 5.7 to 8.2 ms before and 6.8 to 9.5 ms now (three runs each, with another window open), too uneven to tell a difference.

### 0.9.6 - 2026-12-26: characters of our own

- **Every hero has a shape of its own.** Kestrel is a falcon, with beak, eyes, crest, a cape of feathers and a quiver. Bastion is a walking castle, with battlements, a plume and a golden tower on cape and shield. Willow is a willow tree, with leaves hanging from her hat, a wreath with flowers and a cape of leaves.
- **Minions can be told apart at a glance.** The mage no longer wears Willow's hat: crystals grow from its skull. The ones with swords have a helmet with a crest in the colour of their team.
- **Folds and corners are darker,** on every character. How much daylight reaches each spot is worked out once, when the characters are built.
- `assets/parts.py` models all of this in Blender 5.1.2 without a window, and `characters.py` puts it on the original characters. Blender is needed only to change a shape. Bones, clips and one draw call for each character stay as they were.
- **Cost,** 0.9.5 and 0.9.6 in turn in the same fight: 183,000 and 203,000 triangles, 4.1 ms of the processor for a picture both times. Another match was running on this laptop meanwhile, so the times of the graphics chip said nothing and are left out.

### 0.9.5 - 2026-12-26: a nexus that defends itself

- **The base shoots.** It had no weapon, so a hero could take it apart alone once the tower was gone. Now it reaches as far as a tower, further than any hero, and deals 120 every 2 s. A hero alone dies after 10 s and would need 27 s. Its reach is drawn on the ground.
- **Slipstep makes Lance ready again,** at once or as soon as the last one has landed: each hero has one Lance in the air at most.
- **Minions march in formation:** three with swords side by side, the mage behind the middle one. They open the row to pass a tower and close it again.
- **Heroes find the bridge.** Whoever walks against the river bank is led along it to the bridge, as in other games of this kind. The saved agent learned before there was a river and pressed against the bank for 37% of its time against the random bot, once for 190 s. Now it is 0.1%. Measured over 32 matches of 280 s.
- `careful` rewards, for the next training: 0.5 points for a Lance that hits a hero within 1.5 s after a Slipstep, 2 for each 10% damage to a base, and -0.25 for each 10% of the own hp lost to its fire.
- **Not good yet:** the saved agent has never seen a base that shoots. It still wins every match against the four bots, but against the pusher, the hunter and itself always on time and no longer by destroying the base. The numbers are in [the experiment](docs/experiments/2026-12-25-rewards.md#a-changed-game-in-095). It needs new training.
- Recordings made before this version play differently now and are refused.

### 0.9.4 - 2026-12-26: a display like a finished game

- **A new display for duels:** score plate, a card for each hero with a photo of its model, pictures for the abilities, and a framed map. Teams keep their lists, in the new style.
- Health bars show what was just lost. Numbers jump, grow with the damage and keep apart.
- The display is painted only when it changes, ten times a second at most, and is one flat picture in between (`sheet.gd`). So all of this costs 0.05 ms of the processor for a picture; without it, 0.3 ms.
- `kit.gd` holds the pieces that everything on the display is drawn with. New typeface: Lilita One, licence OFL 1.1, which the registry now allows for fonts.

### 0.9.3 - 2026-12-26: shots you can read

- **New effects for everything that happens:** arrows with trails, a shining Lance, a stripe and dust for Slipstep, burning tower shots, bursts, sparks and dust, stones from a falling tower, pillars of light. They used to be plain balls.
- Three small shaders draw all of them (`spark`, `trail`, `beam`), without textures. Materials are made once and used again. The processor needs no more for a picture than before (2.8 ms, one run each).
- A dying hero no longer stays pale, and nobody stands inside the walls of the bridge.

### 0.9.2 - 2026-12-26: a map with two sides

- **The map of the duel is designed now.** Blue's land is cool and red's is in autumn. Each home is a small fort with a camp around it, a bridge of planks crosses the stream, and a mill and a ruin mark the middle.
- **One light for everything** (D-021). Characters, buildings, trees and ground share it, so they look like parts of one picture. Nothing neutral is orange any more: that was too close to red.
- Every unit has a soft shadow and a ring in its team's colour. Trees, rocks and walls darken the ground below them.
- The new list [LOOKS](LOOKS.md) shows what got better on the map, the characters and the design, with pictures.
- The picture costs the graphics chip no more than before. The map takes about 0.4 s to build at the start instead of 0.1 s.

### 0.9.1 - 2026-12-26: heroes shoot on the run

- **Legs and arms move on their own.** A hero runs while it shoots, keeps aiming at its target, and backs away from a pursuer instead of shooting over its shoulder. In the duel that was measured, 70% of all hero attacks happen on the move.
- **Feet stay where they touch the ground.** Minions run now. Their old walk was made for an eighth of their speed.
- **Blows land when the damage does.** Attacks begin 0.05 s before the blow. Some came a quarter of a second late.
- A hit makes a unit flinch and light up at its rim. It no longer turns white.
- The winners cheer.
- `characters.py` gives the clips our own names and makes them keep fixed promises, which the tests check in the finished files.

### 0.9.0 - 2026-12-26: every model has papers

- `godot_client/assets/registry.toml` says for every model and picture who made it, where it is from, its licence and what was changed. The licence texts are next to it. A file without an entry, or with a licence that does not suit a public repository, fails the tests.
- Characters are checked as well: one shared skeleton, one mesh, feet on the ground, at most 10,000 triangles.
- The README credits Kay Lousberg, whose free models the client uses.

## 0.7.x: full MOBA

### 0.8.8 - 2026-12-26: the same picture without the extra pass

- Glow and stronger colours were worked out on the finished picture, which cost one more pass over all of it. The colours are now in the materials themselves, and a flying Lance has a shine of its own.
- The graphics chip needs 7.0 ms instead of 8.9 ms for a picture of a 1v1 at 1920x1200. Edge smoothing is the largest single cost left, about 2 ms, and the client still drops it by itself on a chip that cannot keep up.

### 0.8.7 - 2026-12-26: small textures for simple colours

- The textures of the characters and buildings are only strips of colour. They are now loaded at 256 pixels instead of 1024, and look the same.
- Video memory in a 1v1 at 1920x1200: 141 MB before, 99 MB now. A laptop without a graphics card takes it from its ordinary memory.

### 0.8.6 - 2026-12-25: health bars are drawn when they change

- Each health bar is a picture of its own that moves with its unit. It is drawn again when hp, mana, shield or level change by a pixel, instead of 60 times a second.

Watching a live 1v1 at 1920x1200 now takes, as a share of one core and with the memory that belongs to it alone:

| | 0.8.1 | 0.8.6 |
|---|---|---|
| Window, normal speed / 10x | 21% / 24% | 17% / 21% |
| Server, normal speed / 10x | 2.2% / 11.8% | 1.5% / 7.0% |
| Memory of the server | 403 MB | 118 MB |

### 0.8.5 - 2026-12-25: heroes cannot walk on water

- The river stops heroes, also while they dash. They cross it on the lane. Shots fly over it, and minions wade through.
- It has a new curve, because the old one was not the same for both sides. The minimap shows it too.
- The hunter, and the hero of a person who clicks beyond the river, walk along the bank to the lane and cross there.
- The client gets the river from the server, so the protocol is now version 8. An older recording in which a hero went through the water stops with an error.

Agents that were trained without the river, 400 matches each:

| Agent | Against | Won before | Won now |
|---|---|---|---|
| `r5-careful94@250` | pusher | 99.8% | 99.8% |
| `r5-careful96-self@500` | hunter | 100% | 100%, but only 50% by destroying the base instead of 89% |
| `r2-hints92-self@500` | hunter | 100% | 100% |
| `r5-careful96-self@500` | `r2-hints92-self@500` | 35% | 37% |

`r5-careful96-self` spends 15% of a match with the hunter leaning against the bank. It has to learn about the river in a new training.

### 0.8.4 - 2026-12-25: the window does less for the same picture

The window's share of one core while somebody watches a live match, at 1920x1200:

| | 0.8.1 | 0.8.4 |
|---|---|---|
| 1v1, normal speed / 10x | 21% / 24% | 19% / 23% |
| 5v5, normal speed / 10x | 40% / 50% | 33% / 39% |
| Goes to draw one picture, 1v1 / 5v5 | 168 / 452 | 61 / 230 |
| Graphics chip for one picture, 1v1 / 5v5 | 9.9 / 12.5 ms | 9.2 / 11.7 ms |

- Trees, hills and stones that stand together are one mesh, with their colours in it, instead of one for each kind of model.
- Characters have 22 or 23 bones instead of 41. The others only helped the people who animated them.
- Minions and creatures move their bones 32 times a second instead of 60. Nobody outside the picture does.
- The panels at the sides are drawn ten times a second, whatever the speed of the match.
- The ground works out only what shows: no paving under the grass, no ripples outside the stream.

### 0.8.3 - 2026-12-25: training on a quarter of the processor

A run of 12 updates in a duel against itself, earlier versions and the pusher, with the default settings, from start to end:

| | 0.8.1 | 0.8.3 |
|---|---|---|
| Duration | 38 s | 17 s |
| Processor time | 71 s | 18 s |
| Memory | 737 MB | 464 MB |

- `--threads` is now 1 by default instead of 4. More threads mostly wait for each other: four are 14% faster than one, for three and a half times the processor time. To use more cores, train several agents at once.
- The earlier versions that a learner meets decide together in one compiled call, instead of eight calls to PyTorch.
- What a hero sees is stored once, also in teams. The critic's view of the whole team is put together when it is needed. Learning in 5v5 takes 616 MB instead of 1.8 GB.
- Learning itself did not change. A run that is continued with this version does not repeat the exact numbers of 0.8.1, because the random numbers are drawn in another order.

### 0.8.2 - 2026-12-25: a live match starts at once

Measured on the laptop that NEXUS is made on, before and after:

| | 0.8.1 | 0.8.2 |
|---|---|---|
| Until a match with trained agents can be watched | 11.6 s | 1.0 s |
| Processor time for that | 12.2 s | 0.7 s |
| Memory of the server | 358 MB | 99 MB |
| Server, 1v1 at 10x | 11% of a core | 7% |
| Server, 5v5 at 10x | 27% of a core | 12% |

- Compiled code is kept in `.compiled/`, in a folder named after the code itself. The first start after a change still compiles, every other one does not. Old rules can never run by mistake.
- Agents play without PyTorch. Their network runs in our own compiled loops, 20 times faster for one hero, with the same answers. Only the learner still needs PyTorch.
- Snapshots are built from whole columns. All 48,726 snapshots of four matches were identical to those of 0.8.1.
- Evaluations draw their random numbers differently, so repeating an old one gives slightly different numbers.

### 0.8.1 - 2026-12-25: smooth on weak computers

- The picture takes about a third less work to draw. A full 5v5 at 1920x1200 on the built-in graphics of the laptop that NEXUS is made on went from 40-44 to 61-67 frames per second.
- At 5x and 10x the match no longer stutters. The server was never late; there were too few frames.
- If frames still get lost, the client takes away polish by itself, and gives it back when there is room: first edge smoothing and glow, then shadows and sharpness. The simplest picture takes 40% of the work of the full one.
- The client stops at 60 frames per second, which leaves the rest of the computer alone.

### 0.8.0 - 2026-12-25: a world in 3D

- The client shows the match in 3D: animated heroes, minions and creatures, light and shadows, a paved lane, a stream, a forest, castles and stone towers. The rules did not change.
- Cloth, armour and shields take the colour of the team.
- Attacks, abilities, deaths, healing and level-ups have their own animations and effects. A fallen tower leaves a ruin.
- The camera follows the action by itself. 0 shows the whole map, 1 to 9 follow a hero, Escape returns to the action, and the mouse wheel goes closer.
- Run `godot --headless --path godot_client --import` once before the first start.

### 0.7.9 - 2026-12-25: a safer home and stronger towers

Agents trained before this version know another map. They still play, but not as well as measured.

- Heroes start and heal behind their base instead of in front of it, on both maps.
- Towers reach 8.5 instead of 6.5.
- Slipstep is ready again after 5 seconds instead of 10.
- Training can pay for achievements instead of hints (`--rewards`), on trial. The newest way, `careful`, also pays for tower damage and for healing at home when hp is low, and takes points for tower fire and every death. See [the experiment](docs/experiments/2026-12-25-rewards.md).
- New statistic: damage taken from towers.

### 0.7.8 - 2026-12-25: choosing the speed

- Buttons in the game window set the speed while watching: 0.5x, 1x, 2x, 3x, 5x, 10x, 50x, 100x, and one step slower or faster. While people play, the speed is fixed and there are no buttons.
- At high speed the server sends at most about 60 pictures a second, but never leaves out one in which a hero or building falls.
- Measured on a live 5v5 match with a trained team: 3x and 10x are exact, 100x reaches about 85x.

### 0.7.7 - 2026-12-25: lessons for beginners

- **Lessons:** a bot can tell a beginner at every decision what it would do. The advice fades, and then only winning counts (`--lessons 100`). On the large map, beginners without lessons almost always learned to hide. With lessons, three of three trial teams beat the pusher team within 100 updates.
- Towers and bases have the hp of a duel once for each hero in a team. Before, a trained team could rush one lane and win in about a minute.
- Each hero is rewarded for its own hp, deaths and levels, and damage to a building is worth the same to a hero in every team.
- New settings for training: `--discount` and `--buildings`. New statistics: kills with a teammate close by, time spent together, Wardens defeated.
- An agent on the wrong map, or in a team of the wrong size, now says so.

### 0.7.6 - 2026-12-25: following a team match

- A minimap, a feed of what just happened, and a scoreboard (Tab, and after every match) with damage and healing.
- For the hero in the middle of the picture: its abilities, and what its agent has decided to do right now. Players see this for their own team only.
- Training, evaluation and the ladder work on both maps: `--heroes 3 --map three-lanes`.

### 0.7.5 - 2026-12-25: three heroes

- **Bastion**, a sturdy protector: Quake hurts and stuns everyone around it, Bulwark absorbs damage.
- **Willow**, a supporter: Snare holds an enemy in place, Mend heals the ally in most need.
- On the large map, each hero also has a passive ability. A team gets Kestrel, Bastion and Willow, then the same again.
- New in the rules: stuns, roots, shields and healing.
- Agents see who every hero is and what affects it, bots use all abilities, and the client shows them.

### 0.7.4 - 2026-12-25: fog of war

- On the large map, a team sees only what is near its living units. Buildings are always visible.
- Agents learn from what their team sees, bots react only to that, and the server sends each player nothing else. Spectators see everything.
- A hidden enemy hero appears to an agent as "alive, but out of sight".

### 0.7.3 - 2026-12-25: the jungle

- Four camps between the lanes give experience. They fight back when hurt, give up a chase that leads too far, and return a minute after their defeat.
- From the second minute on, two Wardens guard the middle. The team that defeats one deals 25% more damage for a minute.
- A creature hit by both teams at once goes to the team that did more damage in that tick. A tie goes to nobody, so blue gains nothing from being processed first.

### 0.7.2 - 2026-12-25: three lanes

- A larger map with three lanes, a tower for each team in every lane, and matches of up to ten minutes: `--map three-lanes`.
- A base can be attacked as soon as one of its three towers has fallen, so a team can win through any lane.
- Bots spread over the lanes and play whole matches of 3v3 and 5v5.

### 0.7.1 - 2026-12-25: teams

- Any number of heroes per team, in the game, in training, in evaluation and on screen (`--heroes 2`).
- In a live match every hero is a seat of its own. People, bots and different agents can share a team: `--blue human,first --red pusher`.
- Teams learn together, in the way known as MAPPO: during training the critic judges from the views of the whole team, while each hero decides from its own view alone.
- A lane with one hero per team plays exactly as before, compared field by field.

## 0.6.x: playing it yourself

### 0.6.2 - 2026-12-25: take a seat

- `python -m backend --blue human --red RUN` waits until somebody takes the seat in the client. Right click walks or attacks, Q and W use the abilities, S stops.
- People follow the same rules as agents: clicks become the same commands, and the server decides everything.
- Any number of people can watch, close to a hero or the whole lane. Two people can play each other.
- `--save` records every match, and `--replay FILE` shows it again.
- Milestone 6 is complete.

### 0.6.1 - 2026-12-25: matches that can be played again

- A match can be saved as its seed, settings and commands, and played again exactly, in `simulation/replay.py`.
- Every recording carries a fingerprint of the state for every 5 seconds. If the rules have changed since, playing it stops with an error instead of showing a different match.

## 0.5.x: seeing it

### 0.5.1 - 2026-12-25: matches on screen

- `python -m backend` plays matches in real time, and the Godot client in `godot_client/` draws them: the isometric lane, heroes, minions, towers, abilities, damage, health, clock and result.
- Any two bots or trained agents can meet. A live match is, byte for byte, the match that would have been played without graphics.
- All art is original and drawn in code, so there are no image files.
- Client and server refuse to talk if their protocol versions differ. The client reconnects by itself.
- Milestone 5 is complete.

## 0.4.x: self-play

### 0.4.4 - 2026-12-25: beginners that dare to fight

- Fixed: many agents learned to hide at home, because an untrained critic promised them large rewards. It now expects nothing at first. With six seeds each, all six then beat the pusher, before it was two of six.
- Earlier versions that still win come back more often, and a run can begin with the agent of another one (`--start`).
- Three new agents win all of 200 matches against every bot and die less than before. The goal of this line, to beat every earlier agent with every seed, was **missed narrowly**: one pairing ended with 100 wins, 98 losses and 2 draws, another with 97 wins, 99 losses and 4 draws. After five attempts it stays a [known limit](docs/experiments/2026-12-25-self-play-with-levels.md).

### 0.4.3 - 2026-12-25: self-play with levels

- With levels, agents die a third less often against the pusher. Every self-play agent still beats every bot, but one of three loses to an agent trained on bots, and another to its own past. The goal for this step is **not reached yet**. The [experiment](docs/experiments/2026-12-25-self-play-with-levels.md) has every number.

### 0.4.2 - 2026-12-25: levels

- Heroes gain experience from enemies that die nearby, up to level 6. Each level brings more hp and damage, and a longer wait after death.
- Agents see their own level, the way to the next one, and the enemy's level. The view grew from 108 to 111 numbers, so agents from before this version cannot play it.
- 138,000 ticks per second on one core, down from about 158,000. The target is 100,000.

### 0.4.1 - 2026-12-25: agents that practise against themselves

- Three agents trained mostly against themselves win every match against every bot, and each later version beats the earlier ones.
- Two of the three also beat all three agents of 0.3.5. The third learned a single plan and loses to one of them, so the goal for this step is **not reached yet**. The [experiment](docs/experiments/2026-12-25-self-play.md) has every number.
- Training explores less, and its learning rate falls to zero over a run. With the old settings, self-play forgot within an hour how to beat the pusher.

## 0.3.x: learning

### 0.3.5 - 2026-12-25: the first agent

- Three agents, trained from three seeds for 6.6 million decisions each, win all of 200 matches against the scripted pusher, and all of 200 against the hunter they had never met.
- They die 4 to 10 times per match, because dying is cheap. Levels will change that.
- `python -m training.ladder` lets agents play each other and shows who beats whom.
- Milestone 3 is complete. The [experiment](docs/experiments/2026-12-25-first-agent.md) has the settings, results and limits.

### 0.3.4 - 2026-12-25: time decides

- After five minutes, the team whose tower and base have more hp left wins. Before, it was a draw, and agents trained against the pusher learned to draw every match.
- Agents can train against themselves (`self`) and earlier versions of themselves (`past`).
- Two agents can be evaluated against each other. Reports show how many wins came from destroying the base.

### 0.3.3 - 2026-12-25: runs that can be stopped, continued and judged

- `python -m training.run` trains an agent against scripted bots. It saves its settings, code version, numbers per update and checkpoints in `runs/<name>/`.
- A run that stopped continues from its last checkpoint and ends with exactly the same network as one that never stopped.
- `python -m training.evaluate` plays 200 matches against each of four bots on seeds that training never uses. It reports win rates with 95% intervals, and habits such as idling, deaths, lance hits and time in the fountain.
- New scripted bot, the hunter, who chases the enemy hero. Training refuses it, so it can show whether an agent only learned to beat the bots it practised on.

### 0.3.2 - 2026-12-25: a learner that can solve a puzzle

- The policy network chooses a direction, then an action, then a target for that action. It never makes a choice the game forbids.
- PPO, checked on a puzzle whose best possible score is known: it starts below 0.35 and must pass 0.95 of 1. The advantage estimate is compared with its written definition.
- PyTorch comes from its CPU-only index, so no CUDA packages are installed.

### 0.3.1 - 2026-12-25: many matches at once

- Matches run side by side in compiled code on several threads, against the learner itself or a scripted bot. Four threads play about 300,000 decisions per second, or 1.2 million ticks, with observations, masks and rewards included.
- Results are identical to playing the matches one by one, whatever the number of threads.
- The random bot no longer keeps a generator. Its choices follow from the match seed, the tick and the seat.

## 0.2.x: environment

### 0.2.4 - 2026-12-25: a standard environment

- `NexusLane` is a PettingZoo environment for two agents who decide at the same time. It passes PettingZoo's API and seeding tests with warnings treated as errors.
- A match that runs out of time has really ended, because the clock is a rule of the game that agents can see.
- Milestone 2 is complete.

### 0.2.3 - 2026-12-25: what an agent is rewarded for

- A win is worth 1 and a loss -1. Small hints reward getting ahead in base, tower and hero health, and in deaths.
- Hints only pay for changes, so running in circles earns nothing. Over a whole match they cancel out exactly, which a test proves on real matches.
- One team's reward is always the other's loss.
- Heroes count their kills and deaths.

### 0.2.2 - 2026-12-25: what an agent can do

- A decision is one of 9 directions, one of 4 actions, and one of 8 targets, 5 times per second.
- Masks remove choices that cannot work, separately for each action. They were checked against the game itself in every decision of whole matches: masked choices change nothing, allowed ones really happen.

### 0.2.1 - 2026-12-25: what an agent sees

- 108 numbers per hero: the clock, itself, the enemy hero, the five nearest minions of each side, buildings, and an enemy Lance in flight. Each number has a name for debugging.
- Everyone sees itself attacking to the right. In mirrored matches both teams see exactly the same, so one policy can play both sides.
- Enemy cooldowns are left out, because a player would not see them.

## 0.1.x: game rules

### 0.1.7 - 2026-12-25: fast enough to train on

- A benchmark replays whole recorded matches: 137,000 ticks per second on one core with other programs running, above the target of 100,000. That is 23 five-minute matches per second.
- Milestone 1 is complete. A full match plays without graphics, from the first wave to the fall of a base.

### 0.1.6 - 2026-12-25: bots that play whole matches

- Three scripted bots: idle, random, and a pusher that follows its wave, avoids tower fire, aims Lance ahead of its target and goes home when hurt.
- The tower has 1000 hp instead of 1500 and the base 1500 instead of 2000. Before, an unopposed push took a median of 214 of the 300 seconds, and 4 of 40 pushes against a random bot ran out of time. Now it takes about 180 seconds and none do.
- Whole matches are tested: the pusher wins from both sides, two pushers stay exact mirrors to the last tick, and random play never breaks a rule.

### 0.1.5 - 2026-12-25: towers and protected bases

- Towers shoot the nearest minion in reach, or a hero if there is no minion. They stay on a target until it dies or leaves.
- Hurting a hero near their tower, with an attack or a Lance, makes the tower turn on you.
- A base cannot be hurt while its tower stands, and minions leave it alone until then.

### 0.1.4 - 2026-12-25: minion waves

- Every 30 seconds each team sends three melee minions and one ranged. They march in their own lines past their own tower and go for the nearest enemy they notice.
- Each team has room for three waves. Slots of dead minions are used again, and nothing carries over.
- Fixed before release: minions stepped one after another, so blue's minion moved first and red's reacted to it. The exact-mirror test caught it. All minions now choose their step from the same positions.

### 0.1.3 - 2026-12-25: solid bodies

- Heroes push each other apart instead of overlapping. Each gives way by half.
- Towers and bases are solid. Walking into one off-centre slides you around it, and ruins no longer block.
- A dash passes through units, but never through a building.
- Each unit reports how fast it really moved during the last tick.

### 0.1.2 - 2026-12-25: Lance and Slipstep

- Lance: an aimed projectile that hits the first enemy on its path. It can be dodged, and it checks its whole path each tick, so it never jumps over anyone.
- Slipstep: a short dash that also cuts short the pause after an attack.
- Both cost mana, and only when they work. Being out of mana, on cooldown or not aiming does nothing.
- Buildings neither stop a Lance nor take damage from it.

### 0.1.1 - 2026-12-25: heroes can fight

- Basic attacks, with a quarter second of standing still after each one.
- Damage lands at the end of the tick, all at once, so two heroes can kill each other.
- Death, respawn at home after 8 seconds, a healing fountain, and slow mana recovery everywhere.
- Every tick reports what happened as events: damage, deaths, respawns.
- Attack range is measured between the edges of bodies. The tower's range went from 7.5 to 6.5 to keep its reach about the same.

## 0.0.x: foundation

### 0.0.1 - 2026-12-25: two heroes on an empty lane

- Heroes walk a mirrored 1v1 lane. A match ends when a base falls, or in a draw after five minutes.
- The same config, seed and commands always give the same match, byte for byte.
- Contracts for units and commands, design documents, and two benchmarks behind the main technical choices.
