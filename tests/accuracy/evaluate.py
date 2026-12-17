"""Compare separate 5 s trials using the exported C model and firmware state machine."""

import csv
import ctypes as ct
import sys
from collections import Counter

import numpy as np
from dataset import HERE, ROOT


def adjacent(scores, cutoff):
    high = scores >= cutoff
    return (high[:, 1:] & high[:, :-1]).any(axis=1)


lib = ct.CDLL(
    str(ROOT / ".pio/host" / ("libreplay.dylib" if sys.platform == "darwin" else "libreplay.so"))
)
lib.cry_threshold.restype = ct.c_float
dev = np.load(ROOT / ".pio/dev.npz")
data = np.load(ROOT / ".pio/holdout.npz")
x, m = data["x"], data["meta"]
assert not set(dev["meta"][:, 2]).intersection(m[:, 2])
assert np.all(m[:, 4].astype(int) >= 4)
assert not any(np.isnan(x.ravel()))
scores = np.zeros(x.shape[:2], np.float32)
sent = np.array(
    [lib.replay(ct.c_void_p(a.ctypes.data), ct.c_void_p(b.ctypes.data)) for a, b in zip(x, scores)]
)
assert sent.max() <= 1
assert np.array_equal(sent, adjacent(np.where(x[:, :, 65] > 0, scores, 0), lib.cry_threshold()))
base = np.where(x[:, :, 65] > 0, x[:, :, 0], 0)
methods = {"EI80": adjacent(base, 0.8), "EI90": adjacent(base, 0.9), "combined": sent.astype(bool)}
positive = m[:, 3] == "crying_baby"
with (HERE / "baseline/trials.csv").open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(
        [
            "source",
            "clip",
            "group",
            "category",
            "fold",
            "variant",
            *methods,
            "EI_scores",
            "combined_scores",
        ]
    )
    for i, row in enumerate(m):
        w.writerow(
            [
                *row,
                *(int(p[i]) for p in methods.values()),
                *(" ".join(f"{v:.4f}" for v in a[i]) for a in (base, scores)),
            ]
        )
for variant in ("original", "mixed"):
    mask = m[:, 5] == variant
    print(
        variant,
        "n=",
        mask.sum(),
        "positive",
        positive[mask].sum(),
        "negative",
        (~positive[mask]).sum(),
    )
    for name, pred in methods.items():
        tp = sum(pred & positive & mask)
        tn = sum(~pred & ~positive & mask)
        fp = sum(pred & ~positive & mask)
        fn = sum(~pred & positive & mask)
        print(
            name,
            "TP TN FP FN",
            tp,
            tn,
            fp,
            fn,
            f"accuracy {100 * (tp + tn) / mask.sum():.2f} "
            f"balanced {50 * (tp / (tp + fn) + tn / (tn + fp)):.2f} "
            f"precision {100 * tp / (tp + fp):.2f} recall {100 * tp / (tp + fn):.2f}",
        )
        print("false alarms", dict(Counter(m[mask & pred & ~positive, 3].tolist())))
        print("misses", dict(Counter(m[mask & ~pred & positive, 0].tolist())))
