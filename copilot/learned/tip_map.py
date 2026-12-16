"""Track T: the network's tip as a `contracts.TipMap`, for track A's reconstruction hook and the log.

    from copilot.learned.tip_map import block_estimate
    tip_map = block_estimate(trace, retrace, first, last, split, pixel_size_nm)     # last exclusive
    conda run -n microhack python -m copilot.learned.tip_map                          # self-check

CPU, deterministic (`infer.TipEstimator`), weights in copilot/learned/models/t3_doubletip.pt. For lines AFTER a known
or alarmed tip change only: the radius uses `radius.radius_after_change`.

The network looks at 128 lines ending at the block's last line, at several column positions. Windows that look nominal
are set aside; of the others PICK chooses. The three rules differ by at most 0.2 nm in pooled radius RMSE
(results/track_t/t3_block_radius.json), so the choice hardly matters.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

from copilot.contracts import TipMap
from copilot.learned.data import CONTEXT, WIDTH, prepare
from copilot.learned.radius import FALLBACK_NM, UNINFORMED_NM, map_radius

MODEL = Path(__file__).with_name("models") / "t3_doubletip.pt"
PICK = "median"          # "lowest": lowest own error of all windows; "informed": of those that see a change; "median"


@lru_cache(maxsize=1)
def _estimator():
    from copilot.learned.infer import TipEstimator
    return TipEstimator(MODEL)


def window_maps(trace, retrace, line: int, pixel_size_nm: float) -> list[dict]:
    """The network's answer for newest line `line` at columns 0, 256, ... (steps of half a window)."""
    n = np.asarray(trace).shape[1]
    starts = sorted({*range(0, n - WIDTH + 1, WIDTH // 2), n - WIDTH})
    starts += starts[-1:] * (len(starts) % 2)                  # fixed batches of 2 keep the answer repeatable
    out = []
    for a, b in zip(starts[::2], starts[1::2]):
        x = np.stack([prepare(trace, retrace, line, c) for c in (a, b)])
        raw = _estimator().run(x, pixel_size_nm)
        for j, c in enumerate((a, b)):
            lo, hi = np.percentile(x[j], [.1, 99.9])
            out.append({"column": c, "kernel": raw["kernel"][j], "radius": map_radius(raw["kernel"][j], pixel_size_nm),
                        "log_err": float(raw["log_err"][j]), "probs": raw["cls"][j], "depth": max(float(hi - lo), .1)})
    return list({w["column"]: w for w in out}.values())


def choose(windows: list[dict], pick: str = PICK) -> dict:
    informed = [w for w in windows if w["radius"] >= UNINFORMED_NM]
    if pick == "lowest" or not informed:
        return min(windows, key=lambda w: w["log_err"])
    if pick == "informed":
        return min(informed, key=lambda w: w["log_err"])
    return sorted(informed, key=lambda w: w["radius"])[(len(informed) - 1) // 2]


def to_tip_map(w: dict, line: int, pixel_size_nm: float, source: str = "t3_doubletip") -> TipMap:
    fallback = w["radius"] < UNINFORMED_NM
    return TipMap(line=line, first_line=line - CONTEXT + 1, pixel_size_nm=pixel_size_nm, kernel=w["kernel"],
                  valid_depth_nm=w["depth"], radius_nm=FALLBACK_NM if fallback else w["radius"],
                  radius_is_fallback=fallback, class_probs=tuple(w["probs"]),
                  error_nm=max(float(np.exp(w["log_err"])) - .05, 0.0), source=source)


def block_estimate(trace, retrace, first: int, last: int, split: int, pixel_size_nm: float) -> TipMap | None:
    """Tip of the lines first .. last-1 after a change at line `split`; None if the window is wider than the image."""
    if np.asarray(trace).shape[0] < CONTEXT or np.asarray(trace).shape[1] < WIDTH:
        return None
    line = max(last - 1, CONTEXT - 1)
    return to_tip_map(choose(window_maps(trace, retrace, line, pixel_size_nm)), line, pixel_size_nm)


def _self_check() -> None:
    import time
    from copilot.official import datasets
    lab = datasets.label("tune", 1)                                   # blunting on beads
    scan = datasets.generate(lab)
    t, r = (scan[k].astype(np.float64) for k in ("height_trace", "height_retrace"))
    on, px = lab["onset_line"], lab["pixel_size_nm"]
    t0 = time.perf_counter()
    m = block_estimate(t, r, on, on + 128, on, px)
    dt = time.perf_counter() - t0
    again = block_estimate(t, r, on, on + 128, on, px)
    assert np.array_equal(m.kernel, again.kernel) and m.radius_nm == again.radius_nm
    late = t.copy(); late[on + 128:] = 0
    assert np.array_equal(block_estimate(late, r, on, on + 128, on, px).kernel, m.kernel), "later lines were used"
    assert m.eroding_kernel().shape == (81, 145) and block_estimate(t[:, :300], r[:, :300], on, on + 128, on, px) is None
    print(f"ok   repeatable, uses no line after the block, valid TipMap: radius {m.radius_nm:.0f} nm (truth "
          f"{scan['tip_radius_per_line'][on + 127]:.0f}), fallback {m.radius_is_fallback}, first call {dt:.1f} s")
    print("all checks passed")


if __name__ == "__main__":
    _self_check()
