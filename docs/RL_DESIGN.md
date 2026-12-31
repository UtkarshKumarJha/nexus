# Reinforcement learning design

Milestone 2 builds the environment described here, and Milestone 3 trains the first agent. Parts not built yet are marked with their version line, such as **[0.3]**.

## Decisions and time

An agent decides every 4 ticks, 5 times per second, and its command is held in between. A six-minute match is 1,800 decisions.

## What an agent sees

163 numbers in a duel, mostly between -1 and 1 and never beyond 7. Positions are multiplied by the team's side, so every agent sees itself attacking to the right and one network plays both teams. `environment/observation.py` names every number.

| Group | Contents | Count |
|---|---|---|
| Match | Time left, time to next wave, own base exposed, enemy base exposed | 4 |
| Self | Hp, mana, position (2), velocity (2), waits for attack, both abilities, the ultimate, the two heals and walking, alive, respawn left, in reach of an enemy tower or base, targeted by one, progress to the next level, gold, whether it can shop | 20 |
| Enemies | 8 rows of 7: present, hp, offset (2), gap, in attack reach, how many of the own attacks it can still take | 56 |
| Enemy hero | Velocity (2), its Lance in flight: present, offset (2), direction (2), and whether it is hidden | 8 |
| Allies | 7 rows of 5: the same without attack reach | 35 |
| Both heroes, 20 each | Time left until a recall is done, of an ultimate: time left, offset (2), which of the three heroes it is, level, how long it stays strengthened, held and cracked, its shield, and which of the eight items it owns | 40 |

Enemy rows are always hero, five nearest minions, tower, base. Ally rows are the same without the hero. In teams there is a row for every enemy hero and every teammate, so the count grows with the team: 223 numbers for 2v2. Missing or dead units are zeros with `present` = 0. Level and items are always known: they are on the scoreboard.

On the large map there are also rows for the two nearest creatures. That makes 321 numbers for 3v3 and 441 for 5v5.

Enemy cooldowns and gold are left out because a player would not see them. On the map with fog, rows of units out of sight are zeros.

## What an agent does

| Choice | Options |
|---|---|
| Move | Stay, or one of 8 directions (9) |
| Action | None, attack, first ability, second ability, ultimate, Renew, Wellspring, Recall, buy (9) |
| Target | One of the 8 enemy rows, or for buying one of the 8 items (8) |

That is 26 choices instead of 648 combinations. The action is chosen first. The target choice is then masked for that action, because Lance reaches further than an attack. Lance aims at the target's position; aiming ahead can be added if agents never learn to hit with it.

The abilities are those of the agent's hero. Lancefall and Avalanche go to the place of the target. Quake and Wildbloom need no target, Bulwark and Mend choose for themselves, and Slipstep goes in the walking direction. Masks remove only what cannot work: cooldown, mana, range, missing target. They never remove merely bad ideas. A choice that becomes ready within the 4 ticks an order is held is allowed.

**There is one exception.** While a hero recalls, the mask leaves only standing still. An agent that explores would otherwise walk away again within the 3 seconds almost every time, and never find out what a recall is good for. People and bots can still break it off.

**A new network rarely heals or recalls.** Its first preferences for Recall and the two heals are lowered (`SELDOM` in `training/lane.py`): Recall is allowed nearly always, so a random choice would send every beginner home before it has seen the enemy. Training can raise them freely.

## Rewards

Winning is worth +1, losing -1, a draw 0. Everything else is a small hint towards that.

Hints use *potential-based shaping* (Ng, Harada and Russell, 1999). Score a state by how far ahead you are, and reward only the change in that score:

    reward = gamma * score(next state) - score(state)      score(finished match) = 0

| Part of the score | Weight |
|---|---|
| Base hp, own minus enemy, as a fraction of a base in a duel | 0.30 |
| Tower hp, own minus enemy, as a fraction of a tower in a duel | 0.20 for each tower |
| Hero hp fraction, the hero's own minus the average enemy's | 0.05 |
| Deaths, the average enemy's minus the hero's own, each | 0.02 |
| Level with the progress to the next one, the hero's own minus the average enemy's | 0.02 |

Two properties make this resistant to exploitation. Going back and forth earns nothing, because gains are repaid on the way back. And all rewards of both teams add up to zero, so agents cannot cooperate to farm.

The result and the buildings count for the whole team, the last three hints for each hero alone. If a hero also got its teammates' hints, it could hardly tell what its own choices were worth.

Buildings have the hp of a duel once for each hero in a team, and the hints grow with it. The same damage to a building is therefore worth the same to a hero in every team. With fractions of the full hp instead, averaged over three towers, it was worth a ninth in a team of three, while losing own hp cost as much as ever. Beginners then learned to stay at home.

Each part is reported separately, so it can be tested and logged on its own. Ability use and damage per mana are **measured but not rewarded**: paying for casting teaches casting, not winning. The one exception are the `careful` rewards, which pay for what an ability achieved.

