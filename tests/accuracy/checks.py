"""Regression checks for the deployed score, signal handling and event logic."""

import ctypes as ct
import sys

import numpy as np
from dataset import ROOT
from features import features
from train import fit

lib = ct.CDLL(
    str(ROOT / ".pio/host" / ("libreplay.dylib" if sys.platform == "darwin" else "libreplay.so"))
)
lib.cry_candidate.argtypes = [ct.c_float, ct.c_float]
lib.cry_candidate.restype = ct.c_bool
lib.cry_threshold.restype = ct.c_float


def replay(x):
    assert x.shape == (5, 66) and x.dtype == np.float32 and x.flags.c_contiguous
    out = np.empty(5, dtype=np.float32)
    count = lib.replay(ct.c_void_p(x.ctypes.data), ct.c_void_p(out.ctypes.data))
    return count, out


def check_signals():
    cutoff = lib.cry_threshold()
    assert lib.cry_candidate(cutoff, 1.0)
    assert not lib.cry_candidate(cutoff - 0.001, 1.0)
    assert not lib.cry_candidate(1.0, 0)
    assert not lib.cry_candidate(float("nan"), 1.0)
    t = np.arange(80000) / 16000
    rng = np.random.default_rng(66)
    signals = [np.zeros_like(t), np.full_like(t, 250)]
    signals += [rng.normal(0, std, len(t)) for std in (0.75, 25, 2500)]
    signals += [
        600 * np.sin(2 * np.pi * f * t)
        for f in (
            60,
            100,
            180,
            250,
            300,
            400,
            440,
            460,
            500,
            520,
            600,
            700,
            800,
            900,
            1000,
            1200,
            2000,
        )
    ]
    for i, audio in enumerate(signals):
        assert replay(features(audio.astype(np.int16)))[0] == 0, i
    print(f"No triggers on {len(signals)} synthetic controls.")


def check_export():
    dev = np.load(ROOT / ".pio/dev.npz")
    x, meta = dev["x"], dev["meta"]
    clf = fit(x, meta, depth=2)
    expected = clf.predict_proba(x[:, :, :65].reshape(-1, 65))[:, 1]
    actual = np.concatenate([replay(clip)[1] for clip in x])
    np.testing.assert_allclose(expected, actual, atol=2e-6, rtol=0)
    print(
        f"All {len(actual)} development scores match. Largest difference {abs(expected - actual).max():.3g}."
    )


if __name__ == "__main__":
    check_signals()
    check_export()
