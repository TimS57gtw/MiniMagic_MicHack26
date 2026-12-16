"""Challenge 3.10 submission in one command: the organisers' `blind_submit.py`, unchanged, with our alarm and its own level.

    set AUBURN_ROOT to the extracted challenge package (the folder that holds code/ and data/), then in this repository:
    python -m copilot.detect.blind                       # data/blind_test -> predictions.csv
    python -m copilot.detect.blind --split val           # data/gated/val  -> predictions_val.csv, scored against the public labels

The level is 0.5, also the default of `blind_submit.py`: the detector rescales its probability so that the level of the model file
becomes 0.5 (`submission.rescale`).
See README.md in this folder.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from copilot.official.scoring import AUBURN_ROOT, _setup_path, summary  # first: sets the DLL folder on Windows

from copilot.detect.submission import LEVEL

DETECTOR = "copilot.detect.submission:SubmissionDetector"


def report(predictions: Path, split: str) -> dict:
    """The organisers' metrics for a predictions CSV of a labelled split (no reconstruction: the CSV has none)."""
    import numpy as np
    from evaluation import metrics
    labels = {e["scan_id"]: e for e in json.loads(
        (AUBURN_ROOT / "data" / "release" / split / f"manifest_{split}.json").read_text())}
    lines = {e["scan_id"]: e["n_lines"] for e in json.loads(
        (AUBURN_ROOT / "data" / "gated" / split / "manifest.json").read_text())}
    records = []
    with predictions.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            p = np.zeros(lines[row["scan_id"]])
            if int(row["onset_line"]) >= 0:
                p[int(row["onset_line"]):] = 1.0
            lab = labels[row["scan_id"]]
            records.append({"scan_id": row["scan_id"], "degradation_class": lab["degradation_class"],
                            "onset_line": lab["onset_line"], "n_lines": p.size, "p_deg": p,
                            "final_class_probs": np.array([float(row[f"p_class_{c}"]) for c in range(5)])})
    return dict(metrics.score_scans(records, LEVEL), detector=DETECTOR, split=split)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--split", choices=("train", "val"), help="a public split instead of data/blind_test")
    parser.add_argument("--out", type=Path, help="CSV to write (default predictions.csv, or predictions_<split>.csv)")
    parser.add_argument("--limit", type=int, default=0, help="only the first scans, for a quick test")
    args = parser.parse_args()
    scans = AUBURN_ROOT / "data" / ("gated/" + args.split if args.split else "blind_test")
    out = args.out or Path(f"predictions_{args.split}.csv" if args.split else "predictions.csv")
    if not (scans / "manifest.json").is_file():
        parser.error(f"no manifest.json in {scans}; set AUBURN_ROOT to the extracted challenge package")
    _setup_path()
    from evaluation import blind_submit
    print(f"alarm level {LEVEL}, scans from {scans}", flush=True)
    blind_submit.main(["--detector", DETECTOR, "--manifest", str(scans / "manifest.json"), "--scans", str(scans),
                       "--out", str(out), "--tau", repr(LEVEL), "--limit", str(args.limit)])
    if args.split:
        print(summary(report(out, args.split)))


if __name__ == "__main__":
    main()
