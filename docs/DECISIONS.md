# Decisions

What was decided, why, and what would change it. Add new entries at the end; mark old ones as replaced rather than rewriting them.

All measurements are from one laptop: Intel i7-1360P (4 fast and 8 slow cores), 15 GB RAM, no GPU, Fedora 43. Tables show the range over two runs on a quiet machine. With other programs busy, the same benchmarks ran up to 3.5 times slower, so check the load before comparing numbers.

## Given from the start

These came with the project and are not up for debate in day-to-day work:

- The Python simulation is the only authority on game rules. Godot draws and sends input.
- Training runs headless on a CPU.
- The client is Godot 4, isometric 2.5D.
- The first complete match is 1v1 on one lane.
- The environment follows PettingZoo and Gymnasium.
- PPO first. MAPPO only when teamwork needs it.
- All content is original or properly licensed.

## D-001 Packages live at the repository root and appear when needed

`simulation/`, `environment/`, `agents/`, `training/`, `backend/` and `godot_client/` sit at the root, as `CLAUDE.md` describes. Each folder is created when its first real code is written. Empty placeholder folders would suggest progress that has not happened.

**Revisit if** NEXUS is ever published as a library. `agents` is too common a name to install into other people's environments.

## D-002 Python 3.13, with dependencies added one milestone at a time

NumPy and Numba now; PettingZoo in M2, PyTorch in M3, FastAPI in M5. On 2026-12-25 the whole planned set was resolved together on Python 3.13 and 3.14 without conflict, including NumPy 2.5.5, Numba 0.68.1, Gymnasium 1.4.0, PettingZoo 1.28.0, PyTorch 2.16.0 (CPU) and FastAPI 0.168.4. `uv.lock` pins exact versions.

On Linux, PyTorch from PyPI pulls in CUDA packages. M3 must take it from PyTorch's CPU index through `tool.uv.sources` ([uv guide](https://docs.astral.sh/uv/guides/integration/pytorch/)).

## D-003 State is one structured array, updated by compiled loops

Four implementations of the same representative tick were checked for equal results, then timed on one core with `benchmarks/state_layout.py`. Ticks per second:

| Layout | 32 units (1v1) | 128 units (5v5) |
|---|---|---|
| Python objects | 7,400 - 7,900 | 500 - 530 |
| NumPy vectorised | 24,100 - 24,500 | 5,700 - 6,000 |
| Numba, separate arrays | 429,000 - 441,000 | 34,500 - 34,900 |
| **Numba, one structured array** | **420,000 - 424,000** | **31,600** |

Training needs 82,000-94,000 ticks/s in 1v1 (D-006), so only Numba is fast enough. The structured array gives up at most 10% of the speed and wins on simplicity: one object to pass, copy, hash and send.

**Cost:** rules are written as plain loops over records, and type checking stops at the compiled function.

## D-004 The map is centred on the origin and the teams are exact mirrors

Flipping the sign of a number is exact in floating point, so blue's position is always precisely the negative of red's. This makes "neither side has an advantage" a test with no tolerance, and lets one policy play both sides.

## D-005 A fixed 0.05 s tick, with time stored as whole ticks

20 ticks per second is enough for a responsive hero: at 14 units/s the fastest planned projectile moves 0.7 units per tick, less than a hero's width of 1.0. A faster tick would cost training time in proportion. Durations that are not whole ticks are rejected instead of quietly rounded.

## D-006 The simulation only has to outrun the learner

Measured with `benchmarks/ppo_budget.py` for a network with two layers of 256:

| Work | 1 thread | 4 threads |
|---|---|---|
| PPO update, 4 epochs | 27,000 - 34,000 samples/s | 41,000 - 47,000 samples/s |
| Choosing actions, 32 at a time | 267,000 - 322,000/s | 273,000 - 651,000/s |
| Choosing actions, 2 at a time | 53,000 - 60,000/s | 49,000 - 80,000/s |

