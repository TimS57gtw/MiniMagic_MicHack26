"""Causal tip-event detector for challenge 3.10 (work package A2).

    from copilot.detect.tip_event import TipEventDetector
    det = TipEventDetector(scan_info)                       # fresh per scan
    p_deg, class_probs = det.step(y, row_trace, row_retrace)
    out = det.finalize()     # after the scan: {"tip_radius_per_line", "surface"} (copilot.detect.segment_tip)

    conda run -n microhack --no-capture-output python -m copilot.detect.tip_event   # self-check, one scan

Per line: the measurements of `copilot.features.lines.LineMeasurer` -> temporal features (`_temporal`:
levels of the log drops over 2/8/32/128 informative lines against references from earlier in the same scan,
a CUSUM per drop, spikes, ghost) -> boosted trees for "the tip has changed and it shows" -> p_deg = running
maximum of the smoothed tree score (0 before line FIRST_LINE). Class probabilities come from a second set of
trees. The trees are stored as node arrays: `model_v2.npz` (main alarm since 2026-12-16, fitted by
`results/track_a/d2_mixed.py`) and `model_v1.npz` (backup, fitted by `copilot.detect.train`). The backup is selected
with the environment variable COPILOT_TIP_MODEL=v1, which also selects its alarm levels (LEVELS). Inference
is numpy/numba only, deterministic, single-threaded, and keeps all state in the detector object.
finalize (val only; never called in the blind test) splits the scan at the first alarm line and runs Villarrubia
blind tip estimation per segment (`copilot.detect.segment_tip`); step keeps float32 copies of the rows for it.
"""
from __future__ import annotations

import math
import os
from pathlib import Path

import numba
import numpy as np

from copilot.features.lines import FEATURES, LAGS, LineMeasurer

MODEL_NAME = os.environ.get("COPILOT_TIP_MODEL", "v2")
# Alarm levels of each model. case1: at most 5 % false alarms on the official mix of clean scans (organisers'
# constraints); case2: "our best" on official scans, median over 300 draws of the highest final p_deg of 10 of our
# held-back clean scans (results/track_a/n1_refit_ci.py); loop: our own scan loop (v2: 5 % over official and loop
# clean scans, one half each). Levels belong to one model file: never mix them, recompute after every refit.
LEVELS = {"v1": {"case1": 0.971, "case2": 0.886, "loop": 0.886},
          "v2": {"case1": 0.937, "case2": 0.87, "loop": 0.88835}}
if MODEL_NAME not in LEVELS:
    raise ValueError(f"COPILOT_TIP_MODEL={MODEL_NAME!r}: use one of {sorted(LEVELS)}")
MODEL = Path(__file__).with_name(f"model_{MODEL_NAME}.npz")
FIRST_LINE = 103  # earliest onset the generator draws; p_deg is 0 before it
# Level of the co-pilot's own alarm, and where `finalize` splits the scan. Submissions pass LEVELS[...]["case1"] or
# ["case2"] as --tau (blind_submit.py). The two clean SimuScan bacteria val scans alarm at every level here.
TAU = LEVELS[MODEL_NAME]["loop"]
N_DROP = 2 * len(LAGS)  # measured drops (drop2_h, drop1_h)
N_ALL = 3 * len(LAGS)   # plus asym_h = log(drop2_h / rise2_h): top against valley sharpness
_RISE = FEATURES.index("rise2_1")
LAG, LONG, RECENT, GLAG = 48, 128, 8, 64  # informative lines (LAG, LONG), lines (RECENT, GLAG)
PER_DROP = ("e8_ref", "e32_ref", "e2_e32", "e128_long", "e32_max", "e32", "cusum", "q32_ref")
_DROPS = FEATURES[6:6 + N_DROP]
_GLOBAL = ("px", "y", "n_info", "info", "sigma", "log_relief", "relief_frac", "n_tops", "n_tops_e32",
           "n_tops_e32_e128", "up_innov", "down_innov", "up_recent", "down_recent", "up_e32", "down_e32",
           "para_e32_e128", "ghost", "ghost_rho", "ghost_rise", "ghost_du", "ghost_dv", "ghost_steady",
           "info_frac")
NAMES: tuple[str, ...] = (*_GLOBAL, *(f"{d}:{s}" for d in (*_DROPS, *(f"asym_{h}" for h in LAGS))
                                       for s in PER_DROP))
