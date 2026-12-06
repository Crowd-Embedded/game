import asyncio
import contextlib
import json
import os
import random
import sys
import time

import httpx
import websockets

BASE_URL = os.environ.get("BACKEND_URL", "http://localhost:8000/api/v1")
WS_BASE_URL = BASE_URL.replace("http://", "ws://").replace("https://", "wss://")
PLAYER_NAME = os.environ.get("PLAYER_NAME") or None
# Optional: resume a seat after a restart, keeping its colour and name.
PLAYER_ID = os.environ.get("PLAYER_ID") or None
# Without PLAYER_NAME a bot picks one of these, so a room full of bots reads as a
# roster instead of SwiftFox/BrightWolf. The server refuses a name another seat
# holds, so a clash just moves the bot on to the next name.
BOT_NAMES = ("Bolt", "Dash", "Zip", "Nudge", "Flash", "Zoom")
ACTION_INTERVAL_SECONDS = float(os.environ.get("ACTION_INTERVAL_SECONDS", "0.10"))
JUMP_OPTIONS = (0.10, 0.20, 0.30)
CURRENT_JUMP_CHANCE = 0.10
HAS_BOOST = False
CURRENT_RANK = 0
LOOP = os.environ.get("PLAYER_LOOP", "true").lower() in ("1", "true", "yes")
# Lane awareness: the newest world snapshot is what makes a bot dodge instead of
# walking into Walls. A Wall always forces a Lane Change, a Crate only sometimes.
SNAPSHOT: dict = {}
LANE_SCAN_AHEAD = 220.0  # world px of Track read ahead when deciding
LANE_CLEARANCE = 30.0  # never step this close to another racer
CRATE_DODGE_CHANCE = 0.20


class NameTaken(Exception):
    """The server refused a requested name because another seat holds it."""


def _own(snapshot: dict, client_id: str) -> tuple[int, float] | tuple[None, float]:
    for player in snapshot.get("players") or []:
        if player.get("id") == client_id:
            return player.get("lane"), player.get("x", 0.0)
    return None, 0.0


def _blocked(snapshot: dict, lane: int, start: float, end: float) -> dict | None:
    """The first Obstacle standing in this Lane between start and end."""
    for obstacle in snapshot.get("obstacles") or []:
        if not obstacle["lane"] <= lane < obstacle["lane"] + obstacle["span"]:
            continue
        if start <= obstacle["x"] <= end:
            return obstacle
    return None


def _occupied(snapshot: dict, lane: int, client_id: str, x: float) -> bool:
    """Whether another racer sits close enough in this Lane to cause a collision."""
    for player in snapshot.get("players") or []:
        if player.get("id") == client_id or player.get("eliminated"):
            continue
        if (
            player.get("lane") == lane
            and abs(player.get("x", 0.0) - x) <= LANE_CLEARANCE
        ):
            return True
    return False


def plan_lane_change(snapshot: dict, client_id: str) -> str | None:
    """A "left"/"right" action when stepping aside is worth it, else None.

    Walls are never jumpable, so one ahead is always dodged; Crates only sometimes, so
    the pack still takes hits. A candidate Lane is rejected when it is blocked further
    along or when a racer is there — that is how the bots avoid manufacturing Pack
    Collisions.
    """
    lane, x = _own(snapshot, client_id)
    if lane is None:
        return None
    lanes = snapshot.get("lanes") or 6
    ahead = _blocked(snapshot, lane, x + 20, x + LANE_SCAN_AHEAD)
    if ahead is None:
        return None
    if ahead["span"] == 1 and random.random() >= CRATE_DODGE_CHANCE:
        return None
    for direction, action in ((-1, "left"), (1, "right")):
        target = lane + direction
        if target < 1 or target > lanes:
            continue
        if _occupied(snapshot, target, client_id, x):
            continue
        if _blocked(snapshot, target, x + 20, x + LANE_SCAN_AHEAD) is not None:
            continue
        return action
    return None


