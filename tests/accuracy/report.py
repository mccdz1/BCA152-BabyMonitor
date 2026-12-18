"""Summarize the Lab 6 evaluation CSVs without replaying audio or accessing hardware."""

import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
SETS = ("reference", "external", "confirmation", "speechtest", "final_speech")


def read(name):
    with (HERE / name).open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def report(label, rows, column):
    if not rows or any(row[column] not in ("0", "1") for row in rows):
        raise ValueError(f"Missing or invalid predictions in {label}")
    cries = [row for row in rows if row["category"] == "crying_baby"]
    others = [row for row in rows if row["category"] != "crying_baby"]
    missed = sum(row[column] == "0" for row in cries)
    false = sum(row[column] == "1" for row in others)
    right = len(rows) - missed - false
    print(f"{label}   {right}/{len(rows)} correct ({100 * right / len(rows):.2f}%)")
    if others:
        print(f"  False alarms   {false}/{len(others)}")
    if cries:
        print(f"  Missed cries   {missed}/{len(cries)}")


def main():
    rows = [row for name in SETS for row in read(f"speech_{name}.csv")]
    # Keep altered copies and additional stress tests out of the original score.
    originals = [row for row in rows if row["variant"] == "original"]
    report("Original clips", originals, "after")
    report("Speech only", [r for r in originals if r["category"] == "speech"], "after")
    report("Background mixtures", [r for r in rows if r["variant"] == "mixed"], "after")
    report("Cry with speech", [r for r in rows if r["variant"] == "overlap"], "after")
    extra = read("noise_challenge.csv")
    for variant in ("original", "mixed", "overlap"):
        subset = [r for r in extra if r["variant"] == variant]
        for column in ("previous_gpio17", "updated_gpio17"):
            report(f"Extra {variant} / {column}", subset, column)


if __name__ == "__main__":
    main()
