from __future__ import annotations

import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

from game.config import CAMERA_DISTANCE, FINISH_X, LANES, MAX_PLAYERS, TRACK_LENGTH
from game.gamestate import GameState

if TYPE_CHECKING:
    from game.gamesession import GameSession


def player_joined(
    player_count: int, players: list[dict] | None = None, max_players: int | None = None
) -> dict:
    msg = {"type": "player_joined", "player_count": player_count}
    if players is not None:
        msg["players"] = players
    if max_players is not None:
        msg["max_players"] = max_players
    return msg


def countdown_started(time_remaining: int) -> dict:
    return {"type": "countdown_started", "time_remaining": time_remaining}


def game_started(
    time_remaining: int | None = None,
    obstacles: list[dict] | None = None,
    powerups: list[dict] | None = None,
) -> dict:
    msg = {"type": "game_started"}
    if time_remaining is not None:
        msg["time_remaining"] = time_remaining
    if obstacles is not None:
        msg["obstacles"] = obstacles
    if powerups is not None:
        msg["powerups"] = powerups
    return msg


def player_eliminated(player_id: str, name: str) -> dict:
    return {"type": "player_eliminated", "player_id": player_id, "name": name}


def game_ended(winner: dict | None = None, next_race_in: int | None = None) -> dict:
    msg = {"type": "game_ended"}
    if winner is not None:
        msg["winner"] = winner
    if next_race_in is not None:
        msg["next_race_in"] = next_race_in
    return msg


def next_race_ready(ready_count: int, player_count: int) -> dict:
    return {
        "type": "next_race_ready",
        "ready_count": ready_count,
        "player_count": player_count,
    }


def left(message: str | None = None) -> dict:
    msg = {"type": "left"}
    if message is not None:
        msg["message"] = message
    return msg


def error(message: str) -> dict:
    return {"type": "error", "message": message}


def world(
    players: list[dict],
    obstacles: list[dict] | None = None,
    powerups: list[dict] | None = None,
) -> dict:
    msg = {
        "type": "world",
        "track_length": TRACK_LENGTH,
        "finish_x": FINISH_X,
        "catch_up_distance": CAMERA_DISTANCE,
        "lanes": LANES,
        "players": players,
        "t": time.time(),
    }
    if obstacles is not None:
        msg["obstacles"] = obstacles
    if powerups is not None:
        msg["powerups"] = powerups
    return msg


def state(code: str, game_state: GameState, player_count: int) -> dict:
    return {
        "type": "state",
        "code": code,
        "state": game_state.value,
        "player_count": player_count,
        "max_players": MAX_PLAYERS,
    }


@dataclass(frozen=True)
class SessionSnapshot:
    code: str
    state: GameState
    player_count: int
    countdown_remaining: int
    players: tuple[dict, ...]
    obstacles: tuple = ()
    powerups: tuple = ()
    game_time_remaining: int | None = None
    winner: dict | None = None
    next_race_in: int | None = None
    ready_count: int = 0

    @classmethod
    def of(cls, session: GameSession, ready_count: int = 0) -> SessionSnapshot:
        return cls(
            code=session.code,
            state=session.state,
            player_count=session.player_count,
            countdown_remaining=session.remaining_countdown(),
            players=tuple(session.players_state()),
            obstacles=tuple(session.obstacles),
            powerups=tuple(session.powerups),
            game_time_remaining=session.remaining_game_time(),
            winner=session.winner,
            next_race_in=session.next_race_in,
            ready_count=ready_count,
        )


def player_init(snapshot: SessionSnapshot) -> list[dict]:
    # Always tell a Player which Game Session they landed in. A socket that is
    # carried across a rotation needs the new Game Code and phase without
    # re-joining; the rest of the init follows from that state.
    msgs = [state(snapshot.code, snapshot.state, snapshot.player_count)]
    if snapshot.state == GameState.COUNTDOWN:
        msgs.append(countdown_started(snapshot.countdown_remaining))
        return msgs
    if snapshot.state == GameState.PLAYING:
        if snapshot.game_time_remaining is not None:
            msgs.append(
                game_started(
                    snapshot.game_time_remaining,
                    list(snapshot.obstacles),
                    list(snapshot.powerups),
                )
            )
        else:
            msgs.append(
                game_started(
                    obstacles=list(snapshot.obstacles), powerups=list(snapshot.powerups)
                )
            )
        msgs.append(
            world(
                list(snapshot.players),
                list(snapshot.obstacles),
                list(snapshot.powerups),
            )
        )
        return msgs
    if snapshot.state == GameState.ENDED:
        # A socket that returns during the result window still gets the result
        # and the chance to opt in for the next race.
        if snapshot.players:
            msgs.append(
                world(
                    list(snapshot.players),
                    list(snapshot.obstacles),
                    list(snapshot.powerups),
                )
            )
        msgs.append(game_ended(snapshot.winner, snapshot.next_race_in))
        msgs.append(next_race_ready(snapshot.ready_count, snapshot.player_count))
        return msgs
    return msgs


def spectator_init(snapshot: SessionSnapshot) -> list[dict]:
    messages = [state(snapshot.code, snapshot.state, snapshot.player_count)]
    if snapshot.players:
        # A spectator who joins mid-waiting (or is re-attached after rotation)
        # should see the Players already standing at the start line.
        messages.append(
            player_joined(snapshot.player_count, list(snapshot.players), MAX_PLAYERS)
        )
    if snapshot.state == GameState.COUNTDOWN:
        messages.append(countdown_started(snapshot.countdown_remaining))
    if snapshot.state == GameState.PLAYING:
        if snapshot.game_time_remaining is not None:
            messages.append(
                game_started(
                    snapshot.game_time_remaining,
                    list(snapshot.obstacles),
                    list(snapshot.powerups),
                )
            )
        else:
            messages.append(
                game_started(
                    obstacles=list(snapshot.obstacles), powerups=list(snapshot.powerups)
                )
            )
        messages.append(
            world(
                list(snapshot.players),
                list(snapshot.obstacles),
                list(snapshot.powerups),
            )
        )
    if snapshot.state == GameState.ENDED:
        # A spectator arriving during the result window should still see the finish.
        if snapshot.players:
            messages.append(
                world(
                    list(snapshot.players),
                    list(snapshot.obstacles),
                    list(snapshot.powerups),
                )
            )
        messages.append(game_ended(snapshot.winner, snapshot.next_race_in))
        messages.append(next_race_ready(snapshot.ready_count, snapshot.player_count))
    return messages
