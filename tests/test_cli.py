"""`python main.py`, run the way a user runs it. None of these commands sends a packet."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("args", [[], ["help"], ["on"], ["color", "127.0.0.1", "255"]])
def test_main_prints_usage_and_exits_cleanly(args):
    result = subprocess.run(
        [sys.executable, "main.py", *args], cwd=ROOT, capture_output=True, text=True, timeout=60
    )
    assert result.returncode == 0, result.stderr
    assert "Usage: python main.py <command> [args...]" in result.stdout
    for command in ("discover", "status <ip>", "on <ip>", "off <ip>", "color <ip> r g b"):
        assert command in result.stdout
