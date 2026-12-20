"""Video colour extraction on synthetic frames. Frames are BGR, as OpenCV delivers them."""

import ast
from pathlib import Path

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")

from audio_analysis import AudioAnalyzer  # noqa: E402
from video_analysis import HybridAnalyzer, SceneBrightnessAnalyzer, VideoAnalyzer  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def solid(bgr, height=150, width=150):
    frame = np.empty((height, width, 3), dtype=np.uint8)
    frame[:] = bgr
    return frame


def test_the_video_cli_offers_four_modes():
    tree = ast.parse((ROOT / "video_visualizer.py").read_text(encoding="utf-8"))
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and n.args]
    mode = next(c for c in calls if getattr(c.args[0], "value", None) == "--mode")
    choices = next(ast.literal_eval(kw.value) for kw in mode.keywords if kw.arg == "choices")
    assert choices == ["dominant_color", "edge_analysis", "average", "hybrid"]


@pytest.mark.parametrize("mode", ["average", "edge_analysis"])
def test_a_solid_frame_gives_its_own_colour_as_rgb(mode):
    # BGR (30, 120, 200) is RGB (200, 120, 30)
    assert VideoAnalyzer(mode=mode, smoothing=0.0).analyze_frame(solid((30, 120, 200))) == (200, 120, 30)


def test_dominant_colour_picks_the_biggest_area():
    frame = solid((0, 0, 255))  # red
    frame[:, 100:] = (255, 0, 0)  # the right third is blue
    # 150x150 is the size the analyzer resizes to, so no blended pixels appear at the border
    assert VideoAnalyzer(mode="dominant_color", smoothing=0.0).analyze_frame(frame) == (255, 0, 0)


def test_smoothing_eases_towards_the_new_colour():
    analyzer = VideoAnalyzer(mode="average", smoothing=0.5)
    assert analyzer.analyze_frame(solid((0, 0, 200))) == (100, 0, 0)  # halfway from black
    assert analyzer.analyze_frame(solid((0, 0, 200))) == (150, 0, 0)


def test_scene_brightness_follows_the_picture():
    analyzer = SceneBrightnessAnalyzer(smoothing=0.0)
    assert analyzer.analyze_brightness(solid((255, 255, 255))) == analyzer.max_brightness
    assert analyzer.analyze_brightness(solid((0, 0, 0))) == analyzer.min_brightness


def test_hybrid_takes_colour_from_video_and_brightness_from_audio():
    hybrid = HybridAnalyzer(VideoAnalyzer(mode="average", smoothing=0.0), AudioAnalyzer(smoothing=1.0))
    silence = np.zeros(2048)
    assert hybrid.analyze(solid((30, 120, 200)), silence) == (200, 120, 30, 10)
    full_scale = np.sin(2 * np.pi * 10 * np.arange(2048) / 2048)  # RMS 0.707 -> amplitude 1.0
    assert hybrid.analyze(solid((30, 120, 200)), full_scale) == (200, 120, 30, 100)
