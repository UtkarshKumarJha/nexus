"""What an ultimate does after it was cast. Each hero can have one at work at a time.

| Hero | Ultimate |
|---|---|
| Kestrel | Lancefall: lances rain on a place. Every half second they hurt all enemies in it |
| Bastion | Avalanche: a leap, and a blow where it ends, which hurts and stuns all enemies |
| Willow | Wildbloom: a garden that roots enemies as it opens, then heals its team in pulses |

A place stays where it is, also when its hero walks away or dies.
"""

import numpy as np
from numba import njit

from simulation.abilities import heal, is_friend, strike, ultimate_strength
from simulation.combat import Hits
from simulation.contracts import Action, Hero, Records
from simulation.events import Log


@njit(cache=True)
def ultimates_work(
    entities: Records, heroes: int, hits: Hits, log: Log, rules: np.void, tick: int
) -> None:
    for slot in range(heroes):
        me = entities[slot]
        left = me["ultimate_until"] - tick
        if me["ultimate_until"] == 0 or left < 0:
            continue
        x, y = me["ultimate_x"], me["ultimate_y"]
        pulse, known = rules["ultimate_pulse"], (entities, hits, log, rules, tick, slot)
        if me["hero"] == Hero.BASTION:
            if left == 0 and me["hp"] > 0.0:  # wherever a stun or a building has stopped it
                reach = me["radius"] + rules["avalanche_radius"]
                amount = ultimate_strength(me, rules["avalanche_damage"], rules)
                stun = rules["avalanche_stun"]
                strike(*known, me["x"], me["y"], reach, amount, stun, 0, Action.ULTIMATE)
        elif me["hero"] == Hero.WILLOW:
            radius, time = rules["wildbloom_radius"], rules["wildbloom_time"]
            if left == time:
                amount = ultimate_strength(me, rules["wildbloom_damage"], rules)
                root = rules["wildbloom_root"]
                strike(*known, x, y, radius, amount, 0, root, Action.ULTIMATE)
            elif left % pulse == 0:
                amount = ultimate_strength(me, rules["wildbloom_amount"], rules) * pulse / time
                for other in range(len(entities)):
                    if is_friend(entities, slot, other, x, y, radius):
                        heal(entities, log, slot, other, amount)
        elif left < rules["lancefall_time"] and left % pulse == 0:
            whole = ultimate_strength(me, rules["lancefall_damage"], rules)
            amount = whole * pulse / rules["lancefall_time"]
            strike(*known, x, y, rules["lancefall_radius"], amount, 0, 0, Action.ULTIMATE)
