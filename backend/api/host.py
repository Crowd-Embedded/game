import os
import socket

from fastapi import APIRouter

router = APIRouter()


def lan_ip() -> str | None:
    """Best-effort address another machine on the LAN can reach this server at.

    Connecting a UDP socket sends no packets; it only asks the routing table which
    local address faces outward. An offline machine falls back to resolving its own
    hostname, and one with neither returns None rather than failing the request.
    """
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        pass
    try:
        return socket.gethostbyname(socket.gethostname())
    except OSError:
        return None


@router.get("/host")
async def get_host():
    """Where the spectator display says this server is running, so players can point at it.

    RACE_HOSTNAME and RACE_HOST_IP override detection: inside a bridge-networked
    container the sockets only see the container, so the compose setup passes the
    host's own values through or runs the backend on the host network.
    """
    return {
        "hostname": os.environ.get("RACE_HOSTNAME") or socket.gethostname(),
        "ip": os.environ.get("RACE_HOST_IP") or lan_ip(),
    }
