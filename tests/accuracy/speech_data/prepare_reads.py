"""Recreate LibriSpeech training audio. See READS.md for source credits."""

import concurrent.futures as cf
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
import tarfile
from collections import Counter, defaultdict
from pathlib import Path

import soundfile as sf

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / ".pio/readsdev"
CACHE = OUT / "flacs"
CACHE.mkdir(exist_ok=True, parents=True)
(OUT / "wav16").mkdir(exist_ok=True)
EXCLUDED = {
    198,
    3436,
    5703,
    116,
    1320,
    1651,
    1686,
    1988,
    2035,
    2086,
    2094,
    2277,
    260,
    3080,
    3660,
    4198,
    5639,
    6455,
    6930,
    7018,
    7729,
    777,
    7902,
    7976,
    8280,
    8288,
}
URL = "https://dl.fbaipublicfiles.com/librilight/data/librispeech_finetuning.tgz"
VERSION = "71cacbfb7e2354c4226d01e70d77d5fca3d04ba1"


def sha(a):
    return hashlib.sha256(a).hexdigest()


def fetch(url, path, extra=()):
    if path.exists():
        return
    tmp = path.with_suffix(".part")
    subprocess.run(
        ["curl", "-fsSL", "--retry", "2", "--max-time", "120", *extra, "-o", str(tmp), url],
        check=True,
    )
    tmp.replace(path)


def good(data):
    a, rate = sf.read(io.BytesIO(data), dtype="int16")
    assert a.ndim == 1 and rate == 16000
    if len(a) < 80000:
        return None
    start = (len(a) - 80000) // 2
    x = a[start : start + 80000]
    # Reject sparse audio using both 1 s and 100 ms levels.
    rms = x.reshape(50, 1600).std(axis=1)
    if (rms > max(10, 0.04 * rms.max())).sum() < 32 or min(x.reshape(5, -1).std(axis=1)) < 10:
        return None
    return x, start, sha(data)


def extra(job):
    split, offset = job
    config = "other" if split == 500 else "clean"
    url = (
        "https://datasets-server.huggingface.co/rows?dataset=openslr%2Flibrispeech_asr&config="
        + config
        + "&split=train."
        + str(split)
        + "&offset="
        + str(offset)
        + "&length=10"
    )
    b = subprocess.check_output(["curl", "-fsSL", "--retry", "2", "--max-time", "30", url])
    rows = [r["row"] for r in json.loads(b)["rows"]]
    speaker = rows[0]["speaker_id"]
    assert speaker not in EXCLUDED
    clips = []
    for r in rows:
        if r["speaker_id"] != speaker:
            continue
        name = r["id"]
        src = r["audio"][0]["src"]
        assert src.startswith(
            "https://datasets-server.huggingface.co/cached-assets/openslr/librispeech_asr/--/"
            + VERSION
            + "/--/"
        ) and re.fullmatch("[0-9]+-[0-9]+-[0-9]+", name)
        file = CACHE / (name + ".flac")
        fetch(src, file, ["--max-filesize", "1500000"])
        result = good(file.read_bytes())
        if result:
            clips.append((f"{config}/train.{split}/{name}.flac", *result))
        if len(clips) == 5:
            break
    print("reader", speaker, len(clips), flush=True)
    return speaker, clips


def prefix_data():
    path = OUT / "training.tgz"
    fetch(URL, path, ["-r", "0-149999999", "--max-filesize", "150000000"])
    assert (
        sha(path.read_bytes()) == "fef6115a3ceb77432b5db17679996fd2ea978be83f419a593125d772fb618515"
    )
    samples = defaultdict(list)
    try:
        with tarfile.open(path, mode="r|gz") as archive:
            for member in archive:
                if not member.isfile() or not member.name.endswith(".flac"):
                    continue
                assert member.name.startswith("librispeech_finetuning/9h/clean/")
                reader = int(member.name.split("/")[3])
                if reader in EXCLUDED or len(samples[reader]) >= 5:
                    continue
                result = good(archive.extractfile(member).read())
                if result:
                    samples[reader].append((member.name, *result))
    except tarfile.ReadError as e:
        if "unexpected end of data" not in str(e):
            raise
    assert len(samples) == 7
    return samples


def main():
    groups = prefix_data()
    jobs = [
        (s, 500 + i * 1600)
        for s, n in [(500, 15), (100, 9)]
        for i in range(n)
        if i != 5 or s != 100
    ]
    with cf.ThreadPoolExecutor(max_workers=6) as pool:
        for reader, clips in pool.map(extra, jobs):
            if len(groups) < 30 and len(clips) == 5 and reader not in groups:
                groups[reader] = clips
    assert len(groups) == 30 and not set(groups) & EXCLUDED
    test = OUT.parent / "speechtest/manifest.csv"
    if test.exists():
        with test.open() as f:
            speakers = {
                int(r["group"].split("-")[-1])
                for r in csv.DictReader(f)
                if r["source"] == "LibriSpeech"
            }
            assert not speakers & set(groups)
    rows = []
    for i, (reader, clips) in enumerate(groups.items()):
        for name, x, start, digest in clips:
            path = "wav16/" + Path(name).stem + ".wav"
            sf.write(OUT / path, x, 16000, subtype="PCM_16")
            rows.append(
                {
                    "path": path,
                    "group": f"libri-{reader}",
                    "category": "speech",
                    "source": "LibriSpeech",
                    "fold": 1 + i % 3,
                    "filenames": name,
                    "source_sha256": digest,
                    "start_16k": start,
                    "pcm16_sha256": sha(x.tobytes()),
                }
            )
    assert len({r["pcm16_sha256"] for r in rows}) == len(rows) == 150
    assert (
        sha("".join(r["pcm16_sha256"] for r in rows).encode())
        == "467b2d746dd01f2c4902519c365264d1928bf0ec003390acbafdea26a3f31891"
    )
    with (OUT / "manifest.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("Total", len(rows), "clips", len(groups), "readers", Counter(r["fold"] for r in rows))


if __name__ == "__main__":
    main()
