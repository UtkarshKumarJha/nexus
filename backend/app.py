"""The web server around an arena."""

import asyncio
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
        try:
            while (message := await viewer.get()) is not None:
                await socket.send_text(message)
            await socket.close(TRY_AGAIN_LATER)
        except WebSocketDisconnect:
            pass
        finally:
            arena.leave(viewer)

    return app
