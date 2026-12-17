"""Evaluate both frozen firmware revisions with the same audio, labels, and mocked publishes."""

import csv
import ctypes as ct
import sys
from collections import Counter

import numpy as np
from audio_pairs import CACHE, extract, load
from dataset import HERE, ROOT


def lib(name):
    return ct.CDLL(
        str(ROOT / ".pio/host" / ("lib" + name + (".dylib" if sys.platform == "darwin" else ".so")))
    )


new = lib("pairs")
old = lib("replay")
new.cry_threshold.restype = ct.c_float


def ptr(x):
    assert x.dtype == np.float32 and x.flags.c_contiguous
    return ct.c_void_p(x.ctypes.data)


def replay(x, s):
    n = len(x)
    assert x.shape == (n, 5, 66) and s.shape == (n, 5, 31, 32)
    w = np.zeros((n, 5), np.float32)
    p = np.zeros_like(w)
    b = np.zeros_like(w)
    sent = np.empty(n, int)
    baseline = np.empty(n, int)
    for i in range(n):
        baseline[i] = old.replay(ptr(x[i]), ptr(b[i]))
        sent[i] = new.replay_pairs(ptr(x[i]), ptr(s[i]), ptr(w[i]), ptr(p[i]))
    assert np.isfinite(w).all() and np.isfinite(p).all()
    assert (p[:, 0] == 0).all()
    assert np.array_equal(sent, p.max(1) >= new.cry_threshold())
    assert baseline.max() <= 1
    return baseline.astype(bool), sent.astype(bool), w, p


def controls():
    t = np.arange(80000) / 16000
    rng = np.random.default_rng(66)
    signals = [np.zeros_like(t), np.full_like(t, 250)]
    signals.extend(rng.normal(0, std, len(t)) for std in (0.75, 25, 2500))
    signals.extend(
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
    )
    x, s = map(np.stack, zip(*(extract(a.astype(np.int16)) for a in signals)))
    a, b, _, _ = replay(x, s)
    print("Synthetic false triggers, previous and current", a.sum(), b.sum(), "of", len(signals))
    assert not b.any()


def verify():
    import torch
    from train_pairs import SEEDS, Net, infer_sv, predict, scores, vectors

    x, s, _ = load("development")
    x = x[::8].copy()
    s = s[::8].copy()
    model = np.load(CACHE / "pair_model.npz")
    w = []
    for seed in SEEDS:
        n = Net()
        n.load_state_dict(
            torch.load(CACHE / f"net{seed}.pt", map_location="cpu", weights_only=True)
        )
        w.append(predict(n.eval(), s))
    a = vectors(x, s)
    q = infer_sv(model, 0.5 * (a[:, 1:] + a[:, :-1]))
    expected = np.mean(w, 0)
    expected[x[:, :, 65] <= 0] = 0
    combined = scores(q, expected, model["weight"])
    _, _, w, p = replay(x, s)
    np.testing.assert_allclose(w, expected, atol=2e-5)
    # Single precision accumulation can move an input by one quantization step.
    delta = np.abs(p[:, 1:] - combined)
    print(
        "Export check",
        len(x),
        "development clips, max window and pair differences",
        np.abs(w - expected).max(),
        delta.max(),
    )
    assert delta.max() < 0.01
    assert np.array_equal(p[:, 1:] >= new.cry_threshold(), combined >= new.cry_threshold())


def evaluate(split, dev):
    x, s, m = load(split)
    assert not set(dev[:, 2]) & set(m[:, 2])
    if split == "reference":
        previous = np.load(ROOT / ".pio/holdout.npz")
        assert np.array_equal(m, previous["meta"])
        np.testing.assert_allclose(x, previous["x"], atol=1e-6)
    a, b, windows, pairs = replay(x, s)
    if split == "reference":
        with (HERE / "baseline/trials.csv").open() as f:
            assert np.array_equal(a, [int(row["combined"]) for row in csv.DictReader(f)])
    with (HERE / (split + "_results.csv")).open("w", newline="") as f:
        out = csv.writer(f)
        out.writerow(
            [
                "source",
                "clip",
                "group",
                "category",
                "fold",
                "variant",
                "previous",
                "updated",
                "windows",
                "pairs",
            ]
        )
        for i, row in enumerate(m):
            out.writerow(
                [
                    *row,
                    int(a[i]),
                    int(b[i]),
                    *(" ".join(f"{v:.5f}" for v in arr[i]) for arr in [windows, pairs]),
                ]
            )
    y = m[:, 3] == "crying_baby"
    for variant in ("original", "mixed"):
        idx = m[:, 5] == variant
        if not idx.any():
            continue
        print(split, variant, idx.sum(), "groups", len(set(m[idx, 2])))
        for tag, p in [("previous", a), ("updated", b)]:
            fp = idx & p & ~y
            fn = idx & ~p & y
            print(
                tag,
                "accuracy %.2f" % (100 * (p[idx] == y[idx]).mean()),
                "tp tn fp fn",
                sum(idx & p & y),
                sum(idx & ~p & ~y),
                sum(fp),
                sum(fn),
            )
            print("False alarms", Counter(m[fp, 3].tolist()), "misses", Counter(m[fn, 0].tolist()))


if __name__ == "__main__":
    if "--verify" in sys.argv:
        verify()
    controls()
    dev = load("development")[2]
    for name in ("reference", "external", "confirmation"):
        evaluate(name, dev)
        dev = np.concatenate((dev, load(name)[2]))
