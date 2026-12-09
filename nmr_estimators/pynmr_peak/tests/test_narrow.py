"""Checks for the +-200 kHz add-on: python3 -m pytest -q tests/test_narrow.py"""
import glob, json, os, sys
import numpy as np, pytest
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import v4peak, ai_peak
from v4peak_narrow import V4PeakAny

NARROW = [json.loads(l) for l in open(os.path.join(HERE, "tests", "fixture_sweeps_200k.jsonl"))]
WIDE = [json.loads(l) for l in open(os.path.join(HERE, "tests", "fixture_sweeps.jsonl"))]
HAVE_AI_N = bool(glob.glob(os.path.join(HERE, "models", "narrow", "aipeak_n_*.pt")))


def flipped(m):
    m = dict(m)
    for k in ("basesub", "baseline_sub", "fitsub", "raw"):
        m[k] = [-v for v in m[k]]
    return m


def ests_any():
    out = [V4PeakAny("d-butanol")]
    if HAVE_AI_N:
        from ai_peak_narrow import AIPeakAny
        out.append(AIPeakAny())
    return out


def test_original_estimators_reject_narrow():
    for e in (v4peak.V4Peak("d-butanol"), ai_peak.AIPeak()):
        assert "WINDOW_TOO_NARROW" in e.process(NARROW[1])["warnings"]


@pytest.mark.parametrize("e", ests_any(), ids=lambda e: type(e).__name__)
def test_narrow_known_P(e):
    for m in NARROW:
        P = m["_truth"]["P"]
        for mm in (m, flipped(m)):
            o = e.process(mm)
            assert o["window"] == "narrow"
            if abs(P) < 0.05:
                assert o["P"] is None, o
            else:
                assert o["P"] is not None and abs(o["P"] - P) < 0.02, (P, o)


def test_wide_identical_to_original():
    pairs = [(V4PeakAny("ND3"), v4peak.V4Peak("ND3"))]
    if HAVE_AI_N:
        from ai_peak_narrow import AIPeakAny
        pairs.append((AIPeakAny(), ai_peak.AIPeak()))
    for new, old in pairs:
        for m in WIDE:
            a, b = new.process(m), old.process(m)
            assert a["window"] == "wide" and a["P"] == b["P"] and a["warnings"] == b["warnings"]


@pytest.mark.parametrize("e", ests_any(), ids=lambda e: type(e).__name__)
def test_narrow_noise_only(e):
    m = dict(NARROW[1]); rng = np.random.default_rng(0)
    m["basesub"] = m["baseline_sub"] = m["fitsub"] = list(1e-4 * rng.standard_normal(len(m["freqs_mhz"])))
    assert e.process(m)["P"] is None
