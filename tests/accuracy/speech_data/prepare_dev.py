"""Rebuild 201 speech development clips from CREMA-D and VCTK.

Run python3 prepare_dev.py DIRECTORY. The output directory holds raw downloads
in cache/, 16 kHz mono WAV files in wav16/ and one manifest.csv.
See CREDITS.md for dependencies and reuse terms.
"""

import argparse
import concurrent.futures as cf
import csv
import hashlib
import io
import json
import struct
import subprocess
import zipfile
import zlib
from collections import Counter, defaultdict
from functools import partial
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

CM = "https://media.githubusercontent.com/media/CheyneyComputerScience/CREMA-D/1658cd342dff90010aa843eaeebd53610a08b1dc/AudioWAV/"
METADATA = "https://api.github.com/repos/CheyneyComputerScience/CREMA-D/git/trees/387d831b6b63df157bef95de05ec61dbffc95da3"
VCTK = "https://datashare.ed.ac.uk/server/api/core/bitstreams/535f4286-e54c-4038-838c-a02285e32cb2/content"
POS = 11734391133


def digest(x):
    return hashlib.sha256(x).hexdigest()


def order(x):
    return digest(("Lab6-speech-v1/" + x).encode())


def get(base, name, url, start=0, size=3000000):
    path = base / "cache" / name
    if not path.exists():
        part = path.with_suffix(".part")
        extra = ["--range", f"{start}-{start + size - 1}"] if start else []
        subprocess.run(
            [
                "curl",
                "-fsSL",
                "--connect-timeout",
                "10",
                "--max-time",
                "60",
                "--retry",
                "2",
                "--max-filesize",
                str(size),
                *extra,
                url,
                "-o",
                str(part),
            ],
            check=True,
        )
        if start:
            assert part.stat().st_size == size
        part.replace(path)
    return path.read_bytes()


def crema_jobs(base):
    items = json.loads(get(base, "crema.json", METADATA))["tree"]
    assert len(items) == 7442
    pools = defaultdict(lambda: defaultdict(list))
    for item in items:
        name = item["path"]
        if name.startswith("1076_MTI_SAD_"):
            continue
        speaker, _phrase, style, _level = name.split("_")
        pools[speaker][style].append(name)
    for ix, speaker in enumerate(sorted(pools, key=order)):
        # Distinct sentence and expression within each set of three utterances.
        choices = pools[speaker]
        styles = ["HAP", "ANG", "SAD", "FEA", "NEU", "DIS"]
        used = set()
        names = []
        for j in range(3):
            style = styles[(ix + j * 2) % 6]
            name = next(
                n for n in sorted(choices[style], key=order) if n[5:8] not in used
            )
            names.append(name)
            used.add(name[5:8])
        yield ix % 3 + 1, "CREMA-D", "crema-" + speaker, names


def crema_audio(base, name):
    raw = get(base, name, CM + name)
    x, sr = sf.read(io.BytesIO(raw), dtype="float32")
    assert sr == 16000 and x.ndim == 1 and x.std() > 0
    return x, digest(raw)


def vctk_jobs(base):
    directory = get(base, "vctk.cdir", VCTK, POS, 12911844)
    assert (
        digest(directory)
        == "ff07294e20e89207c2620a5fb0ce8a404478268b80788ce29c6c9837ce2fafac"
    )
    voices = defaultdict(list)
    with zipfile.ZipFile(io.BytesIO(directory)) as z:
        for i in z.infolist():
            if i.filename.endswith("mic1.flac"):
                speaker = Path(i.filename).parent.name
                voices[speaker].append(i)
    assert len(voices) == 110
    for ix, speaker in enumerate(sorted(voices, key=order)):
        choices = sorted(
            voices[speaker], key=lambda i: (-i.file_size, order(i.filename))
        )
        yield ix % 3 + 1, "VCTK", "vctk-" + speaker, choices[:3]


def vctk_audio(base, i):
    offset = POS + i.header_offset
    data = get(
        base, Path(i.filename).stem + ".zipdata", VCTK, offset, i.compress_size + 256
    )
    assert data.startswith(b"PK\x03\x04")
    fn, ex = struct.unpack_from("<HH", data, 26)
    assert data[30 : 30 + fn].decode() == i.filename and i.compress_type == 8
    start = 30 + fn + ex
    raw = zlib.decompress(data[start : start + i.compress_size], -15)
    assert len(raw) == i.file_size and zlib.crc32(raw) == i.CRC
    pcm, rate = sf.read(io.BytesIO(raw), dtype="float32")
    assert rate == 48000 and pcm.ndim == 1 and pcm.std() > 0
    return resample_poly(pcm, 1, 3), digest(raw)


def create(base, job):
    fold, source, group, items = job
    names = []
    frames = []
    hashes = []
    for item in items:
        if source == "VCTK":
            audio, sha = vctk_audio(base, item)
            names.append(item.filename)
        else:
            audio, sha = crema_audio(base, item)
            names.append(item)
        frames.append(audio)
        hashes.append(sha)
        if source == "VCTK" and sum(map(len, frames)) >= 80000:
            break
    x = np.concatenate(frames)
    # Many VCTK speakers read the same paragraph. Vary the start by speaker so
    # the development windows cover its different phrases.
    start = (len(x) - 80000) // 2
    if source == "VCTK" and start > 0:
        start = int(order("offset/" + group)[:12], 16) % (len(x) - 80000 + 1)
    assert start >= 0, (group, len(x))
    data = np.rint(x[start : start + 80000] * 32768).clip(-32768, 32767).astype("<i2")
    assert len(data) == 80000 and data.std() > 0
    path = "wav16/" + group + ".wav"
    sf.write(base / path, data, 16000, subtype="PCM_16")
    return {
        "path": path,
        "group": group,
        "category": "speech",
        "source": source,
        "fold": fold,
        "filenames": "|".join(names),
        "source_sha256": "|".join(hashes),
        "start_16k": start,
        "pcm16_sha256": digest(data.tobytes()),
    }


def main(base):
    for sub in ("cache", "wav16"):
        (base / sub).mkdir(parents=True, exist_ok=True)
    jobs = [*vctk_jobs(base), *crema_jobs(base)]
    with cf.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(partial(create, base), jobs))
    assert (
        len({r["group"] for r in results})
        == len({r["pcm16_sha256"] for r in results})
        == len(results)
        == 201
    )
    with (base / "manifest.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    print(Counter((r["source"], r["fold"]) for r in results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    main(parser.parse_args().directory)
