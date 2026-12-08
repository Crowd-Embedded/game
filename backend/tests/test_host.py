import asyncio
import ipaddress

from api.host import get_host


def test_host_reports_the_machine_it_runs_on():
    # The spectator display prints this, so it must always name a host even when the
    # machine has no route to the network.
    info = asyncio.run(get_host())
    assert info["hostname"]
    assert info["ip"] is None or ipaddress.ip_address(info["ip"])


def test_host_prefers_configured_values(monkeypatch):
    # A bridge-networked container cannot see the host's interfaces, so an explicit
    # address wins over whatever the container detects.
    monkeypatch.setenv("RACE_HOSTNAME", "party-box")
    monkeypatch.setenv("RACE_HOST_IP", "192.168.1.42")
    assert asyncio.run(get_host()) == {"hostname": "party-box", "ip": "192.168.1.42"}
