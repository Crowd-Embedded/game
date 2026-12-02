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
ACTION_INTERVAL_SECONDS = float(os.environ.get("ACTION_INTERVAL_SECONDS", "0.10"))
JUMP_OPTIONS = (0.10, 0.20, 0.30)
CURRENT_JUMP_CHANCE = 0.10
HAS_BOOST = False
CURRENT_RANK = 0
LOOP = os.environ.get("PLAYER_LOOP", "true").lower() in ("1", "true", "yes")


async def send_inputs(ws, stats):
    """Roll for a jump or a boost every interval; the server runs the racer."""
    global HAS_BOOST
    global CURRENT_RANK
    while True:
        await asyncio.sleep(ACTION_INTERVAL_SECONDS)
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


async def join(http: httpx.AsyncClient, client_id: str | None):
    code_resp = await http.get(f"{BASE_URL}/code")
    code = code_resp.json()["code"]
    payload = {"code": code}
    if PLAYER_NAME:
        payload["name"] = PLAYER_NAME
    if client_id:
        payload["client_id"] = client_id
    join_resp = await http.post(f"{BASE_URL}/player/join", json=payload)
    if join_resp.status_code != 200:
        raise RuntimeError(f"join failed ({join_resp.status_code}): {join_resp.text}")
    return join_resp.json()


def new_stats():
    return {
        "jumps_sent": 0,
        "boosts_sent": 0,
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
        f"jumps={stats['jumps_sent']} boosts={stats['boosts_sent']} total={stats['world_count']}"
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
                action_task = asyncio.create_task(send_inputs(ws, stats))

        try:
            while True:
                raw = await ws.recv()
                msg = json.loads(raw)
                kind = msg["type"]

                if kind == "world":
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
    async with httpx.AsyncClient(timeout=10) as http:
        while True:
            failed = False
            released = False
            try:
                data = await join(http, client_id)
                client_id = data["client_id"]
                print(
                    f"joined name={data.get('name')} color={data.get('color')} "
                    f"client_id={client_id} status={data['status']}",
                    flush=True,
                )
                released = await play_socket(client_id)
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
