"""Track T: the tip network as an official 3.10 detector, to test it in the harness with the replay audit.

    COPILOT_TIPNET=<checkpoint.pt>  (env; inherited by the harness workers)
    conda run -n microhack python -m copilot.learned.detector                 # self-check: one val scan, audit on
    conda run -n microhack python -m copilot.learned.detector val [k] [n]     # score val (every k-th line, n scans)

Not a replacement for track A's detector (`copilot.detect.tip_event`): it exists to show that the network passes
the replay audit and to give a first number in the official measures. Per line: from line CONTEXT - 1 on, every
EVERY-th line, `TipEstimator.run` on the newest CONTEXT lines (both halves, fixed batch of 2); the score is the
network's probability that the newest line is not clean (1 - p(clean)) of the half with the lower own-error
estimate, averaged over the last SMOOTH calls. p_deg is the running maximum of that score, 0 before line
FIRST_LINE (same convention as track A); class probabilities are 1 - p_deg for clean and p_deg shared over
classes 1-4 in the network's proportions. State lives in the detector object only; the network weights are read
once per process and never change.
"""
from __future__ import annotations

import os
import sys
from collections import deque
from pathlib import Path

import numpy as np

from copilot.learned.data import CONTEXT, WIDTH, prepare

FIRST_LINE = 103
EVERY = 16
SMOOTH = 3
_ESTIMATORS: dict = {}


def _estimator():
    path = os.environ.get("COPILOT_TIPNET")
    if not path:
        raise RuntimeError("set COPILOT_TIPNET to a TipNet checkpoint")
    if path not in _ESTIMATORS:
        from copilot.learned.infer import TipEstimator
        _ESTIMATORS[path] = TipEstimator(path)
    return _ESTIMATORS[path]


class LearnedTipDetector:
    def __init__(self, scan_info: dict) -> None:
        self.pitch = float(scan_info["pixel_size_nm"])
        self.every = int(os.environ.get("COPILOT_TIPNET_EVERY", EVERY))
        self.est = _estimator()
        self.rows_t: deque = deque(maxlen=CONTEXT)
        self.rows_r: deque = deque(maxlen=CONTEXT)
        self.scores: deque = deque(maxlen=SMOOTH)
        self.p_deg = 0.0
        self.share = np.full(4, 0.25)

    def step(self, y: int, row_trace: np.ndarray, row_retrace: np.ndarray):
        self.rows_t.append(np.array(row_trace, np.float32))
        self.rows_r.append(np.array(row_retrace, np.float32))
        if len(self.rows_t) == CONTEXT and (y - CONTEXT + 1) % self.every == 0:
            t, r = np.stack(self.rows_t), np.stack(self.rows_r)
            n = t.shape[1]
            x = np.stack([prepare(t, r, CONTEXT - 1, 0), prepare(t, r, CONTEXT - 1, n - WIDTH)])
            raw = self.est.run(x, self.pitch)
            best = int(np.argmin(raw["log_err"]))
            probs = raw["cls"][best].astype(np.float64)
            self.scores.append(1.0 - probs[0])
            if y >= FIRST_LINE:
                score = float(np.mean(self.scores))
                if score > self.p_deg:
                    self.p_deg = score
                    rest = probs[1:]
                    self.share = rest / rest.sum() if rest.sum() > 0 else np.full(4, 0.25)
        return self.p_deg, np.concatenate([[1.0 - self.p_deg], self.p_deg * self.share])


def _self_check() -> None:
    import tempfile
    import time
    import torch
    from copilot.learned.tipnet import TipNet
    from copilot.official.scoring import score, summary
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        if not os.environ.get("COPILOT_TIPNET"):        # harness plumbing and audit do not need a trained model
            torch.manual_seed(0)
            os.environ["COPILOT_TIPNET"] = str(Path(tmp) / "random.pt")
            torch.save({"model": TipNet().state_dict(), "step": 0}, os.environ["COPILOT_TIPNET"])
        t0 = time.perf_counter()
        rep = score("copilot.learned.detector:LearnedTipDetector", "val", tau=0.5, limit=2, workers=2,
                    audit_cuts=2)
        print(f"ok   2 val scans through the official harness, replay audit passed with 2 cuts per scan "
              f"({time.perf_counter() - t0:.0f} s): {summary(rep)}")
    print("all checks passed")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        from copilot.official.scoring import score, summary
        if len(sys.argv) > 2:
            os.environ["COPILOT_TIPNET_EVERY"] = sys.argv[2]
        rep = score("copilot.learned.detector:LearnedTipDetector", sys.argv[1], workers=4,
                    limit=int(sys.argv[3]) if len(sys.argv) > 3 else 0)
        print(summary(rep))
    else:
        _self_check()