When both heroes learn and act every 4 ticks, each sample costs 2 ticks. Matching the learner therefore takes 82,000-94,000 ticks/s.

Three consequences:

1. The M1 target is 100,000 ticks/s on one core of a quiet machine. The representative tick in D-003 runs about 4 times faster than that, so there is room for real rules and no case for rewriting the game in C++ or Rust.
2. Many matches must share each network call. Asking for 2 decisions at a time is at least 5 times slower per decision than asking for 32.
3. Start with many matches in one process. Add worker processes only if M3 profiling shows the simulation holding training back. *Settled in 0.3.1:* threads inside one process reach 1.2 million ticks/s (`benchmarks/vector.py`), so no worker processes are needed. Eight threads are no faster than four on this laptop.

**Checked in 0.1.7:** the finished 1v1 lane runs at 137,000 ticks/s through `step`, measured with `benchmarks/simulation.py`.

## D-007 No randomness once a match has started

The seed only sets the starting positions. A replay is therefore the config, the seed and the commands. If a rule ever needs chance, such as critical hits, its generator state must be stored in `MatchState`.

## D-008 Compiled code is kept on disk, separately for every version of the code

Numba's `cache=True` watches only the file containing the function. Tested here: after changing the tick rate in `config.py`, the cached kernel kept moving heroes at the old rate, with no warning. Until 0.8.1 everything was therefore compiled in every process, which grew from 0.5 s to 9 s and took 190 MB.

Since 0.8.2 the folder is named after a hash of every file in `simulation/`, `environment/`, `agents/` and `training/` (`simulation/compiled.py`). Any change leads to an empty folder and so to fresh code, and a test checks it. Starting takes 0.2 s from the second time on.

## D-009 One command format for policies, scripts and people

Movement is a joystick vector. Click-to-move and pathfinding produce that vector outside the rules. Humans and AI therefore play by the same rules, and replays need only one format.

## D-010 Our own small PPO

*Confirmed in 0.3.2.* Stable-Baselines3 is the best ready-made option, but its masked PPO masks each choice independently. Here the valid targets depend on the chosen action. It also has no built-in opponent pool. RLlib brings a distributed system we do not need. Ours is about 250 lines with the network, and a test makes it solve a puzzle with a known best score.

## D-011 PettingZoo at the edge, arrays in the training loop

*Confirmed in 0.2.4.* `environment/parallel.py` implements PettingZoo's `ParallelEnv` and passes its API and seeding tests. That interface builds dictionaries for every agent on every step, which works against sharing network calls between matches (D-006). Observations, masks and rewards are therefore compiled functions on arrays, and PettingZoo is a thin wrapper around them.

## D-012 When time runs out, the healthier buildings win

Until 0.3.3, a match that reached five minutes was a draw. Three trial runs of over 4 million decisions each, against the pusher alone, all ended the same way: from about update 200, every match was a draw. Attacking risked a loss worth -1, and waiting was free.

Now the team with more hp left in its tower and base wins on time. It is a common tie-breaker, both players can see it coming, and mirrored matches still end in a draw. Evaluation reports wins by destroying the base separately, so a win on time cannot pass for one.

**Alternative kept in reserve:** later waves that grow stronger, if agents learn to take a small lead and hide.

## D-013 The client gets whole snapshots as JSON

After every tick the server sends everything a client needs to draw that moment, about 1.7 kB for a lane, or 34 kB per second. A client can join at any time, miss nothing it needs, and be debugged by reading the messages. Sending only changes, or a binary format, would save bandwidth that costs nothing on one computer.

**Revisit if** clients connect over the internet, or if building the messages takes a noticeable part of a tick.

## D-014 Teams share one network, and only the critic sees more than one hero

One network for every seat learns from every hero's experience, and it is why agents that were trained as blue can play red. Heroes with different abilities can share it because each one sees which hero it is.

The critic gets the views of its team, not the full state with everything the enemy hides. What a team cannot know should not decide how its choices are judged, and it needs no second description of the state to keep in step with the first.

