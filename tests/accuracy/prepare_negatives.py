"""Vocal challenge with separate laughter development data, selected before scoring."""

import concurrent.futures
import csv
import hashlib
import io
import struct
import subprocess
import sys
import zipfile
import zlib
from collections import Counter
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

BASE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
CACHE = BASE / "cache"
ARCHIVE = {
    "song": (
        "https://zenodo.org/records/1188976/files/Audio_Song_Actors_01-24.zip?download=1",
        225386731,
        225505317,
        "83b568bc874028afa29d91d4f782adaa08ac8e84a5c923593bcd09348fd6de1a",
    ),
    "speech": (
        "https://zenodo.org/records/1188976/files/Audio_Speech_Actors_01-24.zip?download=1",
        208300267,
        208468073,
        "d6a74c59113d37f32928f4905ad2a3876cf74157cd99048117ae0352eb75105d",
    ),
    "vocal": (
        "https://www.dropbox.com/s/c5ace70qh1vbyzb/vs_release_16k.zip?dl=1",
        1778671610,
        1783406544,
        "fa43b36680ce26bf14ce1d85c2d294dc5d141edc2d03078b397aaf50e45a3856",
    ),
}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def get_slice(archive, start, end, path):
    if not path.exists():
        tmp = path.with_suffix(".part")
        subprocess.run(
            [
                "curl",
                "-fsSL",
                "--connect-timeout",
                "12",
                "--max-time",
                "40",
                "--max-filesize",
                str(end - start),
                "--retry",
                "2",
                "--range",
                f"{start}-{end - 1}",
                ARCHIVE[archive][0],
                "-o",
                str(tmp),
            ],
            check=True,
        )
        assert tmp.stat().st_size == end - start, "incomplete download"
        tmp.replace(path)
    return path.read_bytes()


def select(archive, excluded=None):
    _, pos, size, digest = ARCHIVE[archive]
    cdir = get_slice(archive, pos, size, CACHE / (archive + ".cdir"))
    assert sha(cdir) == digest
    with zipfile.ZipFile(io.BytesIO(cdir)) as z:
        files = [
            i
            for i in z.infolist()
            if i.filename.endswith(".wav")
            and "__MACOSX" not in i.filename
            and i.file_size >= (160044 if archive == "vocal" else 481000)
        ]
    files.sort(key=lambda i: sha(("Lab6-vocal-challenge-1/" + i.filename).encode()))
    seen = set(excluded or [])
    remaining = (
        Counter(laughter=72)
        if excluded
        else Counter(laughter=24, cough=4, sneeze=4, sigh=4, throatclearing=4)
    )
    for i in files:
        fname = Path(i.filename).stem
        if archive == "vocal":
            speaker, _, label = fname.split("_")
            group = "vs-" + sha(speaker.encode())[:12]
            if remaining[label] == 0 or group in seen:
                continue
            remaining[label] -= 1
        else:
            label = archive
            group = "ravdess-" + fname.split("-")[-1]
            if group in seen:
                continue
        seen.add(group)
        yield archive, label, group, i


def create(job):
    archive, label, group, i = job
    name = label + "-" + group
    offset = ARCHIVE[archive][1] + i.header_offset
    compressed = get_slice(
        archive, offset, offset + 512 + i.compress_size, CACHE / (name + ".zipdata")
    )
    assert compressed.startswith(b"PK\x03\x04")
    fn, ex = struct.unpack_from("<HH", compressed, 26)
    assert compressed[30 : 30 + fn].decode() == i.filename
    raw = compressed[30 + fn + ex : 30 + fn + ex + i.compress_size]
    assert i.compress_type in (0, 8)
    if i.compress_type == 8:
        raw = zlib.decompress(raw, -15)
    assert len(raw) == i.file_size and zlib.crc32(raw) == i.CRC
    pcm, rate = sf.read(io.BytesIO(raw), dtype="float32")
    assert rate in (16000, 48000)
    if pcm.ndim == 2:
        pcm = pcm.mean(axis=1)
    assert len(pcm) > rate and pcm.ndim == 1
    start = (len(pcm) - rate * 5) // 2
    if start < 0:
        window = np.pad(pcm, (-start, rate * 5 + start - len(pcm)))
    else:
        window = pcm[start : start + rate * 5]
    if rate > 16000:
        window = resample_poly(window, 1, 3)
    data = np.round(32768 * window).clip(-32768, 32767).astype("<i2")
    assert len(data) == 80000 and data.std() > 0
    return {
        "path": "wav16/" + name + ".wav",
        "group": group,
        "category": label,
        "source": "VocalSound" if archive == "vocal" else "RAVDESS",
        "filename": i.filename,
        "source_rate": rate,
        "start_frame": start,
        "frame_count": len(pcm),
        "raw_sha256": sha(raw),
        "pcm16_sha256": sha(data.tobytes()),
    }, data


def prepare(jobs, dest, count):
    (dest / "wav16").mkdir(parents=True, exist_ok=True)
    print("Target:", Counter(t[1] for t in jobs), flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        results = []
        for row, data in pool.map(create, jobs):
            sf.write(dest / row["path"], data, 16000, subtype="PCM_16")
            results.append(row)
    assert len({r["pcm16_sha256"] for r in results}) == len(results) == count
    with (dest / "manifest.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)
    print(len(results), "clips;", len({r["group"] for r in results}), "speaker groups")


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    jobs = [r for key in ["speech", "song", "vocal"] for r in select(key)]
    dev = list(select("vocal", {j[2] for j in jobs}))
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(prepare, dev, BASE.parent / "laughtrain", 72)
        second = pool.submit(prepare, jobs, BASE, 78)
        first.result()
        second.result()


if __name__ == "__main__":
    main()
