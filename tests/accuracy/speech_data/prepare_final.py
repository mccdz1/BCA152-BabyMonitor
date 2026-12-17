"""Rebuild a second, disjoint holdout of 48 newborn cries and 96 speech clips.

Run python3 prepare_final.py DIRECTORY alongside prepare_test.py and
prepare_ujm.py. See FINAL_CREDITS.md for sources and exclusions.
"""

import argparse
import concurrent.futures
import csv
from pathlib import Path

if __package__:
    from . import prepare_test as libri
    from . import prepare_ujm as ujm
else:
    import prepare_test as libri
    import prepare_ujm as ujm

PRIOR_READERS = {
    116,
    260,
    777,
    1320,
    1651,
    1686,
    1988,
    2035,
    2086,
    2094,
    2277,
    3080,
    3660,
    4198,
    5639,
    6455,
    6930,
    7018,
    7729,
    7902,
    7976,
    8280,
    8288,
}
PREFIXES = {
    "dev-clean": "0bba7ae80b78d2e09b26554e0f6fd9b095e3f00b2f2604a680dcb3fc4b019460",
    "dev-other": "71bacc4733aa64672410c9652e345f7a156154cf752f70672c69d2ba319a9172",
    "test-clean": "39a6985a3f99ed695027327dc89d10085aad2e4d26787b7d1f4d5854844086a9",
    "test-other": "8666656dd9d76f283cb335518979b888592123b664ae1c6ee162c455df72559d",
}
READERS = 46


def check_disjoint(base, records):
    """Check source groups and PCM hashes against earlier local manifests when available."""
    groups = {r["group"] for r in records}
    if len(groups) != READERS + 48:
        raise ValueError("Unexpected source group count")
    hashes = {r["pcm16_sha256"] for r in records}
    for name in (
        "speechtest",
        "speechdev",
        "readsdev",
        "independent",
        "confirm_cry",
        "negatives",
        "confirm_noise",
        "laughtrain",
        "eval-corpus",
    ):
        folder = base.parent / name
        manifest = folder / (
            "manifest_all.csv" if name == "eval-corpus" else "manifest.csv"
        )
        if manifest.is_file():
            with manifest.open(newline="", encoding="utf-8") as f:
                for prior in csv.DictReader(f):
                    group = prior.get("group") or prior.get("source_group")
                    if group in groups or prior["pcm16_sha256"] in hashes:
                        raise ValueError(
                            f"Duplicate prior source group or PCM in {name}"
                        )


def prepare(base):
    for sub in ("speech", "parts"):
        (base / sub).mkdir(parents=True, exist_ok=True)
    jobs = [row for split in libri.SPLITS for row in libri.select(base, split)]
    if len({job[1] for job in jobs}) != READERS or len(jobs) != 96:
        raise ValueError("Unexpected number of speech samples or speakers")
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        replies = [pool.submit(libri.speech, base, job) for job in jobs]
        speech_rows = [x.result() for x in replies]
    ujm.main(base / "ujm")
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
    check_disjoint(base, records)
    with (base / "manifest.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=records[0].keys())
        w.writeheader()
        w.writerows(records)
    print("144 unique recordings")


def main(base):
    # Keep the first holdout's conversion and selection algorithm, using a
    # different set of source groups and verified archive byte ranges.
    defaults = libri.RANGE_LEN, libri.PIN, libri.EXCLUDED, ujm.SKIP
    try:
        libri.RANGE_LEN = 150_000_000
        libri.PIN = PREFIXES
        libri.EXCLUDED = libri.EXCLUDED | PRIOR_READERS
        ujm.SKIP = 112
        prepare(base)
    finally:
        libri.RANGE_LEN, libri.PIN, libri.EXCLUDED, ujm.SKIP = defaults


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    main(p.parse_args().directory)
