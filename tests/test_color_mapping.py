"""Colour mapping: all 13 audio modes, and the stock ticker's colours and brightness tiers."""

import ast
import json
from pathlib import Path

import numpy as np
import pytest

import color_mapping as cm

ROOT = Path(__file__).resolve().parent.parent

# Each --mode, with the mapper audio_visualizer.py builds for it (default flags).
MODES = {
    "frequency_bands": lambda: cm.FrequencyToRGBMapper(mode="frequency_bands", brightness_boost=1.5),
    "energy": lambda: cm.FrequencyToRGBMapper(mode="energy", brightness_boost=1.5),
    "rainbow": lambda: cm.FrequencyToRGBMapper(mode="rainbow", brightness_boost=1.5),
    "multi": cm.MultiLightMapper,
    "pulse": lambda: cm.PulseModeMapper(sensitivity=1.0),
    "strobe": lambda: cm.StrobeModeMapper(sensitivity=1.0),
    "spectrum_pulse": lambda: cm.SpectrumPulseMapper(brightness_emphasis=1.5, sensitivity=1.0),
    "spectrum_pulse_v3": lambda: cm.SimplePulseMapper(min_brightness=10, max_brightness=100),
    "stereo_split": cm.StereoSplitMapper,
    "complementary_pulse": cm.ComplementaryPulseMapper,
    "beat_leader_follower": cm.BeatLeaderFollowerMapper,
    "frequency_dance": cm.FrequencyDanceMapper,
    "spectrum_gradient": cm.SpectrumGradientMapper,
}


def cli_mode_choices(script):
    """The --mode choices of a visualizer, read from its source (importing it would open the microphone)."""
    tree = ast.parse((ROOT / script).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and node.args and getattr(node.args[0], "value", None) == "--mode":
            return next(ast.literal_eval(kw.value) for kw in node.keywords if kw.arg == "choices")
    raise AssertionError(f"no --mode argument in {script}")


def frames(count=300, seed=7):
    """Band levels as AudioAnalyzer returns them (numpy floats): the corners, then random frames."""
    rng = np.random.default_rng(seed)
    corners = [(0.0, 0.0, 0.0, 0.0), (1.0, 1.0, 1.0, 1.0), (1.0, 0.0, 0.0, 1.0), (0.0, 0.0, 1.0, 0.0)]
    levels = corners + [tuple(rng.uniform(0.0, 1.0, 4)) for _ in range(count)]
    return [tuple(np.float64(v) for v in frame) for frame in levels]


def assert_valid_packet(color):
    r, g, b, brightness = color
    params = {"r": r, "g": g, "b": b, "dimming": brightness}
    json.dumps(params)  # what WizLight.send_command does; numpy integers would raise here
    assert all(type(v) is int for v in params.values()), params
    assert all(0 <= v <= 255 for v in (r, g, b)), params
    assert 0 <= brightness <= 100, params


@pytest.mark.parametrize("script", ["audio_visualizer.py", "music_visualizer.py"])
def test_every_cli_mode_is_covered_here(script):
    assert sorted(cli_mode_choices(script)) == sorted(MODES)


@pytest.mark.parametrize("mode", sorted(MODES))
def test_every_mode_sends_valid_packets_to_one_and_two_lights(mode):
    single, dual = MODES[mode](), MODES[mode]()
    for bass, mids, treble, amplitude in frames():
        if hasattr(single, "map"):
            assert_valid_packet(single.map(bass, mids, treble, amplitude))
        if hasattr(dual, "map_lights"):
            colors = dual.map_lights(bass, mids, treble, 2)
            assert len(colors) == 2
            for color in colors:
                assert_valid_packet(color)


def test_frequency_bands_maps_bass_to_red_only():
    r, g, b, brightness = cm.FrequencyToRGBMapper().map(0.5, 0.0, 0.0)
    assert (r, g, b) == (int(0.5**1.5 * 255), 0, 0)
    assert brightness == int(np.clip(10 + (0.5 / 3) * 90 * 1.5, 0, 100))


def test_brightness_is_capped_at_100_whatever_the_boost():
    assert cm.FrequencyToRGBMapper(brightness_boost=50).map(1.0, 1.0, 1.0, 1.0)[3] == 100


def test_an_unknown_mode_falls_back_to_frequency_bands():
    levels = (0.6, 0.3, 0.1, 0.5)
    expected = cm.FrequencyToRGBMapper(mode="frequency_bands").map(*levels)
    assert cm.FrequencyToRGBMapper(mode="no-such-mode").map(*levels) == expected


# ---- stock ticker ----


def tier(mapper, fraction):
    """A brightness tier, computed with the same formula as StockPriceMapper."""
    return int(mapper.min_b + (mapper.max_b - mapper.min_b) * fraction)


def test_a_rising_stock_is_green():
    m = cm.StockPriceMapper()
    assert m.map(15.5, 1.5) == (*m.green_color, tier(m, 0.7))
    assert m.get_color_name(15.5) == "🟢 GREEN"


def test_a_falling_stock_is_red():
    m = cm.StockPriceMapper()
    assert m.map(-15.0) == (*m.red_color, m.max_b)
    assert m.get_color_name(-15.0) == "🔴 RED"


@pytest.mark.parametrize("change", [0.05, 0.0, -0.05])
def test_a_flat_stock_is_yellow_at_minimum_brightness(change):
    m = cm.StockPriceMapper()
    assert m.map(change) == (*m.yellow_color, m.min_b)
    assert m.get_color_name(change) == "🟡 YELLOW"


@pytest.mark.parametrize(("percent", "fraction"), [(0.2, 0.0), (-0.7, 0.4), (1.5, 0.7), (-3.0, 1.0)])
def test_brightness_tiers_by_percentage(percent, fraction):
    m = cm.StockPriceMapper()
    assert m.map(20.0 if percent > 0 else -20.0, percent)[3] == tier(m, fraction)


@pytest.mark.parametrize(("rupees", "fraction"), [(0.5, 0.0), (3.0, 0.5), (-7.0, 0.75), (12.0, 1.0)])
def test_brightness_tiers_by_rupee_change(rupees, fraction):
    m = cm.StockPriceMapper()
    assert m.map(rupees)[3] == tier(m, fraction)
