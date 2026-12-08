import asyncio
import uuid

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect

from api.deps import get_manager
from game.attachment import ViewerRole, attach_messages, follow_sessions
from game.gamemanager import GameManager
from game.gamesession import GameSession
from game.messages import SessionSnapshot

router = APIRouter()


@router.post("/spectator/join")
async def spectator_join(manager: GameManager = Depends(get_manager)):
    if manager.current_game is None:
        raise HTTPException(400, "No game active")
    # The id is bound to a session when the WebSocket attaches, so a socket that
    # never connects never leaves a ghost spectator behind.
    return {"spectator_id": str(uuid.uuid4())}


async def _send_init(
    websocket: WebSocket,
    manager: GameManager,
    session: GameSession,
    spectator_id: str,
):
    # A spectator follows sessions, so it may arrive before this session knows it.
    session.attach_spectator(spectator_id, websocket)
    snapshot = SessionSnapshot.of(session, manager.ready_count(session))
    for message in attach_messages(snapshot, ViewerRole.SPECTATOR):
        await websocket.send_json(message)


async def _watch_disconnect(websocket: WebSocket, disconnected: asyncio.Event):
    """Single receive loop: never cancelled, so the ASGI channel stays sane."""
    try:
        while True:
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                break
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        disconnected.set()


@router.websocket("/spectator/ws/{spectator_id}")
async def spectator_endpoint(
    websocket: WebSocket,
    spectator_id: str,
    manager: GameManager = Depends(get_manager),
):
    """One long-lived socket that follows the game across session rotations."""
    await websocket.accept()

    async def attach(session: GameSession):
        await _send_init(websocket, manager, session, spectator_id)

    def detach(session: GameSession):
        session.detach_spectator(spectator_id)

    disconnected = asyncio.Event()
    receive_task = asyncio.create_task(_watch_disconnect(websocket, disconnected))
    try:
        await follow_sessions(manager, disconnected, attach=attach, detach=detach)
    except WebSocketDisconnect:
        pass
    finally:
        disconnected.set()
        if not receive_task.done():
            receive_task.cancel()
