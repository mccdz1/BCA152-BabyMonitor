"""Rebuild 48 UJM cries and 96 LibriSpeech utterances for evaluation.

Run python3 prepare_test.py DIRECTORY. Keep prepare_ujm.py alongside this script.
Requires curl, Python 3.8+ and FFmpeg. Only public WAVs and speech excerpts.
"""

import argparse
import concurrent.futures
import csv
import hashlib
import re
import subprocess
import tarfile
import wave
from pathlib import Path

if __package__:
    from .prepare_ujm import main as make_cries
else:
    from prepare_ujm import main as make_cries

EXCLUDED = {198, 3436, 5703}
SPLITS = ["dev-clean", "dev-other", "test-clean", "test-other"]
RANGE_LEN = 48000000


def score(key):
    return hashlib.sha256(("lab6-lock-v1:" + key).encode()).hexdigest()


def select(base, split):
    path = base / "parts" / (split + ".tar.gz")
    if not path.exists():
        url = "https://www.openslr.org/resources/12/" + path.name
        part = path.with_suffix(".part")
        subprocess.run(
            [
                "curl",
                "-fsSL",
                "--retry",
                "2",
                "--max-time",
                "300",
                "--max-filesize",
                str(RANGE_LEN),
                "-r",
                f"0-{RANGE_LEN - 1}",
                url,
                "-o",
                str(part),
            ],
            check=True,
        )
        part.replace(path)
    if (
        path.stat().st_size != RANGE_LEN
        or hashlib.sha256(path.read_bytes()).hexdigest() != PIN[split]
    ):
        raise ValueError("Unexpected archive prefix")
    eligible = {}
    try:
        with tarfile.open(path, mode="r|gz") as archive:
            for item in archive:
                if not item.isfile() or not item.name.endswith(".flac"):
                    continue
                name = item.name.split("/")[-1][:-5]
                if not re.fullmatch(r"[0-9]+-[0-9]+-[0-9]+", name):
                    raise ValueError("Bad audio ID")
                spk = int(name.split("-")[0])
                if spk in EXCLUDED:
                    continue
                data = archive.extractfile(item).read()
                if data[:4] != b"fLaC":
                    raise ValueError("Bad FLAC header")
                info = int.from_bytes(data[18:26], "big")
                rate = info >> 44
                channels = 1 + ((info >> 41) & 7)
                frames = info & ((1 << 36) - 1)
                if rate != 16000 or channels != 1:
                    raise ValueError("Unexpected speech format")
                if frames < 80000:
                    continue
                eligible.setdefault(spk, []).append((name, frames, data))
    except tarfile.ReadError as exc:
        # The last entry in a verified prefix is usually incomplete. It is excluded.
        if "unexpected end of data" not in str(exc):
            raise
    for group in eligible.values():
        group.sort(key=lambda t: score(t[0]), reverse=True)
    count = 0
    while count < 24:
        progress = False
        for spk in sorted(eligible, key=lambda n: score(str(n))):
            if not eligible[spk]:
                continue
            yield (split, spk, *eligible[spk].pop())
            count += 1
            progress = True
            if count == 24:
                return
        if not progress:
            raise ValueError("Insufficient samples")


def speech(base, job):
    split, spk, name, frames, data = job
    start = (frames - 80000) // 2
    out = "speech/" + name + ".wav"
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-y",
            "-i",
            "pipe:0",
            "-map_metadata",
            "-1",
            "-af",
            f"atrim=start_sample={start}:end_sample={start + 80000},asetpts=PTS-STARTPTS",
            "-ar",
            "16000",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(base / out),
        ],
        input=data,
        check=True,
    )
    with wave.open(str(base / out), "rb") as w:
        if (w.getnframes(), w.getframerate(), w.getnchannels(), w.getsampwidth()) != (
            80000,
            16000,
            1,
            2,
        ):
            raise ValueError("Invalid conversion")
        digest = hashlib.sha256(w.readframes(80000)).hexdigest()
    return {
        "path": out,
        "group": f"libri-{spk}",
        "category": "speech",
        "source": "LibriSpeech",
        "label": "noise",
        "source_group": f"libri-{spk}",
        "fold": "external",
        "filename": name + ".wav",
        "audio_id": f"{split}/{name}",
        "license": "https://creativecommons.org/licenses/by/4.0/",
        "provenance": "https://www.openslr.org/12",
        "credit": "Panayotov et al. (2015)",
        "crop_start_sample": start,
        "source_rate": 16000,
        "pcm16_sha256": digest,
    }


PIN = {
    "test-clean": "a00f85f2d70c7436f12a531928357ebe6f86a4f470e8a4097246acb5becc2ea4",
    "test-other": "0c849ec5e52f9632c15d0f9ee0805aa0df9087a090b682a2b5e97930c2d8d6e6",
    "dev-other": "2e3d939b73f4a36dba554409ea49e0f88ee987726bc3b08d065d7008d4b5f82c",
    "dev-clean": "2398bf4c94a0ac9c1f80eeb971780efd9b096d3192b9ab54d9c1317a93eb05b8",
}


def main(base):
    for sub in ("speech", "parts"):
        (base / sub).mkdir(parents=True, exist_ok=True)
    jobs = [row for split in SPLITS for row in select(base, split)]
    if len({job[1] for job in jobs}) != 23 or len(jobs) != 96:
        raise ValueError("Unexpected number of speech samples or speakers")
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        replies = [pool.submit(speech, base, job) for job in jobs]
        speech_rows = [x.result() for x in replies]
    make_cries(base / "ujm")
    records = []
    with (base / "ujm/manifest.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            group = r["source_group"]
            records.append(
                {
                    "path": "ujm/" + r["path"],
                    "group": group,
                    "category": "crying_baby",
                    "source": "BABYCRY-UJM-AXA",
                    "label": "crying",
                    "source_group": group,
                    "fold": "external",
                    "filename": r["filename"],
                    "audio_id": group,
                    "license": r["license"],
                    "provenance": r["provenance"],
                    "credit": r["credit"],
                    "crop_start_sample": r["crop_start_sample_44100"],
                    "source_rate": 44100,
                    "pcm16_sha256": r["pcm16_sha256"],
                }
            )
    records += speech_rows
    if len(records) != 144 or len({r["pcm16_sha256"] for r in records}) != 144:
        raise ValueError("Wrong count or duplicate PCM")
    with (base / "manifest.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=records[0].keys())
        w.writeheader()
        w.writerows(records)
    print("144 unique recordings")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    main(p.parse_args().directory)