### The `careful` rewards

The best agent so far was trained with these, without the bold lines. Fixed prices in points; 50 points are worth as much as a win. `environment/rewards.py`

| What | Points | Enemy pays |
|---|---|---|
| Base destroyed, tower destroyed, for the whole team | 20, 10 | yes |
| All hp of a building in damage | 20 | no |
| Kill | 5 | yes |
| **In teams: a hand in a kill that took more than one.** For the killer, and for everyone who hurt the victim in the last 5 s | 2 | yes |
| **In teams: hurting a minion that dies,** for everyone but its killer | 0.3 | yes |
| **In teams: standing by.** An enemy hero kills a teammate within 8 units of a hero who hurt no enemy hero in the last 5 s | -1 | no |
| All hp of a hero in damage, by attacks and by every ability | 5 | yes |
| Minion killed | 1 | yes |
| Death by a tower or minion | -5 | no |
| All own hp in damage by towers and bases | -2.5 | no |
| All own hp healed at home, while below 40% | 2 | no |
| **Renew below 50% hp, below 30% hp** | 0.4, 0.8 | yes |
| **Renew that is wasted,** in part or almost whole | up to -0.4 | yes |
| **Wellspring for oneself below 50% hp, below 30% hp** | 0.12, 0.24 | yes |
| **Wellspring for a teammate: above 50% hp, below, below 30%** | 0.23, 0.45, 0.68 | yes |
| **Mend and Wildbloom:** the same prices per hp as Wellspring | | yes |
| **Holding a hero:** Quake, Avalanche, Snare, Wildbloom | 0.30, 0.40, 0.25, 0.25 | yes |
| **All own hp in damage absorbed by a Bulwark** | 4 | yes |
| Lance that hits a hero within 1.5 s after a Slipstep | 0.5 | no |
| 1000 gold spent on items, since 0.12.0 | 5 | no |

**Bold** lines about teams are only paid with `--together 1`. In [their trial](experiments/2026-12-27-teamwork.md) teams with them had no more assists and lost to teams without them, so they are off. The other bold lines came in 0.11.1. The first agent trained with them [heals when it is hurt](experiments/2026-12-26-whole-hero.md). How each could be cheated, and why it should not pay:

- **Being there without helping** used to pay 2 points for each kill nearby. Now only who hurt the victim is paid.
- **Staying away from teammates** would avoid the price for standing by. It is half of what a hand in a kill pays, and every report shows the time spent together.
- **Casting for the sake of it** earns nothing: only effects count. That is also why Lancefall has no line of its own. Its damage is paid like any damage, up to 2.7 points for a hero who stays in it.
- **Getting hurt in order to heal** costs more than healing brings: 5 points for a hero's full hp in damage, at most 4.5 for healing it. Damage by minions costs nothing, which leaves a gap, but Renew and Wellspring wait 30 and 45 seconds.
- **Both teams healing each other for ever** brings nothing, because one team's gain is the other's loss.
- **Buying** is paid so that gold is not forgotten. There is room for four items, about 1900 gold in all, so there is nothing to farm. Which items are good is for the matches to show.
- **Healing minions** is not paid. They pay by themselves when they take a tower.
- **Recall** has no line. What it is for, healing at home and coming back alive, is paid already.
- **At full health** the game refuses Renew, so there is nothing to punish. The penalty starts where part of the heal is wasted.

### Wise rewards

`--rewards wise` is `careful` with five ideas of the owner, in points like above. In the [trials](experiments/2026-12-28-wise-rewards.md) they passed narrowly for duels. For teams they failed twice with 500 updates and passed with 1000 (500, then `--start` with 500 more and no lessons). They are the recipe for both now. Teams of the old rewards have not been trained that long, so for teams it is not known how much of the gain comes from the ideas. The second time they beat the old teams clearly, 67.6%, but not the hunters.

| Idea | Price | How it could be cheated, and why it does not pay |
|---|---|---|
| **Minions at an own tower or base first** | -1.6 when one arrives, shared by the team, and up to +1.6 for hurting it there | Paying for these kills would teach agents to let waves come in and farm them. So hurting them only wins back what their arrival cost. It is due once and not every second, or losing quickly would be better than defending |
| **Weak heroes first** | Damage to a hero pays one and a half times below half of its hp, twice below 30% | Healing pays less than half of that, so nobody gains from being weak |
| **Dying outnumbered** | -3 for dying with more enemy heroes than own ones within 8 units | Only a death counts, not standing there |
| **Killing with numbers** | +1 for everyone with a hand in such a kill, on top of 2 for the kill together | Only who hurt the victim is paid |
| **Idle time** | +1 for the full hp of healing at home above 40%, +0.5 for all mana | A wave of minions pays 4, so it is worth it only when nothing else is to do |
| **No waste** | -0.5 for all mana that abilities use, -1 for an ultimate that reaches nobody, up to -0.4 for a Wellspring that nobody needs | A Lance costs 0.08 and pays 1.1 when it hits a hero |

