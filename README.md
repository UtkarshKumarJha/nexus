# NEXUS

A CPU-first multi-agent MOBA simulator. A headless Python simulation owns the game, reinforcement-learning agents learn to play it, and a Godot client draws it.

**Status: agents learn to win the 1v1 lane, and people can watch or play them.** Heroes fight with attacks and two abilities, minion waves march, towers shoot, and a match ends when a base falls. After about 20 minutes of training on a laptop CPU, an agent beats every scripted bot in the project, including one it never met. The [changelog](CHANGELOG.md) shows the version lines and what comes next.

## Run it

You need [uv](https://docs.astral.sh/uv/). It installs Python 3.13 if it is missing.

```bash
uv sync                      # install
uv run pytest                # tests
uv run pytest -m slow        # hundreds of matches, before finishing a milestone
uv run ruff check .          # lint
uv run ruff format .         # format
uv run mypy                  # types
uv run python -m benchmarks.simulation     # speed of the game, about 15 s
```

Train an agent, watch it, and see how well it really plays:

```bash
uv run python -m training.run first --seed 1     # --resume continues after an interruption
uv run tensorboard --logdir runs
uv run python -m training.evaluate first         # or the name of a bot, such as pusher
```

Watch a match, or play one yourself:

```bash
uv run python -m backend --blue first --red pusher     # two agents or bots; human takes a seat
godot --path godot_client                              # in another terminal
```

![A person plays blue against the scripted pusher](docs/images/playing.png)

Right click walks or attacks, Q and W use the hero's two abilities, S stops. Keys 1 to 9 follow a hero, 0 shows the whole map, and Tab the scoreboard. Several clients can watch the same match. `--save` keeps recordings in `replays/`, and `--replay FILE` shows one again.

Teams of up to five play on a map with three lanes, a jungle and fog of war:

```bash
uv run python -m backend --map three-lanes --heroes 5 --blue hunter --red pusher,hunter,pusher,hunter,hunter
```

![The end of a match of three against three](docs/images/spectator.png)

The client needs [Godot 4.7](https://godotengine.org/download/linux/) or later. It is a single file: put it in `.godot-bin/godot`, and the tests find it there too.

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
