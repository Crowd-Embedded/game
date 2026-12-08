import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from api.deps import get_manager
from game import messages
from game.attachment import ViewerRole, attach_messages, follow_sessions
from game.gamemanager import GameManager
from game.gamesession import GameSession
from game.gamestate import GameState
from game.messages import SessionSnapshot
from game.roster import NameTaken

router = APIRouter()


class JoinRequest(BaseModel):
    code: str
    name: str | None = None
    # A client_id from an earlier join resumes that seat (same colour and
    # name), so a dropped socket can come back without becoming a new Player.
    client_id: str | None = None


async def _send_player_attach(
    websocket: WebSocket,
    manager: GameManager,
    session: GameSession,
    client_id: str,
):
    if not session.has_player(client_id):
        return
    # The socket joins the session before the snapshot describes it, so the
    # init and every later broadcast agree on who is attached.
    session.attach_player(client_id, websocket)
    snapshot = SessionSnapshot.of(session, manager.ready_count(session))
    for message in attach_messages(snapshot, ViewerRole.PLAYER):
        await websocket.send_json(message)


async def _handle_player_message(
    websocket: WebSocket, manager: GameManager, client_id: str, raw: str
):
    try:
        message = json.loads(raw)
    except json.JSONDecodeError:
        return
    if message.get("type") != "action":
        return
    action = message.get("action")

    if action == "play_again":
        session = manager.mark_ready(client_id)
        if session is not None:
            await session.broadcast(
                messages.next_race_ready(
                    manager.ready_count(session), session.player_count
                )
            )
        return

    if action == "leave":
        session = manager.leave(client_id)
        if session is not None:
            await session.broadcast(
                messages.next_race_ready(
                    manager.ready_count(session), session.player_count
                )
            )
            await _send_left(websocket, "Thanks for playing")
        return

    session = manager.current_game
    if session is not None:
        await session.apply_action(client_id, action)


@router.post("/player/join")
async def join(req: JoinRequest, manager: GameManager = Depends(get_manager)):
    code = req.code.upper().strip()
    session = manager.current_game
    if session is None or code != manager.current_code:
        raise HTTPException(400, "Invalid or expired code")

    seat = manager.seat_for(req.client_id) if req.client_id else None
    in_session = seat is not None and session.has_player(seat.client_id)

    if not in_session:
        if session.state not in (GameState.WAITING, GameState.COUNTDOWN):
            raise HTTPException(400, "Game already in progress or ended")
        if session.full():
            raise HTTPException(400, "Game is full")
    if seat is None:
        try:
            seat = manager.open_seat(req.name)
        except NameTaken:
            raise HTTPException(409, "That name is already taken") from None
    elif req.name:
        try:
            manager.rename_seat(seat.client_id, req.name)
        except NameTaken:
            raise HTTPException(409, "That name is already taken") from None

    if not session.has_player(seat.client_id):
        await session.add_player(seat.client_id, name=seat.name, color=seat.color)

    return {
        "client_id": seat.client_id,
        "status": session.state.value,
        "time_remaining": session.remaining_countdown(),
        "name": seat.name,
        "color": seat.color,
    }


async def _send_left(websocket: WebSocket, message: str):
    try:
        await websocket.send_json(messages.left(message))
        await websocket.close(code=1000)
    except (WebSocketDisconnect, RuntimeError):
        pass


@router.websocket("/player/ws/{client_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    client_id: str,
    manager: GameManager = Depends(get_manager),
):
    """One Player socket that follows the Game Lifecycle across rotations.

    The socket is attached to whichever session currently holds this seat. When
    a race ends, the Player opts in for the next one; the same socket is then
    re-attached to the fresh session with the same colour instead of being
    closed and re-joined under a new client_id.
    """
    await websocket.accept()
    if manager.seat_for(client_id) is None:
        try:
            await websocket.send_json(messages.error("Invalid client_id"))
            await websocket.close(code=4000)
        except (WebSocketDisconnect, RuntimeError):
            pass
        return

    disconnected = asyncio.Event()

    async def receive_messages():
        try:
            while True:
                raw = await websocket.receive_text()
                await _handle_player_message(websocket, manager, client_id, raw)
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            disconnected.set()

    async def attach(session: GameSession):
        await _send_player_attach(websocket, manager, session, client_id)

    def detach(session: GameSession):
        session.detach_player(client_id, websocket)

    def released() -> bool:
        # The result window closed without an opt-in: the Game Lifecycle
        # released this seat.
        return manager.seat_for(client_id) is None

    async def on_released():
        await _send_left(websocket, "You sat out the next race")

    receive_task = asyncio.create_task(receive_messages())
    try:
        await follow_sessions(
            manager,
            disconnected,
            attach=attach,
            detach=detach,
            released=released,
            on_released=on_released,
        )
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        disconnected.set()
        if not receive_task.done():
            receive_task.cancel()
