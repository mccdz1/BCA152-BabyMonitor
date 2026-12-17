"""Exercise both alert paths using the exact firmware scorer and mock publishes."""

import csv
import ctypes as ct
import sys
from collections import Counter

import numpy as np
from audio_pairs import CACHE, load
from dataset import HERE
from evaluate_pairs import controls, new, ptr, replay

new.speech_threshold.restype = ct.c_float
new.room_threshold.restype = ct.c_float


def compare(split, seen, verify):
    x, s, m = load(split)
    groups = set(m[:, 2])
    assert groups.isdisjoint(seen), groups & seen
    seen.update(groups)
    _, old, w, p = replay(x, s)
    margins = np.zeros_like(p)
    local = np.zeros_like(p)
    posted = np.zeros(len(m), int)
    for i in range(len(m)):
        win = np.zeros(5, np.float32)
        pair = np.zeros_like(win)
        posted[i] = new.replay_speech(
            ptr(x[i]), ptr(s[i]), ptr(win), ptr(pair), ptr(margins[i]), ptr(local[i])
        )
        assert np.array_equal(win, w[i]) and np.array_equal(pair, p[i])
    assert np.isfinite(margins).all()
    hits = p >= new.cry_threshold()
    assert np.isfinite(local).all()
    passed = hits & (margins >= new.speech_threshold())
    accept = passed & (local >= new.room_threshold())
    assert np.array_equal(posted, accept.any(1))
    if verify:
        from train_speech import CUTOFF, describe

        model = np.load(CACHE / "speech.npz")
        expected = describe(x, s) @ model["coef"] + model["b"]
        keep = hits[:, 1:]
        np.testing.assert_allclose(expected[keep], margins[:, 1:][keep], atol=0.001)
        assert np.array_equal((expected >= CUTOFF) & keep, passed[:, 1:])
        import re

        header = (HERE.parent.parent / "src/room_weights.h").read_text()
        ints = re.findall(r"(-?[0-9]+[.][0-9]+(?:e[-+][0-9]+)?)f", header)
        bias, threshold, *weights = map(float, ints)
        assert len(weights) == 285 and threshold == new.room_threshold()
        expected_local = describe(x, s) @ np.array(weights) + bias
        np.testing.assert_allclose(expected_local[keep], local[:, 1:][keep], atol=0.001)
        assert np.array_equal(
            (expected_local >= threshold) & passed[:, 1:], accept[:, 1:]
        )
    updated = posted.astype(bool)
    previous = HERE / (split + "_results.csv")
    if split in ("reference", "external", "confirmation"):
        with previous.open() as f:
            rows = list(csv.DictReader(f))
        assert np.array_equal(old, [int(r["updated"]) for r in rows])
        assert np.array_equal(m[:, 1], [r["clip"] for r in rows])
    with (HERE / ("speech_" + split + ".csv")).open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "source",
                "clip",
                "group",
                "category",
                "fold",
                "variant",
                "before",
                "after",
                "pair_scores",
                "margins_on_candidates",
                "room_margins_on_candidates",
            ]
        )
        for i, row in enumerate(m):
            writer.writerow(
                [
                    *row,
                    int(old[i]),
                    posted[i],
                    " ".join(f"{z:.5f}" for z in p[i, 1:]),
                    " ".join(
                        f"{z:.5f}" if hit else "-"
                        for hit, z in zip(hits[i, 1:], margins[i, 1:])
                    ),
                    " ".join(
                        f"{z:.5f}" if hit else "-"
                        for hit, z in zip(hits[i, 1:], local[i, 1:])
                    ),
                ]
            )
    y = m[:, 3] == "crying_baby"
    for variant in np.unique(m[:, 5]):
        where = m[:, 5] == variant
        print(
            split,
            variant,
            "clips",
            where.sum(),
            "cries",
            sum(y & where),
            "groups",
            len(set(m[where, 2])),
        )
        for tag, z in [("old", old), ("new", updated)]:
            print(
                tag,
                "accuracy %.2f" % (100 * (y[where] == z[where]).mean()),
                "miss",
                sum(y & ~z & where),
                "FP",
                sum(~y & z & where),
                "speech",
                sum(where & (m[:, 3] == "speech") & z),
            )
        lost = y & where & old & ~updated
        print(
            "Newly missed",
            sum(lost),
            "filtered",
            Counter(m[where & old & ~updated, 3].tolist()),
            "detected later",
            sum(where & y & updated & (accept.argmax(1) > hits.argmax(1))),
        )
    return sum(y & old & ~updated)


if __name__ == "__main__":
    controls()
    seen = set(load("development")[2][:, 2]) | set(load("speechdev")[2][:, 2])
    seen.update(load("readsdev")[2][:, 2])
    names = ["reference", "external", "confirmation", "speechtest", "final_speech"]
    lost = sum(compare(name, seen, "--verify" in sys.argv) for name in names)
    assert lost == 0, f"Added misses on {lost} clips"
