"""Plays matches one after another at real speed, as long as somebody watches."""

import asyncio
import itertools
import json
import logging
import math
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import numpy as np

from backend.human import Human, OrderError
from backend.live import LiveMatch
from backend.players import HUMAN, controller
from backend.protocol import Message, Shown, snapshot, stats, welcome
from simulation import EventKind, Kind, MatchConfig, Outcome
from simulation.config import DT, TICKS_PER_SECOND
from simulation.replay import Player, load, save
from training.telemetry import STATS, record

MAX_BEHIND = 2 * TICKS_PER_SECOND  # messages a slow viewer may be late before it is dropped
CATCH_UP = 0.25  # seconds of delay that are made up for by playing faster; more is lost
PAUSE = 9.0  # seconds between two matches, at high speed a third of it: enough to see a nexus
# burst for three seconds, and then to read the result
SPEEDS = (0.5, 1.0, 2.0, 3.0, 5.0, 10.0, 50.0, 100.0)  # what a spectator can choose
PICTURES = 30  # snapshots per second that are worth sending: the client moves units in between

log = logging.getLogger("nexus.arena")

type Viewer = asyncio.Queue[str | None]  # None: the viewer is dropped


class Arena:
    """`make` starts the match with a given number: 0 now, then 1, 2 and so on."""

    def __init__(
        self,
        make: Callable[[int], Shown],
        humans: dict[int, Human] | None = None,  # by hero: seats that wait for a person
        speed: float = 1.0,
        save_to: Path | None = None,
    ) -> None:
        self.make, self.humans, self.speed, self.save_to = make, humans or {}, speed, save_to
        self._start(0)
        self._tick()  # compile before anyone waits for it, also what only players need
        snapshot(self.live, team=0)
        self._start(0)
        self.viewers: set[Viewer] = set()
        self.seated: dict[int, Viewer] = {}
        self.ready = asyncio.Event()  # somebody watches, and every person is in their seat

    def join(self) -> Viewer:
        """Start watching. The first messages describe the match as it is now."""
        viewer: Viewer = asyncio.Queue()
        self.viewers.add(viewer)
        self._tell(viewer, welcome(self.live))
        self._tell(viewer, snapshot(self.live))
        self._tell(viewer, stats(self.counted))
        self._tell(viewer, self._seats())
        self._tell(viewer, self._pace())
        self._check()
        return viewer

    def leave(self, viewer: Viewer) -> None:
        """Stop watching. A person who leaves their hero pauses the match."""
        self.viewers.discard(viewer)
        for seat in [seat for seat, who in self.seated.items() if who is viewer]:
            del self.seated[seat]
            self.humans[seat].forget()
            self._send(self._seats())
        self._check()

    def receive(self, viewer: Viewer, message: object) -> None:
        """Act on a message from a client. What makes no sense is refused with a reason."""
        try:
            if not isinstance(message, dict):
                raise OrderError("a message must be a JSON object")
            if message.get("type") == "join":
                self._sit(viewer, message.get("seat"))
            elif message.get("type") == "order":
                mine = [seat for seat, who in self.seated.items() if who is viewer]
                if not mine:
                    raise OrderError("take a seat first")
                self.humans[mine[0]].order(self.live.match, message)
            elif message.get("type") == "speed":
                if self.humans:
                    raise OrderError("the speed is fixed while people play")
                if message.get("speed") not in SPEEDS:
                    raise OrderError(f"speed must be one of {SPEEDS}")
                self.change_speed(float(message["speed"]))
            else:
                raise OrderError(f"unknown message: {message.get('type')!r}")
        except OrderError as problem:
            self._tell(viewer, {"type": "refused", "reason": str(problem)})

    def change_speed(self, speed: float) -> None:
        """Play faster or slower from now on. Everyone who watches is told."""
        self.speed = speed
        self._send(self._pace())

    def _pace(self) -> Message:
        return {
            "type": "speed",
            "speed": self.speed,
            "choices": [] if self.humans else list(SPEEDS),
        }

    def _sit(self, viewer: Viewer, seat: object) -> None:
        if isinstance(seat, bool) or not isinstance(seat, int | float):
            raise OrderError("seat must be the number of a hero")
        if seat not in self.humans or seat in self.seated or viewer in self.seated.values():
            raise OrderError("that seat is not free")
        self.seated[int(seat)] = viewer
        self._tell(viewer, {"type": "seat", "seat": int(seat)})
        self._tell(viewer, snapshot(self.live, int(seat) % 2))
        self._send(self._seats())
        self._check()

    def _seats(self) -> Message:
        return {"type": "seats", "free": sorted(set(self.humans) - set(self.seated))}

    def _check(self) -> None:
        if self.viewers and len(self.seated) == len(self.humans):
            self.ready.set()
        else:
            self.ready.clear()

    async def run(self) -> None:
        """Play forever. If a match breaks, viewers are disconnected instead of left waiting."""
        try:
            for number in itertools.count(1):
                await self._play()
                self._finish()
                await asyncio.sleep(PAUSE / min(max(self.speed, 1.0), 3.0))
                for human in self.humans.values():
                    human.forget()
                self._start(number)
                self._send(welcome(self.live))
        except Exception:
            log.exception("the match broke")
            for viewer in list(self.viewers):
                self._drop(viewer)

    def _finish(self) -> None:
        live, match = self.live, self.live.match
        log.info("seed %s: %s after %s ticks", live.seed, match.outcome.name, match.tick)
        if self.save_to is not None and isinstance(live, LiveMatch):
            self.save_to.mkdir(parents=True, exist_ok=True)
            teams = "-vs-".join("+".join(live.names[team::2]) for team in (0, 1))
            path = self.save_to / f"{datetime.now():%Y%m%d-%H%M%S}-{teams}-{live.seed}.npz".replace(
                "/", "_"
            )
            save(live.recorder.replay(), path)
            log.info("saved %s", path)

    async def _play(self) -> None:
        clock = asyncio.get_running_loop().time
        due = clock()
        while self.live.match.outcome is Outcome.ONGOING:
            await self.ready.wait()
            self._tick()
            if self._worth_showing():
                self._show()
            due = max(due + DT / self.speed, clock() - CATCH_UP)
            await asyncio.sleep(max(due - clock(), 0.0))

    def _start(self, number: int) -> None:
        self.live = self.make(number)
        self.counted = np.zeros((len(self.live.names), len(STATS)))
        self.second = 0  # of the match, when the statistics were last sent

    def _tick(self) -> None:
        self.live.tick()
        match, events = self.live.match, self.live.match.events
        record(match.entities, self.live.commands, events, len(events), match.rules, self.counted)

    def _worth_showing(self) -> bool:
        """At high speed most ticks are not sent, but never one that ends a hero or a building."""
        match = self.live.match
        every = math.ceil(self.speed * TICKS_PER_SECOND / PICTURES)
        if match.tick % every == 0 or match.outcome is not Outcome.ONGOING:
            return True
        deaths = match.events["target"][match.events["kind"] == EventKind.DEATH]
        return bool(np.any(match.entities["kind"][deaths] != Kind.MINION))

    def _show(self) -> None:
        """Send everybody what they may see: players their team's view, spectators everything."""
        teams = {viewer: seat % 2 for seat, viewer in self.seated.items()}
        views: dict[int | None, Message] = {}
        second = self.live.match.tick // TICKS_PER_SECOND
        new_second, self.second = second != self.second, second
        for viewer in list(self.viewers):
            team = teams.get(viewer)
            if team not in views:
                views[team] = snapshot(self.live, team)
            self._tell(viewer, views[team])
            over = self.live.match.outcome is not Outcome.ONGOING
            if over or (team is None and new_second):
                self._tell(viewer, stats(self.counted))

    def _send(self, message: Message) -> None:
        for viewer in list(self.viewers):
            self._tell(viewer, message)

    def _tell(self, viewer: Viewer, message: Message) -> None:
        if viewer.qsize() < MAX_BEHIND:
            viewer.put_nowait(json.dumps(message))
        else:
            self._drop(viewer)

    def _drop(self, viewer: Viewer) -> None:
        if viewer in self.viewers:
            viewer.put_nowait(None)
            self.leave(viewer)


