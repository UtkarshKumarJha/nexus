"""The web server around an arena."""

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from backend.arena import Arena

TRY_AGAIN_LATER = 1013  # WebSocket close code


def create_app(arena: Arena) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        playing = asyncio.create_task(arena.run())
        yield
        playing.cancel()
        with suppress(asyncio.CancelledError):
            await playing

    app = FastAPI(title="NEXUS", lifespan=lifespan)

    @app.websocket("/match")
    async def watch(socket: WebSocket) -> None:
        await socket.accept()
        viewer = arena.join()

        async def listen() -> None:
            async for text in socket.iter_text():
                try:
                    message = json.loads(text)
                except ValueError:
                    message = None
                arena.receive(viewer, message)

        listening = asyncio.create_task(listen())
        listening.add_done_callback(lambda _: viewer.put_nowait(None))  # the client went away
        try:
            while (message := await viewer.get()) is not None:
                await socket.send_text(message)
            await socket.close(TRY_AGAIN_LATER)
        except (WebSocketDisconnect, RuntimeError):
            pass  # closing a socket that the client has closed already
        finally:
            listening.cancel()
            arena.leave(viewer)

    return app