async def send_inputs(ws, stats, client_id: str):
    """Roll for a Lane Change, a jump or a boost every interval; the server runs it."""
    global HAS_BOOST
    global CURRENT_RANK
    while True:
        await asyncio.sleep(ACTION_INTERVAL_SECONDS)
        lane_action = plan_lane_change(SNAPSHOT, client_id)
        if lane_action is not None:
            await asyncio.wait_for(
                ws.send(json.dumps({"type": "action", "action": lane_action})),
                timeout=1.0,
            )
            stats["lane_changes"] += 1
            continue
        # Jump roll (per-game chance).
        if random.random() < CURRENT_JUMP_CHANCE:
            await asyncio.wait_for(
                ws.send(json.dumps({"type": "action", "action": "jump"})), timeout=1.0
            )
            stats["jumps_sent"] += 1
            continue
        # Boost roll: 30% chance to use it if we are carrying one.
        boost_chance = 0.60 if CURRENT_RANK > 0 else 0.30
        if HAS_BOOST and random.random() < boost_chance:
            await asyncio.wait_for(
                ws.send(json.dumps({"type": "action", "action": "boost"})), timeout=1.0
            )
            stats["boosts_sent"] += 1
            HAS_BOOST = False


async def join(http: httpx.AsyncClient, client_id: str | None, name: str | None):
    code_resp = await http.get(f"{BASE_URL}/code")
    code = code_resp.json()["code"]
    payload = {"code": code}
    if name:
        payload["name"] = name
    if client_id:
        payload["client_id"] = client_id
    join_resp = await http.post(f"{BASE_URL}/player/join", json=payload)
    if join_resp.status_code == 409:
        raise NameTaken(name or "")
    if join_resp.status_code != 200:
        raise RuntimeError(f"join failed ({join_resp.status_code}): {join_resp.text}")
    return join_resp.json()


def new_stats():
    return {
        "jumps_sent": 0,
        "boosts_sent": 0,
        "lane_changes": 0,
        "world_count": 0,
        "first_world_at": None,
        "last_world_at": None,
        "max_gap": 0.0,
        "gap_total": 0.0,
        "gap_count": 0,
        "scenario": 0,
    }


def report(stats, elapsed):
    if stats["world_count"] < 2 or elapsed <= 0:
        print("world: no data")
        return
    hz = stats["gap_count"] / elapsed if stats["gap_count"] else 0
    avg_gap = stats["gap_total"] / stats["gap_count"] if stats["gap_count"] else 0
    print(
        f"world messages/s={hz:.1f} avg_gap={avg_gap * 1000:.1f}ms "
        f"max_gap={stats['max_gap'] * 1000:.1f}ms "
        f"jumps={stats['jumps_sent']} boosts={stats['boosts_sent']} "
        f"lanes={stats['lane_changes']} total={stats['world_count']}"
    )


def play_again(ws):
    return ws.send(json.dumps({"type": "action", "action": "play_again"}))


