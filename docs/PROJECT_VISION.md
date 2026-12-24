# Vision

NEXUS is an original 5v5 MOBA in which the players can be AI agents that learned the game by playing it, humans, or both.

Build a real simulation first, teach it to play second, make it beautiful third.

## What the finished project does

- **AI vs AI:** trained agents, past checkpoints and scripted bots play each other.
- **Human vs AI:** a person controls one hero, with AI teammates and opponents.
- **Spectator:** anyone can watch a live match or a replay, with statistics and agent decisions on screen.
- **The game:** three lanes, minion waves, towers, bases, jungle camps, objectives, buffs, fog of war, and several heroes with their own abilities.

## What makes it worth building

- Agents learn from interaction. Scripted bots exist as opponents and yardsticks, and are never presented as learned behaviour.
- It trains on an ordinary laptop CPU. No GPU is needed at any stage.
- Every claim that an agent improved is backed by win rates against fixed opponents over several training seeds.

## Boundaries

- Mobile Legends and League of Legends are genre references only. Names, characters, maps, art, sound and code are original or properly licensed.
- Each stage must be playable and measured before the next one starts. Hero count, map size and graphics never run ahead of the simulation.
- No databases, containers or distributed training unless a measured need appears.
