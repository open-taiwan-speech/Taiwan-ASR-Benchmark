# Synthetic audio only: loud frames for speech, quiet frames for pauses. No real captions or audio here.
import numpy as np
import pytest

from dataset.captions import NO_SHIFT, CleanCue
from dataset.segments import FRAME_MS
from dataset.timing import MIN_SHIFT_MS, measure

DURATION_MS = 15 * 60_000


def boundaries() -> list[int]:
    """Caption times of back-to-back cues of 1.2 to 3.5 s, as broadcast captions run."""
    rng, t, out = np.random.default_rng(0), 2_000, []
    while t < DURATION_MS - 4_000:
        out.append(t)
        t += int(rng.integers(1_200, 3_500))
    return out


def captions() -> list[CleanCue]:
    """Cues between the boundaries: every boundary between two of them touches."""
    b = boundaries()
    return [CleanCue(s, e, "字", "字", None, frozenset()) for s, e in zip(b, b[1:], strict=False)]


def speech(pause_at, seed: int = 0) -> np.ndarray:
    """Frame energies of speech that pauses for 200 ms around `pause_at(boundary_ms)` for every caption boundary."""
    rng = np.random.default_rng(seed)
    energy = rng.integers(10**8, 4 * 10**8, DURATION_MS // FRAME_MS)
    for boundary in boundaries():
        frame = pause_at(boundary) // FRAME_MS
        energy[frame - 10 : frame + 10] = rng.integers(10**3, 10**4, 20)
    return energy


def test_captions_in_step_with_the_speech_need_no_correction():
    m = measure(captions(), speech(lambda b: b + 40), DURATION_MS)  # 40 ms is within any caption's precision
    assert abs(m.offset_ms) <= 50 and m.drift_ms_per_min == 0
    assert m.proposal(DURATION_MS) == NO_SHIFT


@pytest.mark.parametrize("offset_ms", [-600, 900])
def test_captions_a_constant_distance_from_the_speech_get_that_offset(offset_ms):
    proposal = measure(captions(), speech(lambda b: b + offset_ms), DURATION_MS).proposal(DURATION_MS)
    assert abs(proposal.offset_ms - offset_ms) <= 50 and proposal.drift_ms_per_min == 0


def test_captions_that_drift_get_an_offset_and_a_drift():
    m = measure(captions(), speech(lambda b: b - 70 - 64 * b // 60_000), DURATION_MS)  # 30 fps cues on 29.97 fps
    proposal = m.proposal(DURATION_MS)
    assert abs(proposal.offset_ms + 70) <= 30 and abs(proposal.drift_ms_per_min + 64) <= 3


def test_a_shift_below_the_threshold_is_left_alone():
    m = measure(captions(), speech(lambda b: b + MIN_SHIFT_MS - 60), DURATION_MS)
    assert m.proposal(DURATION_MS) == NO_SHIFT


def test_speech_with_no_pauses_at_any_lag_proposes_nothing():
    rng = np.random.default_rng(1)
    noise = rng.integers(10**3, 4 * 10**8, DURATION_MS // FRAME_MS)
    assert measure(captions(), noise, DURATION_MS).proposal(DURATION_MS) == NO_SHIFT


def test_pauses_that_wander_from_boundary_to_boundary_propose_nothing():
    rng = np.random.default_rng(2)
    wander = {b: int(rng.integers(-1500, 1500)) for b in boundaries()}
    m = measure(captions(), speech(lambda b: b + wander[b]), DURATION_MS)
    assert m.proposal(DURATION_MS) == NO_SHIFT


def test_too_few_touching_boundaries_propose_nothing():
    cues = captions()[:60]  # 59 touching boundaries: one window
    m = measure(cues, speech(lambda b: b + 900), DURATION_MS)
    assert m.proposal(DURATION_MS) == NO_SHIFT