async def play_socket(client_id: str):
    """Keep one socket for every race this Player is asked to join.

    Returns True when the server released the seat (so the next join should ask
    for a fresh one) and False when the socket simply dropped.
    """
    global HAS_BOOST
    global CURRENT_RANK
    global SNAPSHOT

    async with websockets.connect(
        f"{WS_BASE_URL}/player/ws/{client_id}", max_queue=None
    ) as ws:
        stats = new_stats()
        started_at = None
        action_task = None

        async def stop_actions():
            nonlocal action_task
            if action_task is not None:
                action_task.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await action_task
                action_task = None

        def start_race():
            nonlocal stats, started_at, action_task
            global HAS_BOOST
            global CURRENT_RANK
            global CURRENT_JUMP_CHANCE
            CURRENT_JUMP_CHANCE = random.choice(JUMP_OPTIONS)
            HAS_BOOST = False
            CURRENT_RANK = 0
            stats = new_stats()
            started_at = time.monotonic()
            print(f"race on jump_chance={CURRENT_JUMP_CHANCE:.0%}", flush=True)
            if action_task is None:
                action_task = asyncio.create_task(send_inputs(ws, stats, client_id))

        try:
            while True:
                raw = await ws.recv()
                msg = json.loads(raw)
                kind = msg["type"]

                if kind == "world":
                    SNAPSHOT = msg
                    now = time.monotonic()
                    previous = stats["last_world_at"]
                    if previous is not None:
                        gap = now - previous
                        stats["max_gap"] = max(stats["max_gap"], gap)
                        stats["gap_total"] += gap
                        stats["gap_count"] += 1
                    stats["last_world_at"] = now
                    stats["world_count"] += 1
                    players = msg.get("players") or []
                    ordered = sorted(players, key=lambda p: p.get("x", 0), reverse=True)
                    for i, p in enumerate(ordered):
                        if p.get("id") == client_id:
                            CURRENT_RANK = i
                            break
                    for p in players:
                        if p.get("id") == client_id:
                            HAS_BOOST = bool((p.get("powerups") or {}).get("boost", 0))
                    if started_at is None:
                        start_race()
                elif kind == "game_started":
                    print("game_started event", flush=True)
                    start_race()
                elif kind == "player_eliminated":
                    print(
                        f"eliminated player_id={msg.get('player_id')} "
                        f"name={msg.get('name')}",
                        flush=True,
                    )
                elif kind == "game_ended":
                    await stop_actions()
                    winner = msg.get("winner") or {}
                    print(
                        f"winner={winner.get('name')} id={winner.get('id')}",
                        flush=True,
                    )
                    if started_at is not None:
                        report(stats, time.monotonic() - started_at)
                        started_at = None
                    if not LOOP:
                        await ws.send(json.dumps({"type": "action", "action": "leave"}))
                        continue
                    window = msg.get("next_race_in")
                    when = f" in {window}s" if window else ""
                    print(
                        f"staying for the next race{when} (same colour)",
                        flush=True,
                    )
                    await play_again(ws)
                elif kind == "next_race_ready":
                    print(
                        f"next race ready {msg.get('ready_count')}/"
                        f"{msg.get('player_count')}",
                        flush=True,
                    )
                elif kind == "left":
                    print(f"left: {msg.get('message', '')}", flush=True)
                    return True
                elif kind == "error":
                    raise RuntimeError(msg.get("message", "server error"))
        finally:
            await stop_actions()


async def main():
    client_id = PLAYER_ID
    # An explicit PLAYER_NAME is pinned; otherwise the bot shuffles BOT_NAMES and
    # offers them one by one, letting the server name the seat once the list runs
    # out. The name the server ends up with is kept for reconnects.
    offered = ([PLAYER_NAME] if PLAYER_NAME else []) + random.sample(
        BOT_NAMES, len(BOT_NAMES)
    )
    name = offered.pop(0)
    async with httpx.AsyncClient(timeout=10) as http:
        while True:
            failed = False
            released = False
            try:
                data = await join(http, client_id, name)
                client_id = data["client_id"]
                name = data["name"]
                print(
                    f"joined name={data.get('name')} color={data.get('color')} "
                    f"client_id={client_id} status={data['status']}",
                    flush=True,
                )
                released = await play_socket(client_id)
            except NameTaken as taken:
                # Another bot got there first: try the next name, and with the
                # list dry let the server pick one.
                name = offered.pop(0) if offered else None
                next_try = (
                    f"trying '{name}'" if name else "letting the server name the seat"
                )
                print(f"name '{taken}' is taken; {next_try}", flush=True)
                continue
            except Exception as exc:  # noqa: BLE001 - keep the bot alive
                print(f"error: {exc}", flush=True)
                failed = True
            if released:
                client_id = None
            if not LOOP:
                break
            # Joining a session that just ended is expected; back off quietly.
            await asyncio.sleep(2.0 if failed else 1.0)

    print("done")


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main())
        sys.exit(0)