**Not measured:** whether the team critic beats one that sees a single hero. That needs a comparison with several seeds.

## D-015 The large map is a preset, and the lane stays as it was

Lanes, jungle and fog are switches in `MatchConfig`, and `three_lanes()` turns them on together. The 1v1 lane keeps its rules, its speed and its trained agents, and stays the place to test ideas in minutes instead of hours. Every step of Milestone 7 was compared with the lane before it, field by field, to show that nothing changed there.

**Cost:** features that only exist on the large map, such as creatures, make the view of an agent depend on the map. An agent can only play the map and team size it was trained for.

## D-016 The client draws in 3D, with models from the public domain

Until 0.7.9 every unit was a flat shape drawn in code. The owner found it not good enough to show anybody, and more flat shapes would not have changed that. Now the same angled view shows real 3D: animated characters, light and shadows. The simulation stays flat, and its messages did not change.

The models are from the KayKit packs, which are CC0: free for every use, with no conditions. Only files the client uses are in the repository, without the animations it does not play, 7 MB in all. What makes the game look like itself is made here: ground, water, team colours, effects and the map.

**Renderer:** Godot's Compatibility renderer, because the client must run next to a training on a laptop without a graphics card.

**Cost:** Godot has to import the models once before the client starts.

## D-017 Agents play without PyTorch

The network of an agent has 110,000 numbers and runs once for each hero, five times a second. PyTorch is made for large batches: one hero took 240 us, and loading it took 190 MB and 1.6 s. `agents/actor.py` reads the same checkpoints and does the same arithmetic in compiled loops, in 7 us. A test compares its choices with those of PyTorch.

PyTorch stays where it is good: learning, and choosing for all learners at once.

**Cost:** the shape of the network is written down twice. Whoever adds a layer to `Policy` has to add it to `Actor`, and the test fails until then.

## D-018 One thread for each training run

Measured in 0.8.3 for duels against itself, earlier versions and the pusher:

| Threads | Decisions per second | Decisions per second of processor time |
|---|---|---|
| 1 | 9,400 | 9,460 |
| 2 | 10,769 | 5,439 |
| 4 | 10,713 | 2,709 |

The batches are small, so threads spend most of their time waiting for each other, and they wait by spinning. Several runs with one thread each use the same cores far better, and experiments need several seeds anyway.

**Revisit if** networks or batches become several times larger.

## D-019 The river belongs to the rules

Until 0.8.4 the stream was paint: the client drew it, and heroes walked through it. The owner found that wrong. Now `simulation/lanes.py` says where it runs, `movement.py` keeps heroes out, and `welcome` sends its shape, so the client cannot draw it anywhere else.

The curve that the client had drawn was not the same for both sides, which would have broken D-004. The new one is, to the last bit, and uses no sine: the last digits of a sine can differ between computers, and recordings compare all of them.

**Agents** need no new input. They know where they are, and the river never moves. Those trained before 0.8.5 did not learn about it, and some lean against the bank.

## D-020 Animations keep promises, so the client needs no timings

`godot_client/assets/characters.py` builds every clip so that a run carries exactly one unit per second and an attack begins 0.05 s before its blow. `motion.gd` plays them and knows nothing about single characters. `tests/test_assets.py` measures both promises in the finished files.

The other way, markers and a settings file for each character, would have to be kept right by hand for every new model.

## D-021 One light for everything, written in our own shaders

Until 0.9.1 characters, trees and ground each had their own material and roughness, and the picture was darkened by a film curve. Now all of them share `godot_client/shaders/daylight.gdshaderinc`: a soft sun, blue light from above and warm light from below, without shine. The colours of buildings, trees and props are read from the pack's picture once, changed to fit (wood, leaves, rock), and stored in the corners of the shapes.

**Good to know:** the Compatibility renderer works with the colours of the screen. A colour that is made linear by hand comes out too dark.

**Cost:** a new kind of thing in the world needs this include, or it will stand in another light.

## D-022 Own parts are modelled by a script and hang on one bone each

