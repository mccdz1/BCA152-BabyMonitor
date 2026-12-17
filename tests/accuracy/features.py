import ctypes as ct
import sys
from collections import Counter

import dataset as ds
import numpy as np

lib = ct.CDLL(
    str(ds.ROOT / ".pio/host" / ("libscore.dylib" if sys.platform == "darwin" else "libscore.so"))
)
lib.acoustic_features.restype = None


def features(pcm):
    assert pcm.flags.c_contiguous and pcm.dtype == np.int16 and pcm.shape == (80000,)
    rows = np.empty((5, 66), np.float32)
    for x, r in zip(pcm.reshape(-1, 16000), rows):
        c, n = ct.c_float(), ct.c_float()
        ptr = ct.c_void_p(x.ctypes.data)
        code = lib.classify_audio(ptr, ct.byref(c), ct.byref(n))
        if code:
            raise RuntimeError(code)
        lib.acoustic_features(ptr, c, ct.c_void_p(r.ctypes.data))
        r[65] = x.std()
    assert np.isfinite(rows).all()
    return rows


def generate(holdout):
    records = list(ds.data(holdout))
    print(Counter((r[0], r[4]) for r in records), flush=True)
    backgrounds = {
        f: [
            r
            for r in records
            if r[4] == f and r[3] in ("rain", "vacuum_cleaner", "engine", "breathing")
        ]
        for f in range(1, 6)
    }
    rng = np.random.default_rng(613 + holdout)
    rows = []
    meta = []
    for src, ident, group, label, fold, a in records:
        for variant in ["original", "mixed"]:
            x = a
            if variant == "mixed":
                choices = backgrounds[fold]
                b = choices[rng.integers(len(choices))]
                while b[2] == group:
                    b = choices[rng.integers(len(choices))]
                x = ds.mixture(a, b[-1], rng, 10 if holdout or fold == 3 else rng.uniform(4, 20))
            rows.append(features(x))
            meta.append((src, ident, group, label, fold, variant))
    np.savez(ds.ROOT / ".pio" / ("holdout.npz" if holdout else "dev.npz"), x=rows, meta=meta)


if __name__ == "__main__":
    generate("--holdout" in sys.argv)
