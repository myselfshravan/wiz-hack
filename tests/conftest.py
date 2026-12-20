"""Shared fixtures. The whole suite runs without bulbs, WiFi, a microphone or the Groww API."""

import json
import socket
import sys
import threading

import pytest

# A real getPilot answer, trimmed: what a WiZ bulb says when asked for its state.
PILOT = {"mac": "a8bb50000001", "rssi": -55, "state": True, "sceneId": 0, "r": 255, "g": 0, "b": 80, "dimming": 70}

# Never imported by tests: the microphone driver, the broker SDK and the module that loads .env files.
BANNED_MODULES = ("sounddevice", "growwapi", "stock_config")


class FakeBulb:
    """A UDP socket on 127.0.0.1 that answers like WiZ firmware and records every packet."""

    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.settimeout(0.05)
        self.port = self.sock.getsockname()[1]
        self.received = []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _serve(self):
        while not self._stop.is_set():
            try:
                data, addr = self.sock.recvfrom(4096)
            except TimeoutError:
                continue
            message = json.loads(data)
            self.received.append(message)
            method = message.get("method")
            if method == "getPilot":
                reply = {"method": method, "env": "pro", "result": dict(PILOT)}
            else:
                reply = {"method": method, "env": "pro", "result": {"success": True}}
            self.sock.sendto(json.dumps(reply).encode(), addr)

    def close(self):
        self._stop.set()
        self._thread.join(timeout=2)
        self.sock.close()


@pytest.fixture
def fake_bulb():
    bulb = FakeBulb()
    yield bulb
    bulb.close()


@pytest.fixture
def silent_port():
    """A bound UDP port on 127.0.0.1 that never answers, like a bulb that is switched off."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 0))
        yield sock.getsockname()[1]


@pytest.fixture(autouse=True)
def loopback_only(monkeypatch):
    """Fail any test that tries to send a packet anywhere but 127.0.0.1 (a broadcast, a real bulb)."""
    real_sendto = socket.socket.sendto

    def sendto(self, data, *args):
        host = args[-1][0]
        if host != "127.0.0.1":
            raise AssertionError(f"a test tried to send a packet to {args[-1]}; tests stay on 127.0.0.1")
        return real_sendto(self, data, *args)

    monkeypatch.setattr(socket.socket, "sendto", sendto)


@pytest.fixture(autouse=True)
def no_hardware_or_secret_modules():
    yield
    imported = [name for name in BANNED_MODULES if name in sys.modules]
    assert not imported, f"tests must never import {imported}"
