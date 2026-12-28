# Asset pipeline audit

26 December 2026, client 0.8.8 (`91483b7`), Godot 4.7.2. Direction set by the owner: **polished cartoon fantasy, fully 3D**, one coherent game and not a collection of downloads. **This is history since 0.10.4:** no model of these packs is left in the game, see D-023 and D-024. Nothing in the client was changed for this audit: sections 1 to 3 describe 0.8.8, section 4 is the target. **What of it is built stands in section 5.**

## In short

- **The base is sound and stays.** All seven characters come from one artist, share one skeleton and one set of clips, and rebuild byte for byte from the original packs.
- **The weak points are motion and colour, not models.** Minions glide, heroes shoot with frozen legs, units turn into white blobs when hit, and a blue tower wears an orange roof. All of this can be fixed with what is already here, without Blender and without new downloads.
- **Characters cost the graphics chip next to nothing.** Heroes can become richer. Edge smoothing is the expensive part.
- **The licences are clean, but the record is thin.** Everything is CC0, yet no licence text is in this public repository, and no check stops an unlicensed file.
- **Blender comes in at step 5 of 6.** It is needed for new shapes, not for the first four steps.

![Every character in the light of the game: heroes and minions of both teams, then the two creatures of the large map](images/audit/characters.webp)

## 1. What exists

### Characters

| File | Used for | Triangles | Bones | Clips | Size in game |
|---|---|---|---|---|---|
| `ranger.glb` | Kestrel | 4,797 | 22 | 6 | 1.00 |
| `knight.glb` | Bastion | 5,274 | 23 | 6 | 1.12 |
| `mage.glb` | Willow | 4,949 | 22 | 5 | 0.98 |
| `skeleton.glb` | Minion | 6,245 | 23 | 4 | 0.66 |
| `skeleton_mage.glb` | Minion that shoots | 6,107 | 22 | 4 | 0.66 |
| `barbarian.glb` | Jungle camp (large map) | 5,285 | 22 | 4 | 1.30 |
| `skeleton_warrior.glb` | Warden (large map) | 6,468 | 22 | 4 | 2.10 |

- **Build:** `assets/characters.py` merges 9 to 15 parts and the weapon into one mesh, drops bones that move nothing, and keeps only the clips that are played. One character is one draw call.
- **Skeleton:** the originals have 41 bones with the same names and the same bind pose in all seven files. A clip moves the hand identically in each of them (checked for six clips).
- **Materials:** one for each character. `figure.gdshader` replaces it: it recolours the cloth for the team, and vertex colour carries two notes, red for dye and green for glowing eyes. **Blue and alpha are free.**
- **Textures:** one strip of colours for each character, loaded at 256 pixels. The three skeleton pictures are the same file three times.
- **Clips not used yet:** the packs hold 76 clips for heroes and 95 for skeletons. `Hit_A`, `Hit_B`, `Running_C`, `Cheer`, `Taunt`, `Block_Hit` and `2H_Ranged_Aiming` are among them.

### World

24 models from one pack, 18 to 5,659 triangles, sharing a single picture of colours. `arena.gd` bakes those colours into the corners and joins everything in a block into one mesh, which is why the map takes few draw calls. Ground, water, grass, rings and shields are shaders made for NEXUS.

### Light

| Part | Now |
|---|---|
| Sun | One, warm, energy 0.95, one shadow map of 2048 that follows the zoom |
| Fill | One flat blue colour, energy 0.42. No sky, no reflections |
| Tone | Filmic. No glow, no colour correction: they cost an extra full-screen pass and left in 0.8.8 |
| Edges | MSAA 2x, dropped automatically on weak chips by `quality.gd` |
| Renderer | Compatibility (D-016), and it should stay |

## 2. What looks wrong

Ordered by how much a viewer notices. Measured in one recorded duel, `r5-careful96-self@500` against itself, 300 seconds, seed 3.

![Left: three units are white blobs because they were just hit. Right: the blue tower has an orange roof and the red hero is one flat shape](images/audit/fight.webp)

