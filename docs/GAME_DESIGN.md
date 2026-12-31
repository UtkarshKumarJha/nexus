# Game design

Starting values, not balanced ones. [`simulation/config.py`](../simulation/config.py) is the source of truth for anything already built; tables marked **[M1]** move there when they are implemented.

## The 1v1 lane

A 66 x 16 lane along the x axis. Distances from the centre are the same for both teams.

| Thing | Distance from centre | HP | Radius | Damage | Range | Attack every |
|---|---|---|---|---|---|---|
| Tower | 15 | 1000 | 1.0 | 120 | 8.5 | 1 s |
| Hero start | 29.5, behind the base, moved up to 1 in x and y by the seed | 600 (300 mana) | 0.5 | 50 | 5.0 | 1 s |
| Base | 25 | 1500 | 1.5 | 120 | 8.5 | 2 s |

Heroes walk 3.5 units/s, so they meet in the middle after about 9 seconds. A tower reaches a hero whose centre is within 10 units, which leaves 10 units of neutral ground between the towers. A base shoots as well since 0.9.5, half as often. Both reach further than every hero, so whoever attacks one without minions in front is shot. Items may change that later: a hero with enough range could then hurt a tower from safety. Ranges are measured between the edges of bodies.

**The river** winds through the middle, 3.4 wide, and stops heroes, also while they dash. They cross it on the lane, which is 8 wide there. Whoever walks against the bank is led along it to the bridge: the part of each step that the bank stops is walked along it instead. Shots fly over it. Minions wade through: they keep to the lane anyway, and would be stuck when somebody lures them away from it. Both sides see exactly the same river.