**Replaced by D-024.** The last characters with such parts went in 0.10.3, and `parts.py` with them.

Since 0.9.6, `godot_client/assets/parts.py` builds the beak of Kestrel, the battlements of Bastion, the leaves of Willow and the rest in Blender, without a window, from a few functions: feather, tube, box, crystal. It writes `parts.npz`, and `characters.py` puts the parts on the original characters.

**Why not `.blend` files and exported models?** A script can be read, compared and changed in a commit, and it finds places on the clothes by itself. The originals stay exactly as their author made them, with all bones and clips.

**Each part follows one bone.** That is right for hats, armour and feathers on a stiff cape. Cloth that bends over several bones needs weights, which this cannot do yet.

**Cost:** changing a shape needs Blender 5.1. Building the game does not.

## D-023 The world is one picture, painted ahead of time

Since 0.10.0 the 1v1 map is a single picture of 5040 x 3840 pixels. `art/world.py` builds the land, every stone and every leaf from numbers, and Blender follows the light through it for some hours, once. The camera of the game always looks in the same direction and has no perspective, so nobody can see that the world is flat. A second picture holds the height of each pixel, so units walk behind towers and columns. A third says where the sun shines, where wind blows and where water flows, and the shader moves those. Fallen buildings are four more small pictures.

**Why?** Real light between leaves and stones is far beyond what a laptop can calculate 60 times a second. Looking up a finished picture costs the same for a meadow and for a forest of a million leaves. Measured on an Intel UHD chip at 1920 x 1200, in the same frozen fight: 4.2 ms for a picture instead of 7.0 to 8.7 ms, 45 drawings instead of 77, and the map stands after 20 ms instead of 340.

**The picture is packed as BC1, not BC7.** The better format looks the same here, needs twice the memory, and made drawing without a graphics chip six times slower (157 against 24 to 28 ms at 1280 x 720), because Mesa has a fast path only for the older one.

**Cost:** the camera cannot turn or tilt. Each change of the map needs a new render, and the picture must fit the map of the simulation exactly: `tests/test_art.py` compares the two.

**Since 0.10.4 the 3v3 map is painted as well,** 120 x 88 units instead of 84 x 64. The scripts read from `art/place.py` which map it is, so both have the same stones, trees and light. The old scenery and its models are gone.

**No smoothing of edges for the whole picture any more.** It cost a third of all the time, and a painted world has smooth edges already. Since 0.11.24 a rim around each figure smooths only its edge. It needs one copy of the picture (0.5 ms), and one bit of blue in it tells figures from the world.

## D-024 Our own characters are made by a script, on a free body with free movements

Since 0.10.0 `art/people.py` dresses the characters: every plate, feather, strap and weapon comes from a function. Blender calculates the light in all folds once and writes it into one picture of 1024 x 1024 with the colours. The body below is the base mesh of MakeHuman and the movements are from Mesh2Motion, both given to the public domain (CC0). `art/body.py` carries the movements over to our skeleton.

**Why not finished models?** Free realistic ones do not match each other, and nobody would recognise them as NEXUS. Why not an image or model generator? The good ones need a paid service or a strong graphics card, and their licence is less clear.

**This replaces D-022** for every character that is made this way. Since 0.10.4 those are all characters: the two creatures of the 3v3 map were the last from the original packs, and `characters.py` went with them.

**Cost:** 14,794 triangles instead of about 6,000 for a hero, which is why the limit in `tests/test_assets.py` rose to 15,000.

## D-025 Beginners are kept from recalling by accident

Recall takes three seconds in which any step ends it. Two things follow for an agent that explores by chance, and both were seen in tests:

- **It would never finish one.** With five decisions a second, it would have to choose to stand still 15 times in a row. So the action mask leaves only standing still while a hero recalls. This is the one place where a mask removes something that would work. People and bots can still break it off.
- **It would do nothing else.** Recall costs nothing and is allowed almost everywhere, so an untrained network chose it as soon as it had left its base, and came back at once. So new networks start with a low preference for Recall and the two heals (`SELDOM` in `training/lane.py`). It is a starting value, and training can change it.

