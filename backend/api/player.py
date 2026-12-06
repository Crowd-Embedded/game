import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from api.deps import get_manager
from game import messages
from game.gamemanager import GameManager
from game.gamesession import GameSession
from game.gamestate import GameState
from game.messages import SessionSnapshot, player_init
from game.roster import NameTaken

router = APIRouter()


class JoinRequest(BaseModel):
    code: str
    name: str | None = None
    # A client_id from an earlier join resumes that seat (same colour and
    # name), so a dropped socket can come back without becoming a new Player.
    client_id: str | None = None


async def _send_player_init(
    websocket: WebSocket, session: GameSession, client_id: str, ready_count: int = 0
):
    snapshot = SessionSnapshot.of(session, ready_count)
    for message in player_init(snapshot):
        await websocket.send_json(message)
    session.attach_player(client_id, websocket)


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

    receive_task = asyncio.create_task(receive_messages())
    session: GameSession | None = None
    try:
        while not disconnected.is_set():
            current = manager.current_game
            if current is not None and current is not session:
                if session is not None:
                    session.detach_player(client_id, websocket)
                session = current
                if session.has_player(client_id):
                    await _send_player_init(
                        websocket, session, client_id, manager.ready_count(session)
                    )

            if manager.seat_for(client_id) is None:
                # The result window closed without an opt-in: the Game Lifecycle
                # released this seat.
                await _send_left(websocket, "You sat out the next race")
                break

            rotation = asyncio.create_task(manager.wait_for_rotation())
            closed = asyncio.create_task(disconnected.wait())
            _, pending = await asyncio.wait(
                {rotation, closed}, return_when=asyncio.FIRST_COMPLETED
            )
            for task in pending:
                task.cancel()
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        disconnected.set()
        if session is not None:
            session.detach_player(client_id, websocket)
        if not receive_task.done():
            receive_task.cancel()
