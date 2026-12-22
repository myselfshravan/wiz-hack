"""The raw UDP protocol: the real WizLight talking to a fake bulb on 127.0.0.1."""

import gc
import json
import warnings

import wiz_control
from wiz_control import WizLight


def light_for(port):
    light = WizLight("127.0.0.1")
    light.port = port
    return light


def leaked_sockets(caught):
    return [
        str(w.message)
        for w in caught
        if issubclass(w.category, ResourceWarning) and "socket" in str(w.message)
    ]


def test_set_color_sends_the_exact_setpilot_packet(fake_bulb):
    reply = light_for(fake_bulb.port).set_color(255, 0, 0, 50)
    assert fake_bulb.received == [
        {"id": 1, "method": "setPilot", "params": {"r": 255, "g": 0, "b": 0, "dimming": 50}}
    ]
    assert reply == {"method": "setPilot", "env": "pro", "result": {"success": True}}


def test_set_state_sends_setstate(fake_bulb):
    light_for(fake_bulb.port).set_state(True)
    assert fake_bulb.received == [{"id": 1, "method": "setState", "params": {"state": True}}]


def test_get_state_sends_getpilot_and_returns_the_parsed_reply(fake_bulb):
    reply = light_for(fake_bulb.port).get_state()
    assert fake_bulb.received == [{"id": 1, "method": "getPilot", "params": {}}]
    assert reply["result"]["state"] is True
    assert (reply["result"]["r"], reply["result"]["g"], reply["result"]["b"]) == (255, 0, 80)


def test_every_command_closes_its_socket(fake_bulb):
    light = light_for(fake_bulb.port)
    gc.collect()  # start from a clean slate
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        light.set_state(False)
        light.get_state()
        gc.collect()
    assert leaked_sockets(caught) == []


def test_a_bulb_that_never_answers_gives_an_error_and_frees_the_socket(silent_port):
    gc.collect()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        reply = light_for(silent_port).get_state()
        gc.collect()
    assert reply == {"error": "No response from light"}
    assert leaked_sockets(caught) == []


def test_cli_color_command_prints_the_bulb_reply(fake_bulb, monkeypatch, capsys):
    class LocalLight(WizLight):
        def __init__(self, ip=None):
            super().__init__(ip)
            self.port = fake_bulb.port

    monkeypatch.setattr(wiz_control, "WizLight", LocalLight)
    monkeypatch.setattr("sys.argv", ["main.py", "color", "127.0.0.1", "255", "0", "80"])
    wiz_control.main()
    assert fake_bulb.received == [
        {"id": 1, "method": "setPilot", "params": {"r": 255, "g": 0, "b": 80, "dimming": 100}}
    ]
    assert json.loads(capsys.readouterr().out) == {"method": "setPilot", "env": "pro", "result": {"success": True}}
