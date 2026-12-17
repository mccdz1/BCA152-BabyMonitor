"""Independent 64-speaker test. Run after preparing negatives and laughtrain."""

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

BASE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
CACHE = BASE / "cache"
ARCHIVE = {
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


def select(archive, excluded):
    _, pos, size, digest = ARCHIVE[archive]
    cdir = get_slice(archive, pos, size, CACHE / (archive + ".cdir"))
    assert sha(cdir) == digest
    with zipfile.ZipFile(io.BytesIO(cdir)) as z:
        files = [
            i
            for i in z.infolist()
            if i.filename.endswith(".wav")
            and "__MACOSX" not in i.filename
            and i.file_size >= 160044
        ]
    files.sort(key=lambda i: sha(("Lab6-vocal-confirm-2/" + i.filename).encode()))
    seen = set(excluded)
    remaining = Counter(laughter=32, cough=7, sneeze=7, sigh=6, throatclearing=6, sniff=6)
    for i in files:
        speaker, _, label = Path(i.filename).stem.split("_")
        group = "vs-" + sha(speaker.encode())[:12]
        if remaining[label] == 0 or group in seen:
            continue
        remaining[label] -= 1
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
    assert rate == 16000 and len(pcm) >= rate * 5 and pcm.ndim == 1
    start = (len(pcm) - rate * 5) // 2
    window = pcm[start : start + rate * 5]
    data = np.round(32768 * window).clip(-32768, 32767).astype("<i2")
    assert len(data) == 80000 and data.std() > 0
    return {
        "path": "wav16/" + name + ".wav",
        "group": group,
        "category": label,
        "source": "VocalSound",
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
    with concurrent.futures.ThreadPoolExecutor(max_workers=7) as pool:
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
    excluded = set()
    for name in ("negatives", "laughtrain"):
        with (BASE.parent / name / "manifest.csv").open() as f:
            excluded.update(r["group"] for r in csv.DictReader(f) if r["source"] == "VocalSound")
    assert len(excluded) == 112
    jobs = list(select("vocal", excluded))
    assert len(jobs) == len({j[2] for j in jobs}) == 64
    assert not excluded.intersection(j[2] for j in jobs)
    prepare(jobs, BASE, 64)


if __name__ == "__main__":
    main()
