"""Load public audio for a private classroom experiment, with recording-group splits."""

import csv
import hashlib
import io
import math
import subprocess
import tarfile
import zipfile
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

ROOT = Path(__file__).resolve().parents[2]
ESC = ROOT / ".pio/eval-corpus"
EXTRA = ROOT / ".pio/extra"
HERE = Path(__file__).resolve().parent
RATE = 16000


def fetch(dest, url, digest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        subprocess.run(
            ["curl", "-fsSL", "--retry", "2", "--max-time", "180", url, "-o", str(dest)], check=True
        )
    if hashlib.sha256(dest.read_bytes()).hexdigest() != digest:
        raise ValueError("Check download and revision: " + str(dest))


def split(group):
    return 1 + int(hashlib.sha256(group.encode()).hexdigest()[:8], 16) % 5


def read(file):
    a, rate = sf.read(file, dtype="float32")
    if a.ndim > 1:
        a = a.mean(axis=1)
    if rate != RATE:
        g = math.gcd(RATE, rate)
        a = resample_poly(a, RATE // g, rate // g)
    return np.clip(np.round(a * 32768), -32768, 32767).astype(np.int16)


def data(holdout):
    # Group all excerpts of one source together. Folds 1–2 train, 3 tune, 4–5 final.
    with (ESC / "manifest_all.csv").open() as f:
        for r in csv.DictReader(f):
            fold = int(r["fold"])
            if (fold >= 4) == holdout:
                yield (
                    "esc",
                    r["filename"],
                    r["source_group"],
                    r["category"],
                    fold,
                    read(ESC / r["path"]),
                )
    fetch(
        EXTRA / "cries.zip",
        "https://codeload.github.com/gveres/donateacry-corpus/zip/refs/heads/master",
        "f2809440db412e3348438d3c405fa37c2521b53ccfa4efee07f5c7564f7ed62c",
    )
    with zipfile.ZipFile(EXTRA / "cries.zip") as z:
        for n in sorted(z.namelist()):
            if not n.endswith(".wav"):
                continue
            # Strip the contributor metadata. Keep all samples from each app install together.
            group = hashlib.sha256(Path(n).name[:36].lower().encode()).hexdigest()[:16]
            fold = split(group)
            if (fold >= 4) == holdout:
                a = read(io.BytesIO(z.read(n)))
                i = (len(a) - 5 * RATE) // 2
                yield (
                    "donate",
                    hashlib.sha256(n.encode()).hexdigest()[:16],
                    group,
                    "crying_baby",
                    fold,
                    a[i : i + 5 * RATE],
                )
    if not holdout:
        # Extra hard negatives at the same sample rate as Donate-a-Cry.
        fetch(
            EXTRA / "digits.zip",
            "https://codeload.github.com/Jakobovski/free-spoken-digit-dataset/zip/refs/tags/v1.0.10",
            "c680098f5d2355ba7cc4bd8b0ca9e0a24c00ebe3b4c552208889a4d28d4fbc2b",
        )
        with zipfile.ZipFile(EXTRA / "digits.zip") as z:
            rng = np.random.default_rng(104)
            for j, speaker in enumerate(
                ("george", "jackson", "lucas", "nicolas", "theo", "yweweler")
            ):
                names = sorted(
                    n for n in z.namelist() if "_" + speaker + "_" in n and n.endswith(".wav")
                )
                rng.shuffle(names)
                for i in range(16):
                    parts = []
                    length = 0
                    while length < 5 * RATE:
                        a = read(io.BytesIO(z.read(names.pop())))
                        gap = np.zeros(int(rng.integers(500, 2800)), dtype=np.int16)
                        parts.extend((a, gap))
                        length += len(a) + len(gap)
                    yield (
                        "digits",
                        speaker + str(i),
                        speaker,
                        "speech",
                        1 + j % 3,
                        np.concatenate(parts)[: 5 * RATE],
                    )
        return
    fetch(
        EXTRA / "yesno.tgz",
        "https://www.openslr.org/resources/1/waves_yesno.tar.gz",
        "c3f49e0cca421f96b75b41640749167b52118f232498667ca7a5f9416aef8e73",
    )
    with tarfile.open(EXTRA / "yesno.tgz") as z:
        for item in z:
            if item.name.endswith(".wav"):
                a = read(io.BytesIO(z.extractfile(item).read()))
                if len(a) >= 5 * RATE:
                    yield ("yesno", Path(item.name).name, "speaker1", "speech", 5, a[: 5 * RATE])
    for line in (HERE / "examples.sha256").read_text().splitlines():
        path, digest = line.split()
        file = EXTRA / "examples" / path
        fetch(file, "https://librosa.org/data/audio/" + path, digest)
        if path.endswith(".ogg"):
            a = read(file)
            category = "speech" if path.startswith(("198-", "3436-", "5703-")) else "music"
            for i in range(min(4, len(a) // (5 * RATE))):
                yield (
                    "examples",
                    path + "_" + str(i),
                    path,
                    category,
                    5,
                    a[i * 5 * RATE : (i + 1) * 5 * RATE],
                )


def mixture(a, b, rng, snr):
    # Add real background and one early reflection at variable mic levels.
    def unit(x):
        x = x.astype(np.float32)
        return (x - x.mean()) / max(1, float(x.std()))

    x = unit(a)
    delay = int(rng.integers(100, 720))
    x[delay:] += 0.35 * x[:-delay]
    x += unit(b) * 10 ** (-snr / 20)
    return np.clip(x * rng.uniform(450, 2200), -32768, 32767).astype(np.int16)