N_GLOBAL, N_PER = len(_GLOBAL), len(PER_DROP)
# rows of the per-drop state S; the three rings follow
_E2, _E8, _E32, _E128, _Q32, _Q128, _CSUM, _MAX, _SCALE, _CUS, _RING = range(11)
_ROWS = _RING + 2 * LAG + LONG
# slots of the scalar state g; the rings (up, down: RECENT each; ghost: GLAG) follow
_N, _RELMAX, _W2, _W8, _W32, _W128, _TOPS32, _TOPS128, _UP32, _DOWN32, _PARA32, _PARA128, _WA32, _WA128, \
    _STEADY, _DU, _DV, _GRING = range(18)
_G = _GRING + 2 * RECENT + GLAG


def new_state() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fresh state of `_temporal`: per-drop sums and rings, scalars and rings, the held feature vector."""
    return np.zeros((_ROWS, N_ALL)), np.zeros(_G), np.zeros(len(NAMES))


@numba.njit(cache=True)
def _temporal(f: np.ndarray, y: int, px: float, S: np.ndarray, g: np.ndarray, x: np.ndarray) -> None:
    """Update the state with the measurements `f` of line y and write the temporal features into x.

    Drop statistics move only on informative lines (relief well above the noise and above 30 % of the
    largest relief so far); on other lines their features keep the last value.
    """
    sigma, para, relief, up, down, tops = f[0], f[1], f[2], f[3], f[4], f[5]
    ghost, rho, du, dv = f[18], f[19], f[20], f[21]
    g[_RELMAX] = max(g[_RELMAX], relief)
    info = relief > 0.3 * g[_RELMAX] and relief > 6.0 * sigma and relief > 0.0
    n = int(g[_N])
    keep = (math.exp(-1.0 / 2.0), math.exp(-1.0 / 8.0), math.exp(-1.0 / 32.0), math.exp(-1.0 / 128.0))

    # all-line statistics
    lu, ld, lp = math.log(up + 1e-4), math.log(down + 1e-4), math.log(para + 1e-5)
    first = y == 0
    up_innov = 0.0 if first else lu - g[_UP32] / g[_WA32]
    down_innov = 0.0 if first else ld - g[_DOWN32] / g[_WA32]
    g[_GRING + y % RECENT] = up_innov
    g[_GRING + RECENT + y % RECENT] = down_innov
    ghost_before = g[_GRING + 2 * RECENT + y % GLAG]  # ghost GLAG lines ago (0 early in the scan)
    g[_GRING + 2 * RECENT + y % GLAG] = ghost
    steady = 1.0 if (not first and du == g[_DU] and dv == g[_DV] and (du != 0.0 or dv != 0.0)) else 0.0
    g[_DU], g[_DV] = du, dv
    g[_STEADY] = g[_STEADY] * keep[1] + steady * (1.0 - keep[1])
    g[_WA32] = g[_WA32] * keep[2] + 1.0
    g[_WA128] = g[_WA128] * keep[3] + 1.0
    g[_TOPS32] = g[_TOPS32] * keep[2] + tops
    g[_TOPS128] = g[_TOPS128] * keep[3] + tops
    g[_UP32] = g[_UP32] * keep[2] + lu
    g[_DOWN32] = g[_DOWN32] * keep[2] + ld
    g[_PARA32] = g[_PARA32] * keep[2] + lp
    g[_PARA128] = g[_PARA128] * keep[3] + lp
    x[0] = px
    x[1] = y
    x[3] = 1.0 if info else 0.0
    x[4] = sigma
    x[5] = math.log(relief + 0.01)
    x[6] = relief / g[_RELMAX] if g[_RELMAX] > 0.0 else 0.0
    x[7] = tops
    x[8] = g[_TOPS32] / g[_WA32]
    x[9] = x[8] - g[_TOPS128] / g[_WA128]
    x[10] = up_innov
    x[11] = down_innov
    x[12] = np.max(g[_GRING:_GRING + RECENT])
    x[13] = np.max(g[_GRING + RECENT:_GRING + 2 * RECENT])
    x[14] = g[_UP32] / g[_WA32]
    x[15] = g[_DOWN32] / g[_WA32]
    x[16] = g[_PARA32] / g[_WA32] - g[_PARA128] / g[_WA128]
    x[17] = ghost
    x[18] = rho
    x[19] = ghost - ghost_before
    x[20] = du
    x[21] = dv
    x[22] = g[_STEADY]

    if info:
        log_relief = math.log(relief)
        slot, slot_long = _RING + n % LAG, _RING + 2 * LAG + n % LONG
        for k in range(N_ALL):
            if k < N_DROP:
                l = math.log(max(f[6 + k], 1e-3))
                q = l - log_relief
            else:
                l = math.log(max(f[6 + k - N_DROP], 1e-3)) - math.log(max(f[_RISE + k - N_DROP], 1e-3))
                q = l
            if n == 0:
                ref = e32_prev = long = l
                ref_q = q
                scale = 0.1
            else:
                e32_prev = S[_E32, k] / g[_W32]
                scale = max(S[_SCALE, k] / g[_W128], 0.02)
                if n >= LAG:  # the slots about to be overwritten hold the values of LAG lines ago
                    ref, ref_q = S[slot, k], S[slot + LAG, k]
                else:
                    ref, ref_q = S[_RING, k], S[_RING + LAG, k]
                if n >= LONG:
                    long = S[slot_long, k] / (n - LONG + 1)
                else:
                    long = S[_RING + 2 * LAG + n // 2, k] / (n // 2 + 1)
            if n >= 16:
                S[_CUS, k] = max(0.0, S[_CUS, k] + min((ref - l) / scale, 4.0) - 0.5)
            S[_SCALE, k] = S[_SCALE, k] * keep[3] + abs(l - e32_prev)
            for j in range(4):
                S[_E2 + j, k] = S[_E2 + j, k] * keep[j] + l
            S[_Q32, k] = S[_Q32, k] * keep[2] + q
            S[_Q128, k] = S[_Q128, k] * keep[3] + q
            S[_CSUM, k] += l
            w2, w8 = g[_W2] * keep[0] + 1.0, g[_W8] * keep[1] + 1.0
            w32, w128 = g[_W32] * keep[2] + 1.0, g[_W128] * keep[3] + 1.0
            e32, e128 = S[_E32, k] / w32, S[_E128, k] / w128
            top = S[_MAX, k] if n > 16 else e32
            if n >= 16:
                S[_MAX, k] = e32 if n == 16 else max(S[_MAX, k], e32)
            S[slot, k] = e128
            S[slot + LAG, k] = S[_Q128, k] / w128
            S[slot_long, k] = S[_CSUM, k]
            o = N_GLOBAL + k * N_PER
            x[o] = S[_E8, k] / w8 - ref
            x[o + 1] = e32 - ref
            x[o + 2] = S[_E2, k] / w2 - e32_prev
            x[o + 3] = e128 - long
            x[o + 4] = e32 - top
            x[o + 5] = e32
            x[o + 6] = S[_CUS, k]
            x[o + 7] = S[_Q32, k] / w32 - ref_q
        for j in range(4):
            g[_W2 + j] = g[_W2 + j] * keep[j] + 1.0
        g[_N] = n + 1
    x[2] = g[_N]
    x[23] = g[_N] / (y + 1.0)


@numba.njit(cache=True)
def temporal_scan(F: np.ndarray, px: float) -> np.ndarray:
    """Temporal features of a whole scan from its measurements F (n_lines, len(FEATURES)): the loop over `_temporal`."""
    S, g, x = np.zeros((_ROWS, N_ALL)), np.zeros(_G), np.zeros(N_GLOBAL + N_ALL * N_PER)
    out = np.empty((F.shape[0], x.size), np.float32)
    f = np.empty(F.shape[1])
    for y in range(F.shape[0]):
        f[:] = F[y]
        _temporal(f, y, px, S, g, x)
        out[y] = x
    return out


@numba.njit(cache=True)
def _trees(x: np.ndarray, feat: np.ndarray, thr: np.ndarray, left: np.ndarray, right: np.ndarray,
           value: np.ndarray, roots: np.ndarray, base: np.ndarray, out: np.ndarray) -> None:
    """out[c] = base[c] + sum over iterations of the leaf value of tree roots[iteration, c] at x."""
    for c in range(roots.shape[1]):
        s = base[c]
        for t in range(roots.shape[0]):
            i = roots[t, c]
            while feat[i] >= 0:
                i = left[i] if x[feat[i]] <= thr[i] else right[i]
            s += value[i]
        out[c] = s


def predict(X: np.ndarray, trees: tuple) -> np.ndarray:
    """Raw tree scores (n, n_outputs) for rows X; the same kernel the detector uses."""
    X = np.ascontiguousarray(X, np.float64)
    out = np.empty((X.shape[0], trees[5].shape[1]))
    for i in range(X.shape[0]):
        _trees(X[i], *trees, out[i])
    return out


@numba.njit(cache=True)
def accumulate(score: np.ndarray, smooth: int) -> np.ndarray:
    """p_deg per line from per-line tree scores (logits) of one scan.

    The score is averaged over the last `smooth` lines (every line counts: a structure gate here hid events
    that wipe out the relief, such as debris on a grating), squashed, and p_deg is its running maximum from
    line FIRST_LINE on. The detector does the same line by line (`TipEventDetector.step`).
    """
    ring = np.zeros(smooth)
    p = np.zeros(score.size)
    total = 0.0
    best = 0.0
    for y in range(score.size):
        total += score[y] - ring[y % smooth]
        ring[y % smooth] = score[y]
        if y >= FIRST_LINE:
            m = min(max(total / min(y + 1, smooth), -30.0), 30.0)
            best = max(best, 1.0 / (1.0 + math.exp(-m)))
        p[y] = best
    return p


_models: dict[Path, dict] = {}


def load_model(path: Path | None = None) -> dict:
    """A fitted model (default MODEL), read once per process: tree arrays for detection ("det") and class ("cls")."""
    path = Path(path or MODEL)
    if path not in _models:
        with np.load(path) as a:
            if tuple(str(a["names"]).split("|")) != NAMES:
                raise ValueError(f"{path.name} was fitted on other features; rerun its fit")
            _models[path] = {"smooth": int(a["smooth"]),
                             **{part: tuple(np.ascontiguousarray(a[f"{part}_{key}"]) for key in
                                            ("feat", "thr", "left", "right", "value", "roots", "base"))
                                for part in ("det", "cls")}}
    return _models[path]


class TipEventDetector:
    """Streaming detector of the challenge protocol. Make a fresh object for every scan."""

    model_path: Path | None = None  # None: the default MODEL

    def __init__(self, scan_info: dict) -> None:
        self._px = float(scan_info["pixel_size_nm"])
        self._measurer = LineMeasurer(int(scan_info["n_columns"]), self._px)
        self._S, self._g, self._x = new_state()
        model = load_model(self.model_path)
        self._det, self._cls, self._smooth = model["det"], model["cls"], model["smooth"]
        self._ring = np.zeros(self._smooth)
        self._total = 0.0
        self._p = 0.0
        self._raw = np.zeros(1)
        self._raw_cls = np.zeros(4)
        self._trace: list[np.ndarray] = []    # kept for finalize only; step outputs never read them
        self._retrace: list[np.ndarray] = []
        self._alarm = -1                       # first line with p_deg >= TAU

    def step(self, y: int, row_trace: np.ndarray, row_retrace: np.ndarray) -> tuple[float, np.ndarray]:
        """(p_deg, class_probs) after line y."""
        self._trace.append(np.array(row_trace, dtype=np.float32))
        self._retrace.append(np.array(row_retrace, dtype=np.float32))
        # float32 like the cached training measurements, so offline and harness numbers are the same
        f = self._measurer.step(row_trace, row_retrace).astype(np.float32).astype(np.float64)
        _temporal(f, int(y), self._px, self._S, self._g, self._x)
        x = self._x.astype(np.float32).astype(np.float64)
        _trees(x, *self._det, self._raw)
        slot = y % self._smooth
        self._total += self._raw[0] - self._ring[slot]
        self._ring[slot] = self._raw[0]
        if y >= FIRST_LINE:
            m = min(max(self._total / min(y + 1, self._smooth), -30.0), 30.0)
            self._p = max(self._p, 1.0 / (1.0 + math.exp(-m)))
        if self._alarm < 0 and self._p >= TAU:
            self._alarm = int(y)
        _trees(x, *self._cls, self._raw_cls)
        return self._p, class_probs(self._p, self._raw_cls)

    def finalize(self) -> dict[str, np.ndarray]:
        """After the last line: per-line tip radius and surface (nm) from Villarrubia per segment.

        The scan is split at the first alarm line (one segment if p_deg never reached TAU); see
        `copilot.detect.segment_tip`. Not causal, and not needed to be: the harness calls it after the scan.
        """
        from copilot.detect.segment_tip import reconstruct
        n = len(self._trace)
        return reconstruct(np.stack(self._trace), np.stack(self._retrace),
                           self._alarm if self._alarm >= 0 else n, self._px)


def class_probs(p_deg: float, raw: np.ndarray) -> np.ndarray:
    """Five class probabilities: 1 - p_deg for clean, p_deg shared among classes 1-4 by softmax(raw)."""
    e = np.exp(raw - raw.max())
    out = np.empty(5)
    out[0] = 1.0 - p_deg
    out[1:] = p_deg * e / e.sum()
    return out / out.sum()


def _self_check() -> None:
    """Contract of the scored interface on one generated scan; numbers on val come from `score(...)`."""
    from copilot.features.lines import measure_scan
    from copilot.official import datasets

    lab = datasets.label("tune", 2)  # abrupt fracture, beads, 1 nm/px
    scan = datasets.generate(lab)
    trace, retrace = scan["height_trace"], scan["height_retrace"]
    info = {"pixel_size_nm": lab["pixel_size_nm"], "n_columns": trace.shape[1]}

    def run(n_lines: int) -> tuple[np.ndarray, np.ndarray]:
        det = TipEventDetector(info)
        out = [det.step(y, trace[y], retrace[y]) for y in range(n_lines)]
        return np.array([p for p, _ in out]), np.stack([c for _, c in out])

    p, probs = run(trace.shape[0])
    assert p.shape == (trace.shape[0],) and probs.shape == (trace.shape[0], 5)
    assert np.all(p[:FIRST_LINE] == 0.0), "p_deg must be 0 before the earliest possible onset"
    assert np.all((p >= 0.0) & (p <= 1.0)) and np.all(np.diff(p) >= 0.0), "p_deg is a running maximum in [0, 1]"
    assert np.allclose(probs.sum(axis=1), 1.0) and np.all(probs >= 0.0)
    assert np.allclose(probs[:, 0], 1.0 - p), "clean probability is 1 - p_deg"
    p2, probs2 = run(trace.shape[0])
    assert np.array_equal(p, p2) and np.array_equal(probs, probs2), "two runs differ"
    cut = 500
    p3, probs3 = run(cut)
    assert np.array_equal(p[:cut], p3) and np.array_equal(probs[:cut], probs3), "output depends on later lines"
    model = load_model()
    X = temporal_scan(measure_scan(trace, retrace, lab["pixel_size_nm"]).astype(np.float32), lab["pixel_size_nm"])
    offline = accumulate(predict(X, model["det"])[:, 0], model["smooth"])
    assert np.array_equal(p, offline), "the detector class and the training path differ"
    import time
    from evaluation import metrics
    det = TipEventDetector(info)
    for y in range(trace.shape[0]):
        det.step(y, trace[y], retrace[y])
    t0 = time.perf_counter()
    out = det.finalize()
    seconds = time.perf_counter() - t0
    radius, surface = out["tip_radius_per_line"], out["surface"]
    assert radius.shape == (trace.shape[0],) and surface.shape == trace.shape
    assert radius.dtype == np.float32 and surface.dtype == np.float32
    assert np.isfinite(radius).all() and np.isfinite(surface).all() and radius.min() > 0.0
    assert det._alarm == int(np.flatnonzero(p >= TAU)[0]) and np.all(radius[:det._alarm] == 2.0)
    assert np.all(np.diff(radius[det._alarm:]) >= 0.0), "damage persists: radius is non-decreasing"
    again = TipEventDetector(info)
    for y in range(trace.shape[0]):
        again.step(y, trace[y], retrace[y])
    out2 = again.finalize()
    assert all(np.array_equal(out[k], out2[k]) for k in out), "finalize is not deterministic"
    on = lab["onset_line"]
    print(f"finalize {seconds:.1f} s: alarm line {det._alarm}, radius RMSE {metrics.radius_rmse(radius, scan['tip_radius_per_line'], on):.2f} nm "
          f"(nominal {metrics.radius_rmse(np.full_like(radius, 2.0), scan['tip_radius_per_line'], on):.2f}), surface RMSE "
          f"{metrics.surface_rmse(surface, scan['true_surface'], on):.2f} nm (channel mean "
          f"{metrics.surface_rmse(0.5 * (trace + retrace), scan['true_surface'], on):.2f})")
    print(f"{lab['scan_id']} (class {lab['degradation_class']}, onset {lab['onset_line']}): p_deg at the onset "
          f"{p[lab['onset_line'] - 1]:.3f}, 20 lines later {p[min(lab['onset_line'] + 20, p.size - 1)]:.3f}, "
          f"final {p[-1]:.3f}, class {int(np.argmax(probs[-1]))}")
    print("all checks passed")


if __name__ == "__main__":
    _self_check()
