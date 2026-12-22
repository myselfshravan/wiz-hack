"""The HTTP API through FastAPI's TestClient, with a fake WizLight: no UDP at all."""

import importlib
import inspect
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import api_server

UDP_ROUTES = {
    "/discover", "/on", "/off", "/color", "/status",
    "/light/{ip}/status", "/light/{ip}/on", "/light/{ip}/off", "/light/{ip}/color",
}


class FakeLight:
    """Stands in for wiz_control.WizLight and records every call."""

    lights = []
    calls = []

    def __init__(self, ip=None):
        self.ip = ip

    def discover(self):
        self.calls.append(("discover",))
        return list(self.lights)

    def get_state(self):
        self.calls.append(("get_state", self.ip))
        return {"method": "getPilot", "result": {"state": True, "dimming": 70}}

    def set_state(self, state):
        self.calls.append(("set_state", self.ip, state))
        return {"method": "setState", "result": {"success": True}}

    def set_color(self, r, g, b, brightness=100):
        self.calls.append(("set_color", self.ip, r, g, b, brightness))
        return {"method": "setPilot", "result": {"success": True}}


def make_api(monkeypatch, cors_origins=None):
    """Re-import api_server (CORS is decided at import time) and give it a fresh fake light class."""
    if cors_origins is None:
        monkeypatch.delenv("WIZ_HACK_CORS_ORIGINS", raising=False)
    else:
        monkeypatch.setenv("WIZ_HACK_CORS_ORIGINS", cors_origins)
    module = importlib.reload(api_server)

    class Light(FakeLight):
        lights = []
        calls = []

    monkeypatch.setattr(module, "WizLight", Light)
    return TestClient(module.app), Light


@pytest.fixture
def api(monkeypatch):
    return make_api(monkeypatch)


def test_root_serves_a_web_ui_with_no_hard_coded_light(api):
    client, _ = api
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert 'id="lightSelect"' in response.text
    assert not re.search(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", response.text), "IP address literal in the web UI"
    assert "localhost:8000" not in response.text


def test_static_files_work_from_any_working_directory(monkeypatch):
    monkeypatch.chdir(Path(__file__).parent)  # a folder with no static/ in it
    client, _ = make_api(monkeypatch)
    assert client.get("/").status_code == 200
    assert client.get("/static/index.html").status_code == 200


def test_discover_lists_the_lights(api):
    client, light = api
    light.lights = [{"ip": "127.0.0.1", "response": {"result": {"state": True}}}]
    response = client.get("/discover")
    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "message": "Lights discovered successfully",
        "data": {"lights": light.lights},
    }


def test_status_of_one_light(api):
    client, light = api
    response = client.get("/light/127.0.0.1/status")
    assert response.status_code == 200
    assert response.json()["data"]["result"] == {"state": True, "dimming": 70}
    assert light.calls == [("get_state", "127.0.0.1")]


def test_on_off_and_colour_of_one_light(api):
    client, light = api
    assert client.post("/light/127.0.0.1/on").status_code == 200
    assert client.post("/light/127.0.0.1/off").status_code == 200
    response = client.post("/light/127.0.0.1/color", json={"r": 255, "g": 0, "b": 80, "brightness": 70})
    assert response.status_code == 200
    assert response.json()["message"] == "Color set successfully"
    assert light.calls == [
        ("set_state", "127.0.0.1", True),
        ("set_state", "127.0.0.1", False),
        ("set_color", "127.0.0.1", 255, 0, 80, 70),
    ]


def test_first_light_routes_use_the_first_discovered_light(api):
    client, light = api
    light.lights = [{"ip": "127.0.0.2", "response": {}}, {"ip": "127.0.0.3", "response": {}}]
    response = client.post("/on")
    assert response.status_code == 200
    assert response.json()["message"] == "Light 127.0.0.2 turned on successfully"
    assert light.calls == [("discover",), ("set_state", "127.0.0.2", True)]


@pytest.mark.parametrize(("method", "path"), [("post", "/on"), ("post", "/off"), ("get", "/status"), ("post", "/color")])
def test_no_lights_on_the_network_is_a_404_not_a_500(api, method, path):
    client, _ = api
    body = {"json": {"r": 1, "g": 2, "b": 3}} if path == "/color" else {}
    response = getattr(client, method)(path, **body)
    assert response.status_code == 404
    assert response.json() == {"detail": "No lights found on network"}


def test_a_failing_light_is_still_a_500_with_the_reason(api, monkeypatch):
    client, light = api

    def unreachable(self):
        raise OSError("network is unreachable")

    monkeypatch.setattr(light, "get_state", unreachable)
    response = client.get("/light/127.0.0.1/status")
    assert response.status_code == 500
    assert response.json() == {"detail": "network is unreachable"}


def test_no_cors_by_default(api):
    client, _ = api
    evil = {"Origin": "https://evil.example"}
    assert "access-control-allow-origin" not in client.get("/", headers=evil).headers
    preflight = client.options(
        "/light/127.0.0.1/on", headers={**evil, "Access-Control-Request-Method": "POST"}
    )
    assert "access-control-allow-origin" not in preflight.headers


def test_listed_origins_are_allowed_and_nobody_else(monkeypatch):
    client, _ = make_api(monkeypatch, "https://dash.example, http://localhost:3000/")
    allowed = client.get("/", headers={"Origin": "http://localhost:3000"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "access-control-allow-credentials" not in allowed.headers
    assert "access-control-allow-origin" not in client.get("/", headers={"Origin": "https://evil.example"}).headers
    preflight = client.options(
        "/light/127.0.0.1/on",
        headers={"Origin": "https://dash.example", "Access-Control-Request-Method": "POST"},
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == "https://dash.example"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, []),
        ("", []),
        (" , ,", []),
        ("https://dash.example", ["https://dash.example"]),
        (" https://dash.example , http://localhost:3000/ ,", ["https://dash.example", "http://localhost:3000"]),
    ],
)
def test_parse_cors_origins(value, expected):
    assert api_server.parse_cors_origins(value) == expected


def test_routes_that_talk_udp_run_in_the_threadpool(api):
    endpoints = {route.path: route.endpoint for route in api_server.app.routes if getattr(route, "path", None) in UDP_ROUTES}
    assert set(endpoints) == UDP_ROUTES
    assert [path for path, fn in endpoints.items() if inspect.iscoroutinefunction(fn)] == []
