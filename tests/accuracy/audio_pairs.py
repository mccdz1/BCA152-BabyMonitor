"""Extract 1 s windows with the exact C features used by Lab 6."""

import csv
import ctypes as ct
import sys
from pathlib import Path

import dataset as ds
import numpy as np
from features import lib

CACHE = ds.ROOT / ".pio" / "pairs"
CACHE.mkdir(parents=True, exist_ok=True)
lib.sound_features.restype = None


def extract(pcm):
    assert pcm.shape == (80000,) and pcm.dtype == np.int16
    pcm = np.ascontiguousarray(pcm)
    rows = np.empty((5, 66), np.float32)
    bands = np.empty((5, 31, 32), np.float32)
    for samples, row, energy in zip(pcm.reshape(5, 16000), rows, bands):
        cry, noise = ct.c_float(), ct.c_float()
        p = ct.c_void_p(samples.ctypes.data)
        if lib.classify_audio(p, ct.byref(cry), ct.byref(noise)) != 0:
            raise RuntimeError("EI inference failed")
        lib.sound_features(p, cry, ct.c_void_p(row.ctypes.data), ct.c_void_p(energy.ctypes.data))
        row[65] = samples.std()
    assert np.isfinite(rows).all() and np.isfinite(bands).all()
    return rows, bands


def additional(folder):
    base = ds.ROOT / ".pio" / folder
    with (base / "manifest.csv").open() as f:
        for i, r in enumerate(csv.DictReader(f)):
            group = r.get("source_group") or r["group"]
            fold = i % 3 + 1 if folder == "laughtrain" else 6
            yield (
                r.get("source", "UJM"),
                Path(r["path"]).stem,
                group,
                r["category"],
                fold,
                ds.read(base / r["path"]),
            )


def records(split):
    if split in ("external", "confirmation"):
        paths = (
            ["independent", "negatives"]
            if split == "external"
            else ["confirm_cry", "confirm_noise"]
        )
        for name in paths:
            for *meta, a in additional(name):
                yield a, (*meta, "original")
        return
    hold = split == "reference"
    base = list(ds.data(hold))
    if not hold:
        base += list(additional("laughtrain"))
    noise = {
        i: [
            r
            for r in base
            if r[4] == i and r[3] in ("rain", "vacuum_cleaner", "engine", "breathing")
        ]
        for i in range(1, 6)
    }
    rng = np.random.default_rng(613 + hold)
    for src, ident, group, label, fold, a in base:
        yield a, (src, ident, group, label, fold, "original")
        choices = noise[fold]
        b = choices[rng.integers(len(choices))]
        while b[2] == group:
            b = choices[rng.integers(len(choices))]
        yield (
            ds.mixture(a, b[-1], rng, 10 if hold or fold == 3 else rng.uniform(4, 20)),
            (src, ident, group, label, fold, "mixed"),
        )


def generate(split):
    assert split in ["development", "reference", "external", "confirmation"]
    x = []
    s = []
    m = []
    for pcm, row in records(split):
        f, b = extract(pcm)
        x.append(f)
        s.append(b)
        m.append(row)
    np.savez(CACHE / (split + ".npz"), x=x, s=s, m=m)
    print(split, len(m), "clips including mixes")


def load(split):
    d = np.load(CACHE / (split + ".npz"))
    return d["x"], d["s"], d["m"]


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        generate(arg)