**What was not done:** a cooldown for Recall, or a ban near the base. Both would be rules for people as well, made only to help training.

**Bots have habits.** Two copies of one bot on a mirrored map played mirrored matches, which looks lifeless and teaches agents a single opponent. Small differences in their thresholds now come from the seed and the slot, so matches differ and can still be repeated. Seed 0 has none, for tests that need exact mirrors.

## D-026 Heroes and soldiers wear their own colours, not those of a team

Decided by the owner on 2026-12-29. Until 0.11.28 the cloth of a hero took the colour of its team. Every costume had to be planned around a blue or red area, and no hero had colours that people remember.

**What tells the teams apart now:** the ring on the ground, the bar, the frame of the portrait and the light of abilities. All of them are outside the model.

**Soldiers followed in 0.11.32,** also decided by the owner, on 2026-12-30. Both armies wear the same. Many of them stand in one heap, so the glow below each became a clear ring. Nothing in the client colours a body by its team any more.

**Cost:** in a mirrored fight the two Kestrels look the same. If that turns out to be hard to read, the ring should become stronger, not the costume blue.

## D-027 Items are bought with one more action, and nobody buys for you

Decided on 2026-12-31. The owner asked for items and progression.

- **One action, `BUY`, whose target is the item.** It fits the shape every policy already has: an action, then a target that is masked for that action. In a duel there are eight enemy rows, so there are eight items.
- **Only at home or while dead,** so going home is a decision with a second reason, and nobody shops in a fight.
- **What an item changes that every hero has** (damage, range, pace) is written into the hero once. The rest is asked for where it matters, with `owns`. Items cannot be sold, so nothing has to be undone.

**What was not done:** buying automatically from a list, as some games offer. It would have been easier to learn, but then no agent could ever show which items are good. Bots do follow a list.

**Events now say which action caused damage.** Until 0.11.33 a hit by Lance was recognised by its size, because no attack was as strong. With items that is no longer true.

**Cost:** agents trained before 0.12.0 cannot play any more: they see fewer numbers and have fewer choices. Recordings of older versions are refused.

## D-028 A match ends with a base: the siege

Decided on 2026-12-31. The owner asked for matches that finish. Paying half for a win on time (0.11.4) made agents attack more, but teams still destroyed a base in fewer than 2% of matches. The reason was in the rules: equal waves cancel each other out in the middle, so a small lead and patience beat every risk.

**Chosen:** buildings take more damage with every wave from a certain minute on, waves grow, and a champion leads the wave where a tower has fallen. Bots now finish 88% to 95% of their matches in the time limit. [All numbers](GAME_DESIGN.md#the-siege)

**Alternatives:** growing waves alone changed little on the large map (10% of 5v5 matches), because both sides grow alike. Fewer hp for buildings would let a team that rushes one lane win in a minute. No time limit at all would let two careful teams play for ever, which no training run can afford.

**Whether trained agents finish as well** is for their evaluation to show, `base_destroyed` in `training/evaluate.py`.

## D-029 Soldiers have no bones in the client

Decided on 2027-01-01. In a 5v5 fight up to 40 soldiers are on the map, and each had a skeleton of its own, an animation tree, two skinned bodies and a sheet for its shadow.

**Chosen:** the import writes every moment of their clips into a small picture (`import_body.gd`), and one draw call poses all soldiers of a kind (`ranks.gd`). Legs and arms still play different clips, and heads still turn. Heroes and creatures keep their bones, because they are few and have more to do.

**Cost:** a new clip for soldiers must be listed in `import_body.gd`, and their cloth only knows how fast they run. Their vertex fields are full floats, because Godot 4.7.2 loses numbers from smaller ones in this renderer.

**Alternative:** fewer triangles alone. It was tried first and saved little, since the work was in the number of bodies, not in their detail.