| # | Problem | Evidence | Where |
|---|---|---|---|
| 1 | **Minions glide.** Their feet are far too slow for their speed | At their size the walk carries 0.4 units/s, and they move at 3.0: 7.7 times too fast. `Running_C` of the same pack carries 3.0 | `figure.gd:31` |
| 2 | **Legs freeze when a hero attacks on the move** | 70% of hero attacks happen while moving. One clip drives the whole body for up to 0.55 s | `figure.gd:251` |
| 3 | **Heroes shoot over their back** | 39% of the hits on the move come while walking away from the target. The look at the target lasts one snapshot (50 ms), then movement turns the hero back | `world.gd:113`, `:128` |
| 4 | **Hits erase the unit.** It turns white, with white sparks on top | In a fight, units flash 20 to 27% of the time. Up to 59% of the pixels around such a unit are nearly white | `figure.gdshader:26`, `:29` |
| 5 | **Team colours lie.** Orange is on both teams' buildings | Roof, doors, flag posts and wall beams have hue 17 to 29 degrees, the red team has 7. A blue tower reads as half red | `figure.gd:147` |
| 6 | **Backs are one flat colour.** The camera mostly sees hoods and capes | Hood and cape take the pure team colour without any shading of their own | `figure.gdshader:24` |
| 7 | **Two units share a silhouette.** Willow and the shooting minion wear the same hat | See the first picture. At normal zoom a hero is only about 100 of 1200 pixels tall, so the outline is what counts | `figure.gd` `LOOKS` |
| 8 | **Three surfaces in one scene.** Matte characters, shiny plastic trees, a detailed stone floor | Roughness 0.78, 0.5 and 0.95. Trees are more saturated (up to 0.91) than the heroes in front of them (0.76 to 0.81) | `arena.gd:209` |
| 9 | **Units float.** Nothing darkens the ground below them | Only the long shadow of the sun, easily lost on dark stones | |
| 10 | **Some blows land late** | The hand is furthest forward 244 to 283 ms after the damage for the chop (Bastion's first ability, minions) and the throw (Lance). The other four measured fit within 15 ms | `LOOKS`, second number |
| 11 | **No reaction and no stun pose** | A hit is only a flash. A held hero keeps idling below its stars | `figure.gd:205` |

A *walk* is on the wish list, but **nothing in the game walks**: every unit has one speed. The name is reserved, and the clip comes with the first rule that slows somebody down.

## 3. What it costs

One frozen fight at 1920x1200, 7 figures, Intel Iris Xe. Each part was switched off and on again five times. The viewer was drawing next to it, so trust the differences more than the total. The total measured alone the night before, in another fight, was 7.0 ms.

| Part | Graphics chip | Range |
|---|---|---|
| Whole picture | **5.9 ms** | |
| Edge smoothing (MSAA 2x) | **2.1 ms** | 1.4 to 2.2 |
| All figures with rings, shields and bars | 1.0 ms | 0.6 to 1.7 |
| of this, rings and shields | 0.65 ms | 0.2 to 0.9 |
| of this, **the characters themselves** | **too small to measure** | -0.2 to 0.2 |
| Shadows | 0.6 ms | 0.3 to 0.8 |
| Patterned ground | 0.5 ms | 0.4 to 0.7 |
| Forest, rocks, hills | 0.2 ms | 0.0 to 0.4 |
| Grass | 0.25 ms | too noisy to trust |

- 52 draw calls and 106,000 triangles in view, plus 44,000 for the shadows. 80 MB of video memory.
- Moving the bones of one character takes **4.6 µs** a step. A trial of the controller proposed below, with one layer, takes 5.1 µs.

**What follows from it**

1. There is no bottleneck that blocks better characters. 5,000 to 10,000 triangles for a hero are fine, since Godot already draws simpler versions from far away.
2. The real limits are full-screen work and see-through layers. New effects should be few and small, not large and transparent.
3. Not worth the effort now: the three equal skeleton pictures (0.7 MB), unused tangents, smaller files.

**Budget for every step below:** at most 0.3 ms more on the chip and 0.1 ms more on the processor for a picture, or the step says why.

## 4. Target design

### Pipeline: Blender for new parts, `characters.py` stays

As built in 0.9.6. The originals never pass through Blender:

```text
own parts: parts.py in Blender ─> parts.npz ─┐
KayKit original, unchanged ──────────────────┴─> characters.py ─> Godot
```

`characters.py` already does the last step well: it is exact and needs no extra program. It also works out the shading of folds, which takes one to two minutes for all seven characters on one core.

**Contract for every character**, checked by a test:

| Rule | Value |
|---|---|
| Skeleton | The KayKit 1.0 skeleton, names unchanged. `head`, `handslot.l` and `handslot.r` always stay, for items later (today two heroes lack the left one) |
| Axes and size | Faces +Z, feet at 0, about 2.4 units tall. Size in the game is set by the client |
| Mesh | One mesh, one material, at most 10,000 triangles for heroes and 6,500 for minions |
| Vertex colour | Red: dye. Green: glow. **Blue: baked shading in folds** (new). Alpha: free |
| Clips | The names below, 30 steps a second, no movement of `root` |

**Do not mix KayKit 1.0 with the newer 2.0 packs.** The new packs come with a new rig (`Rig_Medium`). Mixed, they would need retargeting and would break the shared skeleton, the best property the project has. The 1.0 packs hold enough clips.

### One character scene and one controller

`Figure` stays the only scene for units, and its calls stay: `show_state`, `attack`, `cast`, `hit`, `fall`. Two things move out of it:

- **`CharacterLook`**, a resource for each unit with model, size, cloth hues and timings. It replaces the `LOOKS` table, so a new hero is a `.glb` and a `.tres`, without new code.
- **`CharacterAnimator`**, one `AnimationTree` for all of them:

```text
idle / run / stunned ─> pace ─> + attack or ability (upper body only while moving) ─> + hit (added on top) ─> death
```

![Trial outside the game. Back row: today, the legs stand still. Front row: the legs run while the arms aim](images/audit/layering.webp)

The trial shows that it works with today's files. It uses only features that the installed Godot 4.7.2 has: filters on `AnimationNodeOneShot`, additive mixing, and markers in an `Animation`.

### Animation conventions

`characters.py` renames the clips, so the client never sees the names of a pack.

| Name | Loops | Rule | Heroes | Skeletons |
|---|---|---|---|---|
| `idle` | yes | | `Idle` | `Idle_Combat` |
| `walk` | yes | Reserved until something slows units | `Walking_A` | `Walking_D_Skeletons` |
| `run` | yes | Pace = speed in the game / natural speed of the clip | `Running_A` | `Running_C` |
| `attack` | no | Marker `impact` at the moment of the blow | by weapon | by weapon |
| `ability_1`, `ability_2` | no | Marker `impact` | as today | |
| `hit` | no | Upper body, added on top, at most 0.3 s, not more often than twice a second | `Hit_A` | `Hit_A` |
| `stunned` | yes | While `held` is above 0 | to be chosen | to be chosen |
| `death` | no | Ends on the ground and stays there | `Death_A` | `Death_C_Skeletons` |

- **Impact:** the server reports damage when it has happened, so the client starts the clip shortly before `impact`. The build measures natural speed and impact instead of somebody guessing them.
- **Blending:** 0.15 s between idle and run, 0.05 s into an attack, 0.12 s out of it.
- **Aim:** while an attack shows, the upper body keeps looking at the target.

### Licence registry

One file, `godot_client/assets/registry.toml`, and a test that fails for every file under `assets/` without an entry. Its first content:

| Files | Work | By | Licence | Version |
|---|---|---|---|---|
| `characters/{ranger,knight,mage,barbarian}*` | KayKit Adventurers 1.0 | Kay Lousberg | CC0 1.0 | `672074b73ba2` |
| `characters/skeleton*` | KayKit Skeletons 1.0 | Kay Lousberg | CC0 1.0 | `15b62b9bad12` |
| `world/*` except `pattern.png` | KayKit Medieval Hexagon 1.0 | Kay Lousberg | CC0 1.0 | `84fa4e91af6a` |
| `world/pattern.png` | Ground pattern | NEXUS | own | |

An entry holds: files, title, author, source, version, licence, date, what was changed, and the credit line. For generated models also the tool, the plan and its terms on that day.

- **Allowed:** CC0, CC BY with a visible credit, own work.
- **Not allowed in this public repository:** non-commercial or no-derivatives licences, raw Mixamo files, anything taken from another game, anything without a clear licence.
- **Open today:** the three licence texts are not in the repository, the README does not credit Kay Lousberg (not required, but fair), and **the project itself has no licence**, although it is public (MIT since 2026-12-28).

### What Blender scripts should do

| Script | Gain | Needs Blender |
|---|---|---|
| Check the contract (bones, clips, triangles, registry) | High: finds mistakes before anybody sees them | No, Python |
| Measure natural speed and impact of clips | High: ends sliding feet and late blows | No, done for this audit |
| Bake shading of folds into vertex blue | High: capes and hoods get depth, for free while playing | Yes |
| Put a new part on the shared skeleton (hat, shoulder, weapon) with weights from the nearest bone | High: own silhouettes | Yes |
| Export every `.blend` the same way, without a window | Medium: no settings by hand | Yes |
| Bevel, triangulate, set normals | Medium | Yes |
| Contact sheet of all characters, front and back, both teams | Medium: every change can be compared | No, Godot draws it in the real light |
| Portraits for the display | Later | No, Godot |

Scripts are good at repetition and at simple shapes. They do not replace an artist for a new hero: shapes such as faces, hair and creatures need a person or a licensed model.

## 5. Plan and state

Each step is one version with its own test, tag and pictures before and after. The order puts what everybody notices first, and Blender where it is first needed.

| Step | State | What | Finished when |
|---|---|---|---|
| **1. Registry and contract** | Built, 0.9.0 | `registry.toml`, licence texts, contract test, credit in the README | A file without an entry and a character with a wrong bone both fail the test |
| **2. Motion** | Built, 0.9.1, see below | Own clip names, `Running_C` for minions, pace from speed, `CharacterLook`, `CharacterAnimator` with layers, held aim, `hit`, `stunned`, impact | Feet within 10% of the ground speed. Legs move in every attack on the move. Blows within 60 ms of the damage. Processor within budget |
| **3. Colours that tell the truth** | Built, 0.9.2, see below | Buildings and flags in team colours, neutral wood brown, softer hit flash, calmer trees, one roughness for all | Nothing neutral within 25 degrees of hue of a team. Fewer than 15% nearly white pixels around a unit that was hit |
| **4. Standing on the ground** | Built, 0.9.2, see below | A soft dark spot below each unit, a calmer stone floor, light tuned on the contact sheet | Chip within budget, checked at all three quality levels |
| **5. Blender** | Built, 0.9.6, see below | Install it. Shade the folds of all characters | Folds are dark and open places are not, checked by a test |
| **6. Own shapes** | Built, 0.9.6, see below | A new head for the shooting minion, then one distinctive part for each hero | Each unit is recognisable as a black outline at 100 pixels |

**Step 2 became simpler than planned.** The build itself makes every clip keep its promises: a run carries one unit per second, and an attack begins 0.05 s before its blow. The client therefore needs no markers and no timings, `LOOKS` shrank to model, size and cloth, and a separate resource for each unit would hold nothing more. The controller is `motion.gd`. `stunned` is not built, because nothing in a duel of two Kestrels stuns. It costs 0.15 ms of the processor for a picture (2.80 before, 2.95 after, mean of two runs each), a little over the budget.

**Steps 3 and 4 were built together,** because both depend on one thing: a light that everything shares (`shaders/daylight.gdshaderinc`, D-021). The original colours of the pack came back, and the map of the duel was designed instead of only filled: [LOOKS](../LOOKS.md) lists it. The hit flash was already made softer in step 2; the share of white pixels was not measured again. Wood is at a hue of 33 degrees now, 26 away from red.

The price, 0.9.0 against 0.9.2 in turns, the same frozen fight at 1920x1200 with a second client open: the chip needs 7.8 to 9.4 ms before and 7.0 to 7.8 ms after (two and three rounds; one round before was disturbed and left out), the processor 2.76 and 2.82 ms (one round each). Triangles went from 139,000 to 185,000, video memory from 74 to 79 MB. Building the map at the start takes about 0.4 s instead of 0.1 s.

**Steps 5 and 6 became one.** The plan was to send whole characters through Blender and to prove that nothing gets lost on the way. Now nothing makes that way: Blender only models the new parts, by script, and `characters.py` hangs each on one bone (D-022). So the round trip and its test were dropped. All five units of a duel's map were drawn as black outlines of about 100 pixels from three sides: each can be told apart, Kestrel least well from behind. That was judged by eye, by the one who made them.

New effects (0.9.3) and a new display (0.9.4) came in between, because they show in every second of a match. **No new character pack was added.**

## 6. What stays as it is

The seven models, `characters.py` as the last step, the joined map meshes, the Compatibility renderer, `quality.gd`, the calls of `Figure`, and the rule that the client never decides anything about the game.

## 7. Not checked

- The time that the graphics chip needs for 0.9.3 to 0.9.6: another match was running each time.
- One match and one laptop. The share of attacks on the move belongs to these two agents.
- The furthest point of the hand stands in for the moment of impact. Step 2 checks it by eye.
- The large map, its two creatures and matches faster than 1x were not measured.

Measuring scripts are kept outside git, in `runs/helpers/audit-2026-12-26/`.
