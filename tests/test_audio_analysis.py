"""FFT band split.

The test tones sit exactly on FFT bins (k * 22050 / 2048 Hz). Each band is auto-gained against its own
running peak, so an off-bin tone would leak into the other bands and normalise them up to 1.0 too.
"""

import numpy as np

from audio_analysis import AudioAnalyzer

RATE, SIZE = 22050, 2048


def tone(k, amplitude=0.5):
    t = np.arange(SIZE) / RATE
    return amplitude * np.sin(2 * np.pi * (k * RATE / SIZE) * t)


def analyzer():
    # smoothing=1.0 makes each result depend on the current chunk only
    return AudioAnalyzer(sample_rate=RATE, buffer_size=SIZE, smoothing=1.0)


def test_a_bass_tone_drives_the_bass_band():
    bass, mids, treble = analyzer().analyze(tone(10))  # ~108 Hz
    assert bass > mids and bass > treble
    assert bass > 0.9 and mids < 0.01 and treble < 0.01


def test_a_treble_tone_drives_the_treble_band():
    bass, mids, treble = analyzer().analyze(tone(800))  # ~8.6 kHz
    assert treble > bass and treble > mids
    assert treble > 0.5 and bass < 0.01 and mids < 0.01


def test_silence_is_all_zeros():
    assert analyzer().analyze(np.zeros(SIZE)) == (0.0, 0.0, 0.0)
    assert AudioAnalyzer().get_amplitude(np.zeros(SIZE)) == 0.0


def test_bands_and_amplitude_stay_between_0_and_1_even_when_clipping():
    audio = AudioAnalyzer()
    rng = np.random.default_rng(0)
    for gain in (0.01, 1.0, 50.0, 1000.0):
        for _ in range(10):
            chunk = gain * rng.uniform(-1.0, 1.0, SIZE)
            for value in (*audio.analyze(chunk), audio.get_amplitude(chunk)):
                assert 0.0 <= value <= 1.0