def contest(
    blue: str,
    red: str,
    seed: int,
    speed: float = 1.0,
    config: MatchConfig | None = None,
    save_to: Path | None = None,
) -> Arena:
    """An arena where these two teams play match after match, each with the next seed."""
    config = config or MatchConfig()
    names = lineup(blue, red, config.heroes_per_team)
    config = replace(config, heroes_per_team=len(names) // 2)
    shared = {name: controller(name) for name in set(names) - {HUMAN}}
    controllers = [Human() if name == HUMAN else shared[name] for name in names]
    humans = {seat: who for seat, who in enumerate(controllers) if isinstance(who, Human)}
    return Arena(
        lambda number: LiveMatch(names, controllers, seed + number, config),
        humans,
        speed,
        save_to,
    )


def lineup(blue: str, red: str, size: int = 1) -> tuple[str, ...]:
    """Who plays each hero, in the order of the match. A single name plays its whole team."""
    teams = blue.split(","), red.split(",")
    size = max(size, *map(len, teams))
    if any(len(team) not in (1, size) for team in teams):
        raise ValueError(f"name one player or {size} players for each team")
    return tuple(team[i % len(team)] for i in range(size) for team in teams)


def rerun(path: Path, speed: float = 1.0) -> Arena:
    """An arena that shows a recorded match again and again."""
    replay = load(path)
    return Arena(lambda number: Player(replay), speed=speed)
