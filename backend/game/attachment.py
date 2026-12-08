"""What a newly attached socket sees, and how it follows Game Session rotation.

A Player and a Spectator hold the same kind of WebSocket and follow the same Game
Lifecycle; only the role adapter differs. This module owns the phase-to-Game-Event
reducer and the one rotation/disconnect loop, so the two API endpoints stay thin.
"""

from __future__ import annotations

import asyncio
from enum import StrEnum
from typing import TYPE_CHECKING

from game.config import MAX_PLAYERS
from game.gamestate import GameState
from game.messages import (
    SessionSnapshot,
    countdown_started,
    game_ended,
    game_started,
    next_race_ready,
    player_joined,
    state,
    world,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from game.gamemanager import GameManager
    from game.gamesession import GameSession


class ViewerRole(StrEnum):
    PLAYER = "player"
    SPECTATOR = "spectator"


def attach_messages(snapshot: SessionSnapshot, role: ViewerRole) -> list[dict]:
    """The initial Game Events for a socket that just attached.

    Every socket learns the Game Code and phase first. A Spectator also learns who
    is on the Track; from there the phase decides the rest. Player and Spectator
    share this reducer so the documented order cannot drift between them.
    """
    messages = [state(snapshot.code, snapshot.state, snapshot.player_count)]
    if role is ViewerRole.SPECTATOR and snapshot.players:
        messages.append(
            player_joined(snapshot.player_count, list(snapshot.players), MAX_PLAYERS)
        )
    if snapshot.state is GameState.COUNTDOWN:
        messages.append(countdown_started(snapshot.countdown_remaining))
    elif snapshot.state is GameState.PLAYING:
        messages.append(_game_started(snapshot))
        messages.append(_world(snapshot))
    elif snapshot.state is GameState.ENDED:
        if snapshot.players:
            messages.append(_world(snapshot))
        messages.append(game_ended(snapshot.winner, snapshot.next_race_in))
        messages.append(next_race_ready(snapshot.ready_count, snapshot.player_count))
    return messages


def _game_started(snapshot: SessionSnapshot) -> dict:
    if snapshot.game_time_remaining is None:
        return game_started(
            obstacles=list(snapshot.obstacles), powerups=list(snapshot.powerups)
        )
    return game_started(
        snapshot.game_time_remaining,
        list(snapshot.obstacles),
        list(snapshot.powerups),
    )


def _world(snapshot: SessionSnapshot) -> dict:
    return world(
        list(snapshot.players), list(snapshot.obstacles), list(snapshot.powerups)
    )


async def follow_sessions(
    manager: GameManager,
    disconnected: asyncio.Event,
    *,
    attach: Callable[[GameSession], Awaitable[None]],
    detach: Callable[[GameSession], None],
    released: Callable[[], bool] | None = None,
    on_released: Callable[[], Awaitable[None]] | None = None,
) -> None:
    """Follow the current Game Session until the socket disconnects.

    The role adapters supply the participant specifics: `attach` binds the socket
    and sends its init (participant first, then snapshot), `detach` drops it from the
    old session, and an optional `released`/`on_released` pair lets a Player whose
    seat the Game Lifecycle dropped leave with a goodbye.
    """
    session: GameSession | None = None
    try:
        while not disconnected.is_set():
            # Make the waiter before reading the current Game Session: a rotation
            # between the read and the wait would otherwise be missed until the
            # next one.
            rotation: asyncio.Task | None = None
            closed: asyncio.Task | None = None
            try:
                rotation = asyncio.create_task(manager.wait_for_rotation())
                closed = asyncio.create_task(disconnected.wait())
                # Let the rotation waiter subscribe to the event that exists now;
                # a bare create_task would not run before the read below.
                await asyncio.sleep(0)
                if disconnected.is_set():
                    break  # the socket closed while the waiter subscribed
                current = manager.current_game
                if current is not None and current is not session:
                    if session is not None:
                        detach(session)
                    session = current
                    await attach(session)
                if released is not None and released():
                    if on_released is not None:
                        await on_released()
                    break
                await asyncio.wait(
                    {rotation, closed}, return_when=asyncio.FIRST_COMPLETED
                )
            finally:
                for task in (rotation, closed):
                    if task is not None and not task.done():
                        task.cancel()
    finally:
        if session is not None:
            detach(session)
