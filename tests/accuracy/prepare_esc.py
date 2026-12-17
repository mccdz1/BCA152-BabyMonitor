"""Prepare a deterministic, noncommercial ESC-50 lab subset for a 16 kHz model.

Usage: python3 prepare_esc.py /path/to/eval-corpus [--all]
--all also prepares a 680-clip manifest_all.csv with 17 full categories.
Requires curl and FFmpeg. The generated manifest includes source credits.
Source: Karol J. Piczak, ESC-50, https://github.com/karolpiczak/ESC-50
Dataset license: https://creativecommons.org/licenses/by-nc/3.0/
"""

import argparse
import concurrent.futures
import csv
import hashlib
import re
import subprocess
import wave
from pathlib import Path

REV = "33c8ce9eb2cf0b1c2f8bcf322eb349b6be34dbb6"
URL = "https://raw.githubusercontent.com/karolpiczak/ESC-50/" + REV + "/"
CATEGORIES = (
    "crying_baby",
    "dog",
    "cat",
    "laughing",
    "clapping",
    "coughing",
    "sneezing",
    "siren",
    "clock_alarm",
    "rain",
    "vacuum_cleaner",
)
EXTRA = ("rooster", "crow", "pig", "chirping_birds", "engine", "breathing")
META = [
    (
        "esc50.csv",
        "meta/esc50.csv",
        "ca660da60191a97de289983a05821c9382d852a38a2ba8428980816b68cf6246",
    ),
    ("LICENSE", "LICENSE", "f6aec3a3283a2efdcbb1feff334adad7ab17c097bdec0cbb4eebdb9e16886074"),
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def download(remote, dest):
    tmp = dest.with_suffix(dest.suffix + ".part")
    subprocess.run(
        [
            "curl",
            "-fsSL",
            "--retry",
            "3",
            "--max-time",
            "45",
            "--connect-timeout",
            "10",
            URL + remote,
            "-o",
            str(tmp),
        ],
        check=True,
    )
    tmp.replace(dest)


def read_credits(path):
    # The dataset's credit file uses the original OGG filenames, without target.
    pattern = re.compile(
        r"- \[([0-9]+-[0-9]+-[A-Z])\.ogg\]:\s+clip derived from "
        r"(.*) \((https?://.+?)\) by (.+?) \[(.+?)\]"
    )
    return {
        m[1]: m.groups()[1:]
        for line in path.read_text(encoding="utf-8").splitlines()
        if (m := pattern.match(line))
    }


def select(rows, credits, full=False):
    """Freeze the selection before scoring, giving distinct sources priority."""
    for category in CATEGORIES + EXTRA if full else CATEGORIES:
        for fold in range(1, 6):
            options = [r for r in rows if int(r["fold"]) == fold and r["category"] == category]
            options.sort(
                key=lambda r: hashlib.sha256(
                    ("Lab6-esc50-v1:" + r["filename"]).encode()
                ).hexdigest()
            )
            distinct, extras, seen = [], [], set()
            for row in options:
                source = row["src_file"]
                (extras if source in seen else distinct).append(row)
                seen.add(source)
            count = 8 if full or category == "crying_baby" else 4
            for row in (distinct + extras)[:count]:
                name = row["filename"]
                if not re.fullmatch(r"[1-5]-[0-9]+-[A-Z]-[0-9]+\.wav", name):
                    raise ValueError(name)
                title, url, author, license_name = credits[name.rsplit("-", 1)[0]]
                yield {
                    "path": "wav16/" + name,
                    "label": "crying" if category == "crying_baby" else "noise",
                    "fold": fold,
                    "source_group": row["src_file"],
                    "category": category,
                    "filename": name,
                    "author": author,
                    "title": title,
                    "source_url": url,
                    "source_license": license_name,
                    "dataset": "Karol J. Piczak, ESC-50",
                    "dataset_license": "CC BY-NC 3.0",
                    "dataset_revision": REV,
                    "conversion": "44.1 kHz to 16 kHz mono s16 PCM",
                }


def valid(path, rate):
    try:
        with wave.open(str(path), "rb") as w:
            shape = (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes())
            return (
                shape == (1, 2, rate, 5 * rate) and len(w.readframes(w.getnframes())) == rate * 10
            )
    except (OSError, ValueError, wave.Error, EOFError):
        return False


def convert(base, row):
    src = base / "raw" / row["filename"]
    dst = base / row["path"]
    if not valid(src, 44100):
        download("audio/" + row["filename"], src)
    if not valid(src, 44100):
        raise ValueError(f"Invalid WAV: {src}")
    tmp = dst.with_suffix(".part.wav")
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(src),
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(tmp),
        ],
        check=True,
    )
    if not valid(tmp, 16000):
        raise ValueError(f"Invalid conversion: {tmp}")
    tmp.replace(dst)
    row["raw_sha256"] = digest(src)
    with wave.open(str(dst), "rb") as f:
        row["pcm16_sha256"] = hashlib.sha256(f.readframes(f.getnframes())).hexdigest()
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="dedicated output directory")
    parser.add_argument(
        "--all", action="store_true", help="include all 40 clips in all 17 categories"
    )
    args = parser.parse_args()
    base = args.out.resolve()
    for folder in ["raw", "wav16"]:
        (base / folder).mkdir(exist_ok=True, parents=True)
    for local, remote, expected in META:
        target = base / local
        if not target.exists():
            download(remote, target)
        if digest(target) != expected:
            raise ValueError(f"Unexpected metadata for {target}")
    with (base / "esc50.csv").open(newline="", encoding="utf-8") as fd:
        rows = list(csv.DictReader(fd))
    items = list(select(rows, read_credits(base / "LICENSE")))
    if args.all:
        names = {x["filename"] for x in items}
        extras = select(rows, read_credits(base / "LICENSE"), full=True)
        items += [r for r in extras if r["filename"] not in names]
    count = 680 if args.all else 240
    if len(items) != count or len({x["path"] for x in items}) != count:
        raise ValueError("Unexpected sample count")
    groups = {}
    for item in items:
        if groups.setdefault(item["source_group"], item["fold"]) != item["fold"]:
            raise ValueError("Source group appears in multiple folds")
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        results = list(ex.map(lambda row: convert(base, row), items))

    def save(name, records):
        tmp = base / (name + ".part")
        with tmp.open("w", newline="", encoding="utf-8") as fd:
            writer = csv.DictWriter(fd, fieldnames=records[0].keys())
            writer.writeheader()
            writer.writerows(records)
        tmp.replace(base / name)

    save("manifest.csv", results[:240])
    if args.all:
        save("manifest_all.csv", results)
    print(f"{len(results)} validated clips, {len(groups)} source groups, saved to {base}")


if __name__ == "__main__":
    main()
