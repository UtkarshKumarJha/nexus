<div align="center">

# NEXUS

**An original MOBA that artificial agents learn to play, on an ordinary laptop.**

![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Godot 4.7](https://img.shields.io/badge/Godot-4.7-478CBF?logo=godotengine&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-CPU%20only-EE4C2C?logo=pytorch&logoColor=white)
![PettingZoo](https://img.shields.io/badge/PettingZoo-environment-44cad9)

![A team fight in the middle lane](docs/images/fight.gif)

*Five against five, recorded live. These teams are scripted bots. Trained teams are the next step.*

</div>

## What it is

- **A real game.** Three lanes, towers, minion waves, a jungle, fog of war, and three heroes with abilities and levels. Matches run from one against one up to five against five.
- **Agents that learn it.** They learn by playing, first against bots and then against themselves. In a duel they start from random moves. On the large map, a bot gives them lessons first. No GPU is needed.
- **Something to watch and play.** A Godot client shows live matches and replays, and you can take a seat yourself.

The rules, the code, the shaders and the map are original. The characters and buildings are free models by [Kay Lousberg](https://www.kaylousberg.com), who gave them to the public domain ([details](godot_client/assets/README.md)).

## The game

![The whole map, five minutes into a match](docs/images/three-lanes.png)

<table>
<tr>
<td width="50%"><img src="docs/images/playing.png" alt="A person plays blue against a bot"><br><b>Play it yourself.</b> One against one, on a single lane.</td>
<td width="50%"><img src="docs/images/fog.png" alt="The map as the blue team sees it"><br><b>Fog of war.</b> You see what your team sees. Hidden enemies are never sent to your screen.</td>
</tr>
<tr>
<td><img src="docs/images/heroes.png" alt="Bastion under its shield, facing Willow"><br><b>Three heroes.</b> Here Bastion hides behind its Bulwark.</td>
<td><img src="docs/images/spectator.png" alt="The end of a match with the scoreboard"><br><b>Follow a match.</b> Minimap, events, scoreboard, and what each agent is doing.</td>
</tr>
</table>

| Hero | Role | Abilities | On the large map also |
|---|---|---|---|
| **Kestrel** | Fragile, fights from afar | **Lance** hits the first enemy in its path. **Slipstep** dashes | Hits wounded targets harder |
| **Bastion** | Sturdy protector | **Quake** hurts and stuns everyone around it. **Bulwark** absorbs damage | Takes less damage when wounded |
| **Willow** | Supporter | **Snare** holds an enemy in place. **Mend** heals the ally in most need | Heals teammates close by |

Destroy a tower to open the enemy base, then destroy the base. If time runs out, the healthier buildings win. [All rules and numbers](docs/GAME_DESIGN.md)

## Can the agents really play?

One against one, yes. The three newest agents were tested in 200 matches against each bot, from starting positions never used in training:

| Opponent | Agent 1 | Agent 2 | Agent 3 |
|---|---|---|---|
| Pusher, a bot that follows the waves and attacks towers | 200 won | 200 won | 200 won |
| Hunter, a bot that chases heroes, **never met in training** | 200 won | 200 won | 200 won |
| Random moves | 200 won | 200 won | 200 won |

What does not work yet:

- One of the three is only even with an agent that trained against bots alone, and another is only even with an earlier version of itself. So self-play narrowly missed its goal. The [experiment](docs/experiments/2026-12-25-self-play-with-levels.md) has every number, including the four failed attempts before.
- There are no trained teams yet. In 2v2 to 5v5, scripted bots play.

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
| Q, W | The hero's two abilities, towards the pointer |
| S | Stop |
| 1 to 9, 0 | Follow a hero, or show the whole map |
| Escape | Back to your hero, or to the action |
| Mouse wheel | Closer, or further away |
| Tab | Scoreboard |
| Buttons at the bottom | While only agents play: speed from 0.5x to 100x |

Watch teams on the large map, or mix people and bots:

```bash
uv run python -m backend --map three-lanes --heroes 5 --blue hunter --red pusher,hunter,pusher,hunter,hunter
uv run python -m backend --map three-lanes --heroes 3 --blue human,hunter,hunter --red hunter
```

Several clients can watch the same match. `--save` keeps recordings in `replays/`, and `--replay FILE` shows one again.

### Train your own agent

Trained agents are not part of the repository. Your first one takes about 20 minutes on a laptop:

```bash
uv run python -m training.run first --seed 1     # --resume continues after an interruption
uv run python -m training.evaluate first         # how well does it really play?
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
- **Fast.** The duel runs at 138,000 game ticks per second on one core, 6,900 times faster than real time.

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
| [EXECUTION_ROADMAP](docs/EXECUTION_ROADMAP.md) | What is done, what is next, and when is it finished? |
| [DECISIONS](docs/DECISIONS.md) | Why was it done this way, and on what evidence? |
| [DEVELOPMENT_WORKFLOW](docs/DEVELOPMENT_WORKFLOW.md) | How is work done and committed here? |
| [CHANGELOG](CHANGELOG.md) | What changed, version by version? |
