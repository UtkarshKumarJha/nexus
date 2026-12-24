"""Plays matches one after another at real speed, as long as somebody watches."""

import asyncio
import itertools
import json
import logging
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from backend.human import Human, OrderError
from backend.live import LiveMatch
from backend.players import controller
from backend.protocol import Message, Shown, snapshot, welcome
from simulation import MatchConfig, Outcome
from simulation.config import DT, TICKS_PER_SECOND
from simulation.replay import Player, load, save

MAX_BEHIND = 2 * TICKS_PER_SECOND  # messages a slow viewer may be late before it is dropped
CATCH_UP = 0.25  # seconds of delay that are made up for by playing faster; more is lost
PAUSE = 6.0  # seconds between two matches

log = logging.getLogger("nexus.arena")

type Viewer = asyncio.Queue[str | None]  # None: the viewer is dropped


class Arena:
    """`make` starts the match with a given number: 0 now, then 1, 2 and so on."""

    def __init__(
        self,
        make: Callable[[int], Shown],
        humans: dict[int, Human] | None = None,  # by team: seats that wait for a person
        speed: float = 1.0,
        save_to: Path | None = None,
    ) -> None:
        self.make, self.humans, self.speed, self.save_to = make, humans or {}, speed, save_to
        self.make(0).tick()  # compile before anyone waits for it
        self.live = self.make(0)
        self.viewers: set[Viewer] = set()
        self.seated: dict[int, Viewer] = {}
        self.ready = asyncio.Event()  # somebody watches, and every person is in their seat

    def join(self) -> Viewer:
        """Start watching. The first messages describe the match as it is now."""
        viewer: Viewer = asyncio.Queue()
        self.viewers.add(viewer)
        self._tell(viewer, welcome(self.live))
        self._tell(viewer, snapshot(self.live))
        self._tell(viewer, self._seats())
        self._check()
        return viewer

    def leave(self, viewer: Viewer) -> None:
        """Stop watching. A person who leaves their hero pauses the match."""
        self.viewers.discard(viewer)
        for team in [team for team, who in self.seated.items() if who is viewer]:
            del self.seated[team]
            self.humans[team].forget()
            self._send(self._seats())
        self._check()

    def receive(self, viewer: Viewer, message: object) -> None:
        """Act on a message from a client. What makes no sense is refused with a reason."""
        try:
            if not isinstance(message, dict):
                raise OrderError("a message must be a JSON object")
            if message.get("type") == "join":
                self._sit(viewer, message.get("team"))
            elif message.get("type") == "order":
                mine = [team for team, who in self.seated.items() if who is viewer]
                if not mine:
                    raise OrderError("take a seat first")
                self.humans[mine[0]].order(self.live.match, message)
            else:
                raise OrderError(f"unknown message: {message.get('type')!r}")
        except OrderError as problem:
            self._tell(viewer, {"type": "refused", "reason": str(problem)})

    def _sit(self, viewer: Viewer, team: object) -> None:
        if isinstance(team, bool) or not isinstance(team, int | float):
            raise OrderError("team must be 0 or 1")
        if team not in self.humans or team in self.seated or viewer in self.seated.values():
            raise OrderError("that seat is not free")
        self.seated[int(team)] = viewer
        self._tell(viewer, {"type": "seat", "team": int(team)})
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
                await asyncio.sleep(PAUSE / self.speed)
                for human in self.humans.values():
                    human.forget()
                self.live = self.make(number)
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
            players = "-vs-".join(name.replace("/", "_") for name in live.names)
            path = self.save_to / f"{datetime.now():%Y%m%d-%H%M%S}-{players}-{live.seed}.npz"
            save(live.recorder.replay(), path)
            log.info("saved %s", path)

    async def _play(self) -> None:
        clock = asyncio.get_running_loop().time
        due = clock()
        while self.live.match.outcome is Outcome.ONGOING:
            await self.ready.wait()
            self.live.tick()
            self._send(snapshot(self.live))
            due = max(due + DT / self.speed, clock() - CATCH_UP)
            await asyncio.sleep(max(due - clock(), 0.0))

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
    """An arena where these two play match after match, each with the next seed."""
    controllers = controller(blue), controller(red)
    humans = {team: who for team, who in enumerate(controllers) if isinstance(who, Human)}
    return Arena(
        lambda number: LiveMatch((blue, red), controllers, seed + number, config),
        humans,
        speed,
        save_to,
    )


def rerun(path: Path, speed: float = 1.0) -> Arena:
    """An arena that shows a recorded match again and again."""
    replay = load(path)
    return Arena(lambda number: Player(replay), speed=speed)
