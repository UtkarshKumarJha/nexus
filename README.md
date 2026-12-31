<div align="center">

# NEXUS

![Kestrel, Bastion and Willow before the castle of the blue team](docs/images/title.webp)

**An original MOBA that artificial agents learn to play, on an ordinary laptop.**

![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Godot 4.7](https://img.shields.io/badge/Godot-4.7-478CBF?logo=godotengine&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-CPU%20only-EE4C2C?logo=pytorch&logoColor=white)
![PettingZoo](https://img.shields.io/badge/PettingZoo-environment-44cad9)

![Spears rain on a trained agent at the bridge, and it defeats the bot that threw them](docs/images/fight.webp)

*A trained agent, in blue, against a bot that hunts heroes. Six seconds before the end it slips out of the rain of spears and strikes back, with 52 of its 800 hp left.*

</div>

## What it is

- **A real game.** A lane with towers and bases, minion waves, a river that only the lane crosses, abilities, levels and healing at home.
- **Agents that learn it.** They start with random moves and learn by playing, first against bots, then against themselves. A simple bot may advise them in the beginning; after that, only results count. No GPU is needed.
- **Something to watch and play.** A Godot client shows live matches and replays, and you can take a seat yourself.

One against one is the focus now. A larger map for teams of up to five exists as well, but no trained teams play on it yet.

## Watch an agent grow up

![Four ages of the same agent in the same seconds of a match](docs/images/learning.webp)

Today's best agent at four ages, against the hunter, in the same six seconds of the match. Untrained, it walks around at home while its base burns. After 50 updates of its network it fights at the bridge, and has died three times. After 250 it holds the bridge, but it has died four times. After 750 it has died twice, but the red tower has fallen, and it walks on into the red half. The heroes wear their old costumes here.

The curve and the table are from three agents before it, who learned a simpler game:

<picture>
<source media="(prefers-color-scheme: dark)" srcset="docs/images/learning-curve-dark.svg">
<img src="docs/images/learning-curve-light.svg" alt="Matches won by updates: from 0% to nearly 100% within 300 updates, against both bots">
</picture>

*Three agents, 200 matches against each bot at every age, with starting positions never used in training. A bot advised them during the first 100 updates. Lines are their average, bands reach from the worst to the best of the three.*

| After 750 updates | Agent 1 | Agent 2 | Agent 3 |
|---|---|---|---|
| Pusher, a bot that follows the waves and attacks towers | 200 of 200 won | 200 | 199 |
| Hunter, a bot that chases heroes, **never met in training** | 200 of 200 won | 200 | 200 |
| Random moves | 200 of 200 won | 200 | 200 |

**Since then the game has grown,** and these three cannot play it any more: heroes have ultimates, heals and a way home now. Three new agents had about a quarter of an hour of training each, on one processor core. They win 100 of 100 matches against the pusher and 97 to 100 against the hunter, whom they never met, and they heal and go home when they are hurt. [How they learned it](docs/experiments/2026-12-26-whole-hero.md), and [what made them attack](docs/experiments/2026-12-27-win-on-time.md)

What agents are still bad at:

- **Finishing.** Most matches are still won on time. Between equal agents hardly any base falls.
- **Growing beyond themselves.** Self-play narrowly missed its goal: of three agents, one was only even with an earlier version of itself. [All numbers](docs/experiments/2026-12-25-self-play-with-levels.md), also those of the failed attempts.

## The game

![The whole map of a duel](docs/images/map.webp)

<table>
<tr>
<td width="50%"><img src="docs/images/bridge.webp" alt="A Lancefall comes down on the bridge, and the agent below it heals itself and its minions"><br><b>One way across.</b> The river stops heroes, and the lane is the only crossing.</td>
<td width="50%"><img src="docs/images/level-up.webp" alt="Right after its kill the agent is at level 3 and lets its first Lancefall rain"><br><b>Kills pay.</b> Experience brings levels: more hp, more damage.</td>
</tr>
<tr>
<td><img src="docs/images/base-attack.webp" alt="A blue agent and its minions at the burning red base, behind the ruin of the tower"><br><b>Break the base.</b> The tower has fallen. The minions go first, because the base shoots further than you do.</td>
<td><img src="docs/images/player.webp" alt="The view of a player with the ring that shows their reach"><br><b>Your seat.</b> What you see when you play: the ring is your reach, and your abilities wait in the corner.</td>
</tr>
</table>

![An agent brings down a tower, which falls in a cloud of dust](docs/images/tower-falls.webp)

*The agent brings down the first tower while its enemy waits to come back.*

| Ability | Key | What it does |
|---|---|---|
| **Lance** | Q | Flies straight and hits the first enemy in its path. It can be dodged |
| **Slipstep** | W | A short dash, to dodge, chase or flee. It also makes Lance ready again |
| **Lancefall** | R | The ultimate, from level 3: lances rain on a place for two seconds |
| **Renew** | D | Heals you by a quarter |
| **Wellspring** | F | Heals you and everybody of your team close by, minions too |
| **Recall** | B | Stand still for three seconds, and you are at home. A single hit ends it |

![Three ultimates above: lances rain, a giant lands, a garden grows. Below: two heals, and the circle of a recall](docs/images/abilities.webp)

*Above, the ultimates of the three heroes: Lancefall, Avalanche and Wildbloom. Below: Renew, Wellspring and Recall.*

Kills bring gold, and gold buys [eight different items](docs/GAME_DESIGN.md#gold-and-items) at home. From the third minute on, a siege makes buildings weaker with every wave, so a match ends with a fallen base.

Destroy the tower to open the enemy base, then destroy the base. Both shoot further than you do, so let your minions go first. If time runs out, the healthier buildings win. [All rules and numbers](docs/GAME_DESIGN.md)

The rules, the code, the shaders, the painted worlds and all characters are original ([how they are made](art/README.md)). The bodies and movements below the clothes are free ones ([details](godot_client/assets/README.md)).

<details>
<summary><b>The larger map: three lanes, up to five against five</b></summary>
<br>

![The whole large map in a match of five against five bots](docs/images/three-lanes.webp)

<table>
<tr>
<td width="50%"><img src="docs/images/fog.webp" alt="The same moment as the blue team sees it: the red half lies in the dark, and two enemies are out of sight"><br><b>Fog of war.</b> The same moment through the eyes of the blue team. Hidden enemies are never sent to your screen.</td>
<td width="50%"><img src="docs/images/team-fight.webp" alt="Red spears rain on a blue Willow at the crossing of a lane"><br><b>Three heroes.</b> The red Kestrel lets spears rain on the blue Willow. A moment later the blue Kestrel defeats the red Willow, and it is one for one.</td>
</tr>
</table>

| Hero | Role | Abilities | Ultimate | Also |
|---|---|---|---|---|
| **Kestrel** | Fragile, fights from afar | **Lance** and **Slipstep**, as in a duel | **Lancefall** rains on a place | Hits wounded targets harder |
| **Bastion** | Sturdy protector | **Quake** hurts and stuns everyone around it. **Bulwark** absorbs damage | **Avalanche** leaps into the enemies and stuns them | Takes less damage when wounded |
| **Willow** | Supporter | **Snare** holds an enemy in place. **Mend** heals the ally in most need | **Wildbloom** holds enemies and heals its team in a garden | Heals teammates close by |

**Who they are,** and why the same three stand on both sides: [the story of NEXUS](docs/STORY.md).

Scripted bots play here. Trained teams come after the duel.

</details>

## Made for ordinary laptops

<picture>
<source media="(prefers-color-scheme: dark)" srcset="docs/images/cheaper-dark.svg">
<img src="docs/images/cheaper-light.svg" alt="What a duel needs now compared with version 0.8.1: 9% of the starting time, 25% of the processor time to train, 29% of the server's memory, 63% of the memory to train, 83% of the window's processor time">
</picture>

*Measured on a laptop with an Intel i7-1360P and no graphics card. The window's share is of one of its 16 threads, at 1920x1200.*

## Try it

You need [uv](https://docs.astral.sh/uv/), which also installs Python, and [Godot 4.7](https://godotengine.org/download/) or later. Godot is a single file: save it as `.godot-bin/godot`.

```bash
uv sync                                                # install
uv run python -m backend --blue human --red pusher     # the match
.godot-bin/godot --headless --path godot_client --import   # once: prepare the models
.godot-bin/godot --path godot_client                   # the picture, in another terminal
```

Press **Enter** in the client to take your seat.

| Input | Does |
|---|---|
| Right click | Walk, or attack what you clicked |
| Q, W, R | The hero's two abilities and its ultimate, towards the pointer. Hold the key to see how far, let go to use it, right click to keep it |
| D, F | Heal yourself, or everybody around you |
| B | Recall: go home, if nobody hits you for three seconds |
| S | Stop |
| 1 to 8, or a click | At home and while defeated: buy an item. The shop opens by itself |
| 1 to 9 | While you only watch: follow a hero |
| 0 | Show the whole map |
| Escape | Back to your hero, or to the action |
| Mouse wheel | Closer, or further away |
| Tab | Scoreboard |
| M, N | Sound, or only the music, off and on |
| Buttons at the bottom | While only agents play: speed from 0.5x to 100x |

Watch teams, or mix people and bots:

```bash
uv run python -m backend --heroes 2 --blue archer --red archer   # Kestrel and Bastion on the lane
uv run python -m backend --map three-lanes --heroes 5 --blue hunter --red pusher,hunter,pusher,hunter,hunter
uv run python -m backend --map three-lanes --heroes 3 --blue human,hunter,hunter --red hunter
```

Several clients can watch the same match. `--save` keeps recordings in `replays/`, and `--replay FILE` shows one again.

### Train your own agent

**Version 0.12.0 changed the rules, and new agents are still in training.** The two included ones play up to version 0.11.33 (`git checkout v0.11.33`). `runs/c1-five102` is a trained duel agent. Of 200 matches each it won 96% against the pusher and 86% against the hunter, a bot it never trained with (`uv run python -m training.evaluate c1-five102`, [how it was made](docs/experiments/2026-12-27-win-on-time.md)). An older one, `b4-far103`, is there to compare. To play against it:

```bash
uv run python -m backend --blue c1-five102 --red human
```

Your own first agent takes about 20 minutes on a laptop:

```bash
uv run python -m training.run first --seed 1     # --resume continues after an interruption
uv run python -m training.evaluate first         # how well does it really play? (--blind: does it use what it sees of its team?)
uv run python -m backend --blue first --red human
uv run tensorboard --logdir runs                 # learning curves
```

## How it works

```mermaid
flowchart LR
    sim["<b>simulation</b><br>the game and all its rules"]
    env["<b>environment</b><br>what a hero sees, can do<br>and is rewarded for"]
    train["<b>training</b><br>PPO and self-play"]
    agents["<b>agents</b><br>bots and trained policies"]
    back["<b>backend</b><br>live matches in real time"]
    godot["<b>godot_client</b><br>picture and input"]
    sim --> env --> train --> agents
    sim --> back
    agents --> back
    back <-->|WebSocket| godot
```

- **One source of truth.** The rules exist once, in `simulation/`. The client only draws, and training never touches the network.
- **Exactly repeatable.** The same seed and commands give the same match, byte for byte. Replays rely on that.
- **Fast.** The duel runs at about 90,000 game ticks per second on one core, 4,500 times faster than real time.

<details>
<summary><b>Use the game from Python</b></summary>

Let two bots play a match without graphics:

```python
from agents.arena import play_match
from agents.scripted import pusher, random

match = play_match(blue=pusher, red=random, seed=0)
print(match.outcome.name, match.tick / 20, "seconds")
```

Use it as a [PettingZoo](https://pettingzoo.farama.org/) environment:

```python
from environment.parallel import NexusLane

env = NexusLane()
views, infos = env.reset(seed=0)
while env.agents:
    actions = {a: env.action_space(a).sample(mask=views[a]["action_mask"]) for a in env.agents}
    views, rewards, terminated, truncated, infos = env.step(actions)
```

Or give the orders yourself:

```python
import numpy as np
from simulation import COMMAND, MatchConfig, new_match, step

match = new_match(MatchConfig(), seed=0)
commands = np.zeros(2, COMMAND)  # one record per hero: 0 is blue, 1 is red
commands["move_x"] = 1.0, -1.0  # both walk towards the middle
step(match, commands)  # one tick, 0.05 s of game time
print(match.entities["x"][:2], match.outcome.name)
```

To debug inside the compiled loop, set `NUMBA_DISABLE_JIT=1`. It then runs as ordinary Python with identical results.

</details>

## Progress

| | Milestone | State |
|---|---|---|
| 0 | Foundation | Done |
| 1 | A complete one-against-one lane | Done |
| 2 | Training environment | Done |
| 3 | First trained agent | Done |
| 4 | Self-play | Done, goal narrowly missed |
| 5 | Godot client | Done |
| 6 | Play against the AI, watch, replay | Done, but no person has play-tested it yet |
| 7 | Full MOBA | Teams, lanes, jungle, fog and heroes are done. **Trained teams are in progress** |

Every step is a tagged version. The [changelog](CHANGELOG.md) tells what each one brought.

## Development

```bash
uv run pytest                # tests
uv run pytest -m slow        # hundreds of matches, before finishing a milestone
uv run ruff check .          # lint
uv run ruff format .         # format
uv run mypy                  # types
uv run python -m benchmarks.simulation     # speed of the game, about 15 s
```

## Documents

| Document | Answers |
|---|---|
| [PROJECT_VISION](docs/PROJECT_VISION.md) | What are we building, and what are we not? |
| [ARCHITECTURE](docs/ARCHITECTURE.md) | How do the parts fit, and what must stay true? |
| [GAME_DESIGN](docs/GAME_DESIGN.md) | What are the rules and starting numbers? |
| [RL_DESIGN](docs/RL_DESIGN.md) | What do agents see, do and get rewarded for? How do we know they learned? |
| [ASSET_PIPELINE_AUDIT](docs/ASSET_PIPELINE_AUDIT.md) | Where do the models come from, what looks wrong, and what is the plan? |
| [EXECUTION_ROADMAP](docs/EXECUTION_ROADMAP.md) | What is done, what is next, and when is it finished? |
| [DECISIONS](docs/DECISIONS.md) | Why was it done this way, and on what evidence? |
| [DEVELOPMENT_WORKFLOW](docs/DEVELOPMENT_WORKFLOW.md) | How is work done and committed here? |
| [LOOKS](LOOKS.md) | What got better on the map, the characters and the design? With pictures |
| [CHANGELOG](CHANGELOG.md) | What changed, version by version? |

## Licence

[MIT](LICENSE), for the code and for everything the [registry](godot_client/assets/registry.toml) calls `own`. Works of others keep their own licences, listed below.

## Credits

All characters stand on the body of **MakeHuman** and move with clips of **Mesh2Motion** (both CC0). The typeface is **Cinzel** by the Cinzel Project Authors (OFL 1.1). The [registry](godot_client/assets/registry.toml) lists every file with its origin and licence.
