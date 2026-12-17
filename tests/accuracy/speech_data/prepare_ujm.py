"""Recreate the 48 external UJM cry clips from source groups 65–112.

Called by prepare_test.py. To rebuild only this subset, run
python3 prepare_ujm.py DIRECTORY with curl and FFmpeg installed.
The recording index and the selected raw clips remain local. No clinical
metadata required. Only the anonymized cry WAVs are used.
"""

import argparse
import concurrent.futures
import csv
import hashlib
import re
import struct
import subprocess
import wave
import zipfile
import zlib
from pathlib import Path

URL = "https://zenodo.org/records/19205929/files/BABYCRY-UJM-AXA.zip"
START = 80984065562
LENGTH = 12197348
INDEX_HASH = "15a5d7aefada1ffcf800d3c6d99c85178aba87110958009bcd7d6f8551d8882e"
COUNT = 48
SKIP = 64


def sha(x):
    return hashlib.sha256(x).hexdigest()


def fetch(start, length, path):
    if path.exists() and path.stat().st_size == length:
        return path.read_bytes()
    tmp = path.with_suffix(".part")
    subprocess.run(
        [
            "curl",
            "-fsSL",
            "--max-time",
            "100",
            "--connect-timeout",
            "10",
            "--range",
            f"{start}-{start + length - 1}",
            "--max-filesize",
            str(length),
            URL,
            "-o",
            str(tmp),
        ],
        check=True,
    )
    if tmp.stat().st_size != length:
        raise ValueError("Requested byte count differs from received data")
    tmp.replace(path)
    return path.read_bytes()


def choices(base):
    index = base / "central.bin"
    if sha(fetch(START, LENGTH, index)) != INDEX_HASH:
        raise ValueError("Unexpected zip central directory")
    with zipfile.ZipFile(index) as z:
        seen = set()
        rows = []
        for item in z.infolist():
            m = re.fullmatch(
                r"BABYCRY-UJM-AXA/audio/([0-9]+)_[0-9]+\.WAV", item.filename
            )
            if (
                not m
                or m[1] in seen
                or not (5.1 * 176400 <= item.file_size - 58 <= 6.5 * 176400)
            ):
                continue
            seen.add(m[1])
            if len(seen) > SKIP:
                rows.append((len(seen), item))
            if len(rows) == COUNT:
                break
    if len(seen) != SKIP + COUNT:
        raise ValueError("Not enough distinct eligible groups")
    return rows


def read_audio(base, row):
    n, item = row
    # This version uses 32-byte local extras and unencrypted DEFLATE.
    length = 30 + len(item.filename) + 32 + item.compress_size
    if length >= 1200000:
        raise ValueError("Unexpected download size")
    start = START + item.header_offset
    x = fetch(start, length, base / f"cache/clip{n:02d}.bin")
    fields = struct.unpack("<4sHHHHHIIIHH", x[:30])
    if (fields[0], fields[2], fields[3], fields[-1]) != (b"PK\x03\x04", 0, 8, 32):
        raise ValueError("Unknown WAV member format")
    if x[30 : 30 + fields[-2]].decode() != item.filename:
        raise ValueError("Unexpected member name")
    data = zlib.decompress(x[30 + fields[-1] + fields[-2] :], -15)
    if len(data) != item.file_size or zlib.crc32(data) != item.CRC:
        raise ValueError("WAV CRC failure")
    return n, data


def convert(base, row):
    n, data = read_audio(base, row)
    if data[:4] != b"RIFF" or data[8:16] != b"WAVEfmt " or data[50:54] != b"data":
        raise ValueError("Unexpected WAV layout")
    if struct.unpack_from("<HHI", data, 20) != (3, 1, 44100) or struct.unpack_from(
        "<H", data, 34
    ) != (32,):
        raise ValueError("Expected mono float32 input at 44.1 kHz")
    samples = (len(data) - 58) // 4
    start = (samples - 5 * 44100) // 2
    if start < 0:
        raise ValueError("Short WAV")
    out = f"wav16/ujm{n:02d}.wav"
    dst = base / out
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
            f"atrim=start_sample={start}:end_sample={start + 5 * 44100},asetpts=PTS-STARTPTS",
            "-ar",
            "16000",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(dst),
        ],
        input=data,
        check=True,
    )
    with wave.open(str(dst), "rb") as fd:
        if (
            fd.getnchannels(),
            fd.getsampwidth(),
            fd.getframerate(),
            fd.getnframes(),
        ) != (1, 2, 16000, 80000):
            raise ValueError("Incorrect output format")
        digest = sha(fd.readframes(80000))
    return {
        "path": out,
        "label": "crying",
        "fold": "external",
        "source_group": f"ujm{n:02d}",
        "category": "crying_baby",
        "filename": dst.name,
        "source_seconds": round(samples / 44100, 4),
        "crop_start_sample_44100": start,
        "duration_s": 5,
        "original_sha256": sha(data),
        "pcm16_sha256": digest,
        "dataset": "BABYCRY-UJM-AXA",
        "credit": "Bonafos et al. (2026)",
        "provenance": "https://doi.org/10.5281/zenodo.19205929",
        "license": "https://creativecommons.org/licenses/by/4.0/",
        "change": "Center crop, 44.1 kHz mono float32 to 16 kHz signed PCM16",
        "annotation": "automatic",
    }


def main(base):
    for sub in ("cache", "wav16"):
        (base / sub).mkdir(parents=True, exist_ok=True)
    rows = choices(base)
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        records = list(pool.map(lambda r: convert(base, r), rows))
    if len({r["pcm16_sha256"] for r in records}) != COUNT:
        raise ValueError("Duplicate PCM")
    with (base / "manifest.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=records[0].keys())
        w.writeheader()
        w.writerows(records)
    print(len(records), "distinct 5 s clips validated")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    main(p.parse_args().directory)
