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

from simulation.abilities import growth, heal, is_friend, strike
from simulation.combat import Hits, Log
from simulation.contracts import Hero, Records


@njit(cache=True)
def ultimates_work(
    entities: Records, heroes: int, hits: Hits, log: Log, rules: np.void, tick: int
) -> None:
    for slot in range(heroes):
        me = entities[slot]
        left = me["ultimate_until"] - tick
        if me["ultimate_until"] == 0 or left < 0:
            continue
        x, y, more = me["ultimate_x"], me["ultimate_y"], growth(me, rules)
        pulse, known = rules["ultimate_pulse"], (entities, hits, log, rules, tick, slot)
        if me["hero"] == Hero.BASTION:
            if left == 0 and me["hp"] > 0.0:  # wherever a stun or a building has stopped it
                reach = me["radius"] + rules["avalanche_radius"]
                amount = rules["avalanche_damage"] + more
                strike(*known, me["x"], me["y"], reach, amount, rules["avalanche_stun"], 0)
        elif me["hero"] == Hero.WILLOW:
            radius, time = rules["wildbloom_radius"], rules["wildbloom_time"]
            if left == time:
                amount = rules["wildbloom_damage"] + more
                strike(*known, x, y, radius, amount, 0, rules["wildbloom_root"])
            elif left % pulse == 0:
                amount = (rules["wildbloom_amount"] + more) * pulse / time
                for other in range(len(entities)):
                    if is_friend(entities, slot, other, x, y, radius):
                        heal(entities, log, slot, other, amount)
        elif left < rules["lancefall_time"] and left % pulse == 0:
            amount = (rules["lancefall_damage"] + more) * pulse / rules["lancefall_time"]
            strike(*known, x, y, rules["lancefall_radius"], amount, 0, 0)