Until 0.11.1 a hero was paid for damage that a Bulwark had absorbed, and Bastion got nothing for it.

The time limit is a rule of the game and the clock is visible, so a timeout is a real ending (`terminated`), not an interrupted episode (`truncated`).

## Training

- **Algorithm:** PPO with one shared network, two hidden layers of 256.
- **Implementation:** a small one of our own in PyTorch. We need masks that depend on the chosen action, plus opponents drawn from a pool, and both fight the design of ready-made libraries (D-010).
- **Start:** both networks begin with outputs close to zero, so an untrained agent has no favourite action and expects no reward. A critic with large first guesses taught many agents to hide.
- **Discount:** 0.995 for duels, which looks about 40 seconds ahead. 0.998 on the large map, where matches last longer: 100 seconds.
- **The price of a kill:** `--kill 2` pays 2 points for killing a hero instead of 5, and costs the victim as much. It made agents [clearly weaker](experiments/2026-12-27-win-on-time.md#sixth-round-cheaper-kills-under-new-rules), so 5 stays.
- **Wins on time:** `--on-time 0.5` makes a match that ends on time count half, for the winner and the loser. Without it, whoever is ahead has no reason to attack, because time wins as much as a destroyed base. Self-play uses it since 0.11.4: it won [every comparison](experiments/2026-12-27-win-on-time.md).
- **Mixed heroes:** `--mixed` draws the heroes of both teams by chance for every match. An agent for duels otherwise only ever knows Kestrel. `python -m training.balance --agent RUN` then tells how strong each hero is in its hands, and which items it buys.
- **Guests:** `--guests RUN RUN` lets the newest agents of other runs play in the seats of past versions. It is not part of the recipe: the first test [made agents weaker](experiments/2026-12-27-win-on-time.md#fifth-round-guests).
- **Exploring:** an agent draws every decision from its probabilities, so how much it explores is its own choice. `--explore` adds weight to staying curious at the start of a run and fades it out. Every update logs `explores_moves` and `explores_actions`: the share of decisions that were not the agent's favourite. The rest exploits what it knows.
- **Speed:** the full loop runs 12,000-15,000 decisions/s on the busy laptop, 70% of it in network updates. 10 million decisions take about 12 minutes.

| Stage | Opponent |
|---|---|
| M3 | Idle, then random, then scripted pusher |
| M4 | First the bots. Then itself, the pusher, and earlier versions of itself, drawn by how often they still win |
| M7 | The same for teams, with a critic that sees the whole team |

### Teams

All heroes share one network. The team wins or loses together, each hero answers for its own survival and growth, and what it does is decided from its own view only.

A hero's own view explains little of what happens to its team, which makes the critic's judgement noisy. During training the critic therefore gets the views of the whole team side by side, the own one first. This is multi-agent PPO with a central critic (MAPPO; Yu and others, 2022). The critic is not needed to play.

A team on the large map does not start from nothing. Beginners there mostly learned to stay away from everything, because meeting the enemy only ever cost something. So the pusher gives lessons: at every decision of the first 100 updates it says what it would do in the agent's place, and the agent is pulled towards that. The weight of the advice falls from full to none, and after that only the rewards count. This is called kickstarting (Schmitt and others, 2018). The trials are in [the experiment](experiments/2026-12-25-teams.md).

## Proving that something was learned

Training reward is never evidence. Each claim needs:

- **Fixed opponents:** idle, random, scripted pusher, and one scripted bot never used in training.
- **200 matches per opponent,** half on each side, on seeds not used in training.
- **At least 3 training runs** with different seeds, all reported.
- **A win rate with a 95% confidence interval,** with draws counted as not winning, and wins on time shown apart from destroyed bases.

One trap: the simulation has no randomness after the start. A policy that always picks its top action, against a scripted bot, will replay nearly the same match 200 times. Evaluation therefore samples from the policy, and reports how many distinct final states occurred.

Watched in every evaluation:

| Symptom | Metric |
|---|---|
| Idling | Share of decisions that do nothing |
| Endless kiting | Damage per minute to heroes against damage to structures |
| Kill farming | Kills after the enemy tower has fallen, and match length |
| Hiding | Draw rate, share of time in the fountain |
| Ability spam | Lance hit rate, casts per minute |
| Wasted heals | Share of Renews below half hp, share of recalls that worked |
| Everyone for themselves | Share of kills with a teammate close by, share of time together, Wardens defeated |

The held-out bot is the *hunter*, which chases the enemy hero instead of pushing. `training/run.py` refuses to train against it.

The *archer* is for watching: it hunts as well, but whoever shoots far keeps a distance, steps back while shooting, and dashes only to get away. It is a bot of its own because every agent so far was measured against the hunter. Training and evaluation do not use it yet.

Every run saves its config, seed, code version, checkpoints and evaluation results together.