**Winning:** destroy the enemy base. It is a draw if both bases fall on the same tick. After 8 minutes, the team whose tower and base have more hp left in total wins, but [the siege](#the-siege) seldom lets it come to that.

**Built so far:** walking, basic attacks, both abilities, minion waves, death and respawn, the fountain, mana, winning and draws. Bodies are solid, towers shoot, and a base shoots too and is safe while its tower stands. All rules of the 1v1 lane are in place.

**Teams:** `heroes_per_team` sets their size. Teammates start side by side, two body widths apart. Towers and bases have the hp of a duel for each hero in the team, so 3000 and 4500 for three. A kill belongs to the first hero who hit in that tick, and experience is shared by everyone near.

## The three-lane map

An 86 x 44 map for teams, `three_lanes()` in the config. Everything not named here is as in the 1v1 lane.

| Thing | Where |
|---|---|
| Lanes | One through the middle, one 14 to each side. The outer two bend back to the bases behind their towers |
| Towers | One per team in each lane, 20 from the centre |
| Bases and hero starts | 35 and 39.5 from the centre |
| Waves | 4 minions per team in every lane, every 30 s |

A base is protected until **one** of its towers has fallen. After 12 minutes, the healthier buildings win, all towers and the base together. The siege begins after 4 minutes.

### Jungle

Creatures live halfway between the lanes, the Wardens in the river, and belong to nobody. They leave everyone alone until they are hurt. Then they go for the nearest hero who hurt them, until it dies or they are 6 units from home. Left alone, they recover quickly.

| Creature | Number | HP | Damage | Speed | Experience | Returns after |
|---|---|---|---|---|---|---|
| Camp | 4, two on each side | 700 | 35 per second | 3.0 | 80 | 60 s |
| Warden | 2, in the middle, from 120 s on | 2500 | 90 per second | 3.0 | 200 | 120 s |

The team that defeats a Warden deals 25% more damage for 60 seconds, dead heroes included once they return. Against one hero a Warden wins, so it takes a team.

### Fog of war

A team sees everything within 12 units of its living heroes and buildings and within 9 of its minions, and always sees all buildings. Teammates share their sight. Fog hides information and nothing else: every attack and ability reaches less far than its owner sees.

![What a blue player sees in fog](images/fog.webp)

### Shape

A lane bends instead of using walls, so there is nothing to walk around except buildings. Pathfinding is not needed.

![Five against five on the three-lane map](images/three-lanes.webp)

## The siege

Until 0.11.33 nearly every match between good players ended with the clock: both waves met in the middle and wiped each other out, and nobody had to take a risk. Three things push towards an end now:

- **Waves grow.** Every wave has 8% more hp and damage than the first one, on top of the waves before.
- **A champion leads the wave** in a lane where the enemy's tower has fallen: one of the three in front, with three times the hp and damage.
- **The siege.** From 3:00 on, towers and bases take 25% more damage, and 25% more again with every wave. On the large map it is 35%, from 4:00 on.

How often a base falls when bots play each other, 20 to 60 matches each:

| Match | Without siege, base fell | With siege, base fell | Length in the middle, 10% to 90% of matches |
|---|---|---|---|
| 1v1, pusher against pusher | 75% | 88% to 92% | 5.5 to 5.9 min, 4.3 to 8.0 |
| 2v2, hunters | 70% | 95% | 5.5 to 5.9 min, 4.0 to 7.4 |
| 3v3, hunters | 45% | 95% | 7.8 min, 6.5 to 10.9 |
| 5v5, hunters | 10% | 90% | 9.7 min, 7.4 to 11.9 |

The lane was measured with 15% and 30% and got the value in between.

## Gold and items

Everybody starts with 300 gold and gets 2 more every second. The rest comes from kills:

| Gold for | | |
|---|---|---|
| Minion, close by or from afar | 20, 25 | Only for a hero who strikes the last blow |
| Creature of a camp | 60 | the same |
| Hero | 150 | the same |
| Tower, Warden | 150, 100 | For every hero of the team, wherever it is |

A teammate within 10 units of the victim gets 40% of that on top. Items are bought at home, or while waiting to come back to life. There is room for four of the eight, one of each, and they stay until the end:

| Item | Gold | Effect |
|---|---|---|
| Courier Boots | 300 | Walks 0.6 units/s faster |
| Farsight | 450 | Attacks reach 25% further. Towers still reach further than anybody |
| Bloodroot | 450 | 150 hp, and heals by 10% of the damage it does to units |
| Breaker | 450 | Attacks do 60% more damage to towers and bases |
| Windsteel | 500 | 26 attack damage |
| Quickstring | 500 | Attacks follow each other 25% faster |
| Highgate Plate | 500 | Takes 18% less damage |
| Nexus Splinter | 500 | Abilities are 25% stronger and ready 20% sooner |

Bots always buy the same four, in the same order. There is no selling yet.

## Combat

- **Fracture:** whoever is hit by an ability of an enemy hero is cracked for 3 s. The next attack of any hero of that team on it does 40 more damage, and 5 more for each level, and closes the crack. An attack right after an ability pays, and most of all one after a teammate's.
- **Basic attack:** hits instantly, then the hero stands still for 0.25 s. Without that cost, running while shooting would beat everything else.
- **Targets of towers and bases:** the nearest minion, or a hero if there is none, until the target dies or leaves. A tower switches at once to a hero in its reach who hurts its own hero.
- **Protected base:** takes no damage while its tower stands.
- **Death:** respawn at the start point, one unit beside the middle, after 20 s, and 2 s more for every level after the first. It was 8 s until 0.11.25: dying was the quickest way home.
- **Fountain:** behind the base, within 3 units of the start point, a hero recovers 30% of maximum hp and mana per second. Retreating has to be worth something. At 10%, until 0.11.25, a hurt hero stood there longer than it would have been dead.
- **Mana:** 4 per second everywhere.

### Heroes

Both teams always get the same heroes, so results measure skill and not match-ups. [The story](STORY.md) says who they are, and why they stand on both sides. A duel on the lane is Kestrel against Kestrel. In 2v2 each has a Bastion, in 3v3 a Willow as well.

| Hero | Role | HP | Mana | Speed | Damage | Range |
|---|---|---|---|---|---|---|
| Kestrel | Fragile ranged skirmisher | 600 | 300 | 3.5 | 50 | 5.0 |
| Bastion | Sturdy protector, fights up close | 850 | 250 | 3.4 | 72 | 1.3 |
| Willow | Supporter who heals and holds | 620 | 350 | 3.5 | 50 | 5.5 |

![Two Bastions under their Bulwarks, and what their Quakes do to the ground](images/team-fight.webp)

Every hero has two abilities and an ultimate of its own, which it learns at level 3. Three more are the same for all of them:

| For everybody | Effect | Mana | Cooldown |
|---|---|---|---|
| Renew | Heals the hero by 25% of its maximum hp. Refused at full health | 60 | 30 s |
| Wellspring | Heals every hero and minion of the team within 5 units by 15% of its own maximum hp. Refused if nobody there is hurt | 80 | 45 s |
| Recall | Whoever stands still for 3 s is at home. Walking, acting or any damage ends it, also a hit that a Bulwark absorbs | 0 | none |

![Three ultimates above; Renew, Wellspring and Recall below](images/abilities.webp)

### Kestrel

| Ability | Effect | Mana | Cooldown |
|---|---|---|---|
| Lance | Projectile in the aimed direction: 14 units/s, 8 range, 0.3 radius. Deals 130 to the first enemy hero or minion on its path. Ignores buildings | 50 | 6 s |
| Slipstep | Dash 3.5 units in the aimed direction over 0.2 s, even during the pause after an attack. Lance is ready again, at once or as soon as the last one has landed | 40 | 5 s |
| **Lancefall** (ultimate) | Lances rain for 2 s on a circle of 2.5 units, up to 8 units away: 80 damage every half second to all enemies in it, 320 for whoever stays. Ignores buildings | 100 | 40 s |

Lance rewards aim and a clear line; Slipstep rewards timing, and gives a second Lance for 90 mana in all. Together they give an agent something to learn beyond standing and trading hits.

### Bastion

| Ability | Effect | Mana | Cooldown |
|---|---|---|---|
| Quake | 90 damage to every enemy within 3 units, who can do nothing for 0.75 s. Ignores buildings | 60 | 8 s |
| Bulwark | Absorbs 180 damage for up to 3 s, and 60% of that for every teammate within 4 units | 50 | 12 s |
| **Avalanche** (ultimate) | Leaps up to 7 units and lands after 0.6 s: 180 damage to every enemy within 3 units, who can do nothing for 1 s. Ignores buildings | 100 | 45 s |

### Willow

| Ability | Effect | Mana | Cooldown |
|---|---|---|---|
| Snare | Projectile: 12 units/s, 8 range, 0.35 radius. 85 damage, and the target can neither walk nor dash for 1.25 s. It can still fight | 50 | 8 s |
| Mend | Heals 130 hp of the hero with the smallest share of hp left within 7 units, itself included | 70 | 8 s |
| **Wildbloom** (ultimate) | A garden of 4 units around her for 4 s. As it opens, enemies in it take 80 damage and are held for 1.25 s. Then it heals her team in it every half second, 320 hp in all | 120 | 45 s |

### Passive abilities

| Hero | Passive |
|---|---|
| Kestrel | Keen Eye: basic attacks do 25% more damage to targets below 40% hp |
| Bastion | Old Stone: takes 25% less damage while below 40% hp |
| Willow | Grove's Breath: heroes of its team within 6 units recover 1% of their hp per second |

### Levels

Heroes start at level 1 and can reach 10. When an enemy dies within 10 units, living heroes nearby share its bounty, whoever landed the last hit.

| Bounty | |
|---|---|
| Melee minion | 30 |
| Ranged minion | 40 |
| Hero | 100 |

The first level costs 75, the next 150, then 225, and so on. Each level adds 50 hp, 5 attack damage, and 12 to the damage or healing of abilities, spread over all pulses of an ultimate. Renew and Wellspring grow with maximum hp instead. **From level 6 on an ultimate is at its full strength:** 25% more damage or healing, and ready after three quarters of the time. A hero who dies misses the experience of the wave, comes back later, and hands the enemy a bounty.

### Bodies

Units push each other apart, each giving way by half. Buildings are solid until destroyed. A dash passes through units but not through buildings.

### Minions

A wave of 4 per team every 30 s, starting at 0 s: three melee and one ranged. The three march side by side, 1.1 apart, and the ranged one 1.6 behind the middle one. To pass a tower or its ruin, everybody steps 1.6 further to the side, half of them to each, and the row closes again after it. They attack the nearest enemy unit within 6 units.

| Minion | HP | Speed | Damage | Range | Attack every |
|---|---|---|---|---|---|
| Melee | 300 | 3.0 | 12 | 0.4 | 1 s |
| Ranged | 200 | 3.0 | 20 | 4.0 | 1 s |

Each team has 12 minion slots, three full waves. Minions that do not fit are not spawned.

### Are the heroes equally strong?

Measured with bots since 0.12.1, with `uv run python -m training.balance`. Both teams get heroes by chance, and every bot buys four items by chance. A table reads: the hero in the row wins so many of its duels against the one in the column. 4000 duels, about 3 points of error each:

| | Kestrel | Bastion | Willow |
|---|---|---|---|
| **Kestrel** | | 49% | 55% |
| **Bastion** | 51% | | 46% |
| **Willow** | 45% | 54% | |

Before, with the numbers of 0.12.0, Kestrel won 89% against Willow and 59% against Bastion. Kestrel now hits for 50 instead of 55. Bastion hits for 72 instead of 62. Willow has 620 hp instead of 520, 50 damage instead of 42, and a stronger Snare.

**In teams of three on the large map, Bastion is still too weak in the hands of bots:** a team with one more Bastion than average wins 14 points less (Kestrel +6, Willow +8; 1500 matches, error 1.3). More hp or damage hardly changed that. It dies least, but bots do not stand in front of each other, and since 0.12.1 its Bulwark covers teammates close by, which bots do not plan for. Whether agents can use it is for the [training](experiments/2026-12-31-whole-match.md) to show, and Bastion is not changed again before that.

**No item is one that everybody must buy.** Instead of an average item, the best one adds 6 points for a hero (Boots for Bastion, Windsteel for Willow) and the worst takes 5. The error is 3.3 points.

### Does it fit in five minutes?

Measured over 40 matches per row, a scripted pusher against a bot that does nothing and one that acts at random:

| Tower and base hp | Unopposed win, median | Wins against random |
|---|---|---|
| 1500 and 2000 (first guess) | 214 s | 36 of 40 |
| 1200 and 1500 | 206 s | 40 of 40 |
| **1000 and 1500 (chosen)** | **179 s** | **40 of 40** |
| 800 and 1000 | 137 s | 40 of 40 |

Since 0.11.0 a hero can keep its minions alive with Wellspring, and matches are shorter: over 20 matches, a Kestrel pusher needs 121 s against a bot that does nothing (176 s before) and 145 s against a random one (178 s before). Buildings keep their hp until trained agents show that this is too fast.

The first guess expected 550 tower damage per wave. A wave really gives about 340, because the tower kills it sooner and the hero has to walk up first.

### Buildings and team size

At first, buildings had the same hp for every team size. A trained team of three then ran down one lane together and won in 40 to 90 seconds. Three heroes a side, 20 matches per result:

| Building hp | Rushing team against pushers | Rushing team against itself | Pushers against idle |
|---|---|---|---|
| As in a duel | 1.2 min | 0.6 min | 2.2 min |
| Twice that | 3.4 min | 2.8 min | 3.4 min |
| **Three times, once for each hero (chosen)** | **4.8 min** | **4.0 min** | **5.2 min** |

## Later

| Milestone | Adds |
|---|---|
| M7 | 2v2, then three lanes, jungle camps, objectives, buffs, fog of war, more heroes, then 5v5 |

## Open design questions

1. **Progression.** Answered in 0.12.0 with items and full ultimates. No item is so good that everybody should always buy it (0.12.1).
2. **Stalling.** Answered in 0.3.4: agents trained against the pusher learned to draw every match, so time now decides on building hp (D-012). Then agents learned to take a small lead and win on time, so 0.12.0 added the siege (D-028).
