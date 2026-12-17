"""Prepare features for speech discrimination. No microphone recording is needed."""

import csv
import hashlib
import sys
from pathlib import Path

import numpy as np
from audio_pairs import CACHE, extract
from dataset import ROOT, data, mixture, read


def clips(name):
    base = ROOT / ".pio" / name
    with (base / "manifest.csv").open() as f:
        for row in csv.DictReader(f):
            pcm = read(base / row["path"])
            assert hashlib.sha256(pcm.tobytes()).hexdigest() == row["pcm16_sha256"]
            yield (
                pcm,
                (
                    row["source"],
                    Path(row["path"]).stem,
                    row["group"],
                    row["category"],
                    row["fold"],
                ),
            )


def records(name):
    rng = np.random.default_rng(6107)
    if name in ("speechdev", "readsdev"):
        backgrounds = {i: [] for i in range(1, 4)}
        for _, _, _, category, fold, a in data(False):
            if category in ("rain", "engine", "breathing", "vacuum_cleaner"):
                backgrounds[fold].append(a)
        for pcm, meta in clips(name):
            yield pcm, (*meta, "original")
            noise = backgrounds[int(meta[4])]
            yield (
                mixture(pcm, noise[rng.integers(len(noise))], rng, rng.uniform(4, 20)),
                (*meta, "mixed"),
            )
    elif name in ("dev_augment", "alt_augment", "dev_overlap"):
        augment = name != "dev_overlap"
        rng = np.random.default_rng(
            {"dev_augment": 6111, "alt_augment": 6234, "dev_overlap": 6013}[name]
        )
        voices = list(clips("readsdev" if name == "alt_augment" else "speechdev"))
        for src, ident, group, category, fold, pcm in data(False):
            if category != "crying_baby":
                continue
            choices = [p for p, meta in voices if meta[4] == str(fold)]
            for level in (-3, 1, 6) if augment else (None,):
                speaker = choices[rng.integers(len(choices))]
                snr = level if augment else rng.uniform(-3, 6)
                yield (
                    mixture(pcm, speaker, rng, snr),
                    (src, ident, group, category, fold, "overlap"),
                )
    elif name in ("speechtest", "final_speech"):
        rows = list(clips(name))
        voices = [pcm for pcm, meta in rows if meta[3] == "speech"]
        rng.shuffle(voices)
        count = 0
        for pcm, meta in rows:
            yield pcm, (*meta, "original")
            if meta[3] == "crying_baby":
                # Stress test. Mix held-out cries with equally loud adult speech.
                yield (
                    mixture(pcm, voices[count % len(voices)], rng, 0),
                    (*meta, "overlap"),
                )
                count += 1
    else:
        raise ValueError(name)


if __name__ == "__main__":
    for name in sys.argv[1:]:
        pairs = [(extract(pcm), meta) for pcm, meta in records(name)]
        features, m = zip(*pairs)
        x, s = zip(*features)
        np.savez(CACHE / (name + ".npz"), x=x, s=s, m=m)
        print(name, len(pairs))
