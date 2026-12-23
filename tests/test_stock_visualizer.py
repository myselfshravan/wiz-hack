"""The live ticker's bulb updates, with the broker and its config stubbed out."""

import importlib
import sys
import types

import pytest


@pytest.fixture
def ticker():
    config = types.SimpleNamespace(YELLOW_COLOR=(255, 200, 0), SMOOTH_TRANSITIONS=False)
    sys.modules["stock_config"] = config
    sys.modules["stock_analysis"] = types.SimpleNamespace(StockDataFetcher=object)
    module = importlib.import_module("stock_visualizer")
    # The module keeps its stubs; conftest checks that neither name is left importable.
    for name in ("stock_visualizer", "stock_config", "stock_analysis"):
        del sys.modules[name]
    t = module.StockVisualizer.__new__(module.StockVisualizer)
    t.current_color, t.current_brightness = config.YELLOW_COLOR, None
    t.sent = []
    t.light = types.SimpleNamespace(set_color=lambda *a: t.sent.append(a))
    return t


def test_a_bigger_move_in_the_same_direction_brightens_the_bulb(ticker):
    green = (0, 255, 100)
    ticker.update_light(green, 30)
    ticker.update_light(green, 30)
    assert len(ticker.sent) == 1, "no change, no packet"
    ticker.update_light(green, 58)
    assert ticker.sent[-1] == (*green, 58)
