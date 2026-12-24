"""Plays matches one after another at real speed, as long as somebody watches."""

import asyncio
import json
import logging

from backend.live import LiveMatch
from backend.players import controller
from backend.protocol import Message, snapshot, welcome
from simulation import MatchConfig, Outcome
from simulation.config import DT, TICKS_PER_SECOND

MAX_BEHIND = 2 * TICKS_PER_SECOND  # messages a slow viewer may be late before it is dropped
CATCH_UP = 0.25  # seconds of delay that are made up for by playing faster; more is lost
PAUSE = 6.0  # seconds between two matches

log = logging.getLogger("nexus.arena")

type Viewer = asyncio.Queue[str | None]  # None: the viewer is dropped


class Arena:
    def __init__(
        self,
        blue: str,
        red: str,
        seed: int,
        speed: float = 1.0,
        config: MatchConfig | None = None,
    ) -> None:
        self.names, self.speed, self.config = (blue, red), speed, config
        self.controllers = [controller(name) for name in self.names]
        self._new_match(seed).tick()  # compile before anyone waits for it
        self.live = self._new_match(seed)
        self.viewers: set[Viewer] = set()
        self.watched = asyncio.Event()

    def join(self) -> Viewer:
        """Start watching. The first messages describe the match as it is now."""
        viewer: Viewer = asyncio.Queue()
        viewer.put_nowait(json.dumps(welcome(self.live)))
        viewer.put_nowait(json.dumps(snapshot(self.live)))
        self.viewers.add(viewer)
        self.watched.set()
        return viewer

    def leave(self, viewer: Viewer) -> None:
        self.viewers.discard(viewer)
        if not self.viewers:
            self.watched.clear()

    async def run(self) -> None:
        """Play forever. If a match breaks, viewers are disconnected instead of left waiting."""
        try:
            while True:
                await self._play()
                seed, match = self.live.seed, self.live.match
                log.info("seed %s: %s after %s ticks", seed, match.outcome.name, match.tick)
                await asyncio.sleep(PAUSE / self.speed)
                self.live = self._new_match(seed + 1)
                self._send(welcome(self.live))
        except Exception:
            log.exception("the match broke")
            for viewer in list(self.viewers):
                self._drop(viewer)

    def _new_match(self, seed: int) -> LiveMatch:
        return LiveMatch(self.names, self.controllers, seed, self.config)

    async def _play(self) -> None:
        clock = asyncio.get_running_loop().time
        due = clock()
        while self.live.match.outcome is Outcome.ONGOING:
            await self.watched.wait()
            self.live.tick()
            self._send(snapshot(self.live))
            due = max(due + DT / self.speed, clock() - CATCH_UP)
            await asyncio.sleep(max(due - clock(), 0.0))

    def _send(self, message: Message) -> None:
        text = json.dumps(message)
        for viewer in list(self.viewers):
            if viewer.qsize() < MAX_BEHIND:
                viewer.put_nowait(text)
            else:
                self._drop(viewer)

    def _drop(self, viewer: Viewer) -> None:
        viewer.put_nowait(None)
        self.leave(viewer)
