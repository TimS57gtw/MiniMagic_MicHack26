"""What the viewer needs to judge a tip estimate: the error of the tip over the scan, and the scan with the tip removed.

    curve = error_curve(view, read_truth(folder / "truth_000.json"))   # simulation only
    remover = TipRemover(); image = remover.update(view)               # call again as lines arrive

Tip error, in nm: rms height difference of the estimated and the true tip, apex on apex, over the pixels where either of
the two lies less than `depth_nm` below its apex, both cut off at that depth (deeper parts cannot touch this sample).
`nominal` is the same for "the tip is still as delivered": an estimate is worth something where it stays below that line.

The true tip exists in simulations only. It is kept out of the log: estimators, the agent and the scan process never
read it. `truth_000.json` beside `scan_000.jsonl` holds it, for the viewer alone; whatever is drawn from it must say
"true tip known in simulation only".

Tip removal: the highest surface that fits the recorded heights, S(q) = min over recorded pixels p of I(p) - T(p - q),
where T is the tip of the line of p. So lines before and after a tip change are each corrected with their own tip. While
there is no estimate (just after a change) a line only limits the surface at its own pixels, so it is shown as recorded.
The newest lines still lack the lines below them and can become lower as the scan goes on. Lines recorded between
a tip change and its detection are corrected with the old tip. Noise pulls the result down a little, because it is a minimum.

Estimates: the height maps of `TipMap` records if the log has any, else the tip of the tracker records. After a tip
event an older estimate no longer counts.

Self-check: `conda run -n microhack python -m copilot.viewer.tip_compare`
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numba
import numpy as np

from copilot import contracts as c

__all__ = ["Truth", "write_truth", "read_truth", "tip_error_nm", "estimate_at", "error_curve", "TipRemover"]

BOX = (40, 72)                                            # half sides in px, as in track T's maps


# ----------------------------------------------------------------------------------------------------------
# the true tip, simulation only
# ----------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Truth:
    """tips: ((first line, TipParams), ...) in order, from line 0. depth_nm: how far down a tip can touch the sample."""
    tips: tuple
    depth_nm: float

    def tip(self, line: int) -> c.TipParams:
        return [t for first, t in self.tips if first <= line][-1]


def write_truth(path, tips, surface) -> Truth:
    """tips: one TipParams per line. surface: the true surface; its 0.1 to 99.9 % height range sets the depth."""
    tips = list(tips)
    changes = [(k, t) for k, t in enumerate(tips) if k == 0 or t != tips[k - 1]]
    truth = Truth(tuple(changes), float(np.ptp(np.percentile(surface, [0.1, 99.9]))))
    Path(path).write_text(json.dumps({"note": "true tip of a simulated scan, for the viewer only", "depth_nm": truth.depth_nm,
                                      "tips": [{"first_line": k, "tip": c.dumps(_Wrap(t))} for k, t in changes]}), "utf-8")
    return truth


def _Wrap(tip):
    return c.TipEvent(line=0, tip_after=tip)              # a record type that carries a TipParams through the log format


def read_truth(path) -> Truth | None:
    path = Path(path)
    if not path.exists():
        return None
    d = json.loads(path.read_text("utf-8"))
    return Truth(tuple((int(t["first_line"]), c.loads(t["tip"]).tip_after) for t in d["tips"]), float(d["depth_nm"]))


# ----------------------------------------------------------------------------------------------------------
# tip error
# ----------------------------------------------------------------------------------------------------------
def _kernel(tip, px: float, depth: float) -> tuple[np.ndarray, float]:
    """(kernel on the common box, depth down to which it is known)."""
    if isinstance(tip, c.TipMap):
        if abs(tip.pixel_size_nm - px) > 1e-6 * px:
            raise ValueError("the tip map has another pixel size than the scan")
        out = np.full((2 * BOX[0] + 1, 2 * BOX[1] + 1), -np.inf)
        hy, hx = (n // 2 for n in tip.kernel.shape)
        y, x = min(hy, BOX[0]), min(hx, BOX[1])
        out[BOX[0] - y:BOX[0] + y + 1, BOX[1] - x:BOX[1] + x + 1] = tip.kernel[hy - y:hy + y + 1, hx - x:hx + x + 1]
        return out, min(depth, tip.valid_depth_nm)
    return c.render_tip(tip, px, BOX), depth


def tip_error_nm(estimate, true: c.TipParams, px: float, depth_nm: float) -> float:
    """rms height difference, see the module text. estimate: TipParams or TipMap."""
    a, depth = _kernel(estimate, px, depth_nm)
    b, _ = _kernel(true, px, depth_nm)
    a, b = np.maximum(a, -depth), np.maximum(b, -depth)
    return float(np.sqrt(np.mean((a - b)[(a > -depth) | (b > -depth)] ** 2)))


def estimate_at(view, line: int):
    """The estimate in force after `line`: the newest TipMap, or the tracker's tip if the log has no maps. None if there
    is none yet, or none since the last tip event."""
    event = max((e.line for e in view.events if e.line <= line), default=0)
    if view.tip_maps:
        return next((m for m in reversed(view.tip_maps) if event <= m.line <= line), None)
    return next((t for t in reversed(view.tips[event:line + 1]) if t is not None), None)


def error_curve(view, truth: Truth) -> dict:
    """Per line, NaN where there is nothing: `estimate` and `nominal` (tip error in nm); `few_lines`: the estimate is a
    map that still looks at lines from before the last tip event."""
    n, px = view.header.n_lines, view.header.pixel_size_nm
    out = {"estimate": np.full(n, np.nan), "nominal": np.full(n, np.nan), "few_lines": np.zeros(n, bool)}
    cache: dict = {}
    for k in range(view.lines_done):
        true, est = truth.tip(k), estimate_at(view, k)
        for name, tip in (("nominal", view.header.nominal_tip), ("estimate", est)):
            if tip is not None:
                key = (id(tip) if isinstance(tip, c.TipMap) else tip, true)
                if key not in cache:
                    cache[key] = tip_error_nm(tip, true, px, truth.depth_nm)
                out[name][k] = cache[key]
        if isinstance(est, c.TipMap):
            out["few_lines"][k] = any(est.first_line < e.line <= est.line for e in view.events)
    return out


# ----------------------------------------------------------------------------------------------------------
# tip removal
# ----------------------------------------------------------------------------------------------------------
@numba.njit(parallel=True, cache=True)
def _limit(image, first, last, dy, dx, t, out):
    """out[q] = min(out[q], image[q + u] - T(u)) for the recorded rows first..last-1 only."""
    ny, nx = image.shape
    reach = np.max(np.abs(dy))
    lo, hi = max(0, first - reach), min(ny, last + reach)
    for y in numba.prange(lo, hi):
        for i in range(t.size):
            p = y + dy[i]
            if p < first or p >= last:
                continue
            for x in range(max(0, -dx[i]), min(nx, nx - dx[i])):
                v = image[p, x + dx[i]] - t[i]
                if v < out[y, x]:                         # False for a NaN pixel
                    out[y, x] = v


class TipRemover:
    """`update(view)` -> float64 (n_lines, n_px) with the tip removed, NaN in lines not scanned yet. Heights are the trace,
    levelled as in the viewer's image. The lines since the last tip event are computed again for each new estimate."""

    def __init__(self):
        self._scan = None

    def _start(self, view):
        shape = view.height_trace.shape
        self._scan, self._done, self._first, self._tip = view.header.scan_id, 0, 0, None
        self._closed, self._open = np.full(shape, np.inf), np.full(shape, np.inf)

    def _add(self, image, first, last, tip, px):
        if last <= first:
            return
        if tip is None:
            np.fmin(self._open[first:last], image[first:last], out=self._open[first:last])
            return
        relief = float(np.ptp(image[np.isfinite(image)]))
        if isinstance(tip, c.TipMap):
            k = tip.eroding_kernel()
        else:
            half = c.tip_half_width_px(tip, px, relief) if relief > 0 else 0
            k = c.render_tip(tip, px, (min(half, BOX[0]), min(half, BOX[1])))
        iy, ix = np.nonzero(k > -max(relief, 1e-9))       # a deeper point of the tip never touches
        _limit(image, first, last, iy - k.shape[0] // 2, ix - k.shape[1] // 2, k[iy, ix], self._open)

    def update(self, view) -> np.ndarray:
        from copilot.viewer.replay import _levelled

        if self._scan != view.header.scan_id or view.lines_done < self._done:
            self._start(view)
        n, px = view.lines_done, view.header.pixel_size_nm
        image = _levelled(view.height_trace)
        starts = sorted({0, *(e.line for e in view.events if e.line < n)})
        for first, last in zip(starts, starts[1:] + [n]):
            if last <= self._first or (last <= self._done and last != n):
                continue                                  # closed before
            if first > self._first:                       # a tip event: the lines before it are final
                self._closed = np.minimum(self._closed, self._open)
                self._open = np.full_like(self._open, np.inf)
                self._first, self._done, self._tip = first, first, None
            tip = estimate_at(view, last - 1)
            if tip is not self._tip and tip != self._tip:
                self._open[:] = np.inf
                self._done, self._tip = self._first, tip
            self._add(image, max(self._done, self._first), last, tip, px)
            self._done = last
        out = np.minimum(self._closed, self._open)
        out[~np.isfinite(out)] = np.nan
        out[n:] = np.nan
        return out


# ----------------------------------------------------------------------------------------------------------
def _self_check() -> int:
    import tempfile
    import time

    from copilot.mcp.real import spike_surface
    from copilot.samples.scan import sample_world
    from copilot.sim.afm_sim import NOISE_OFF
    from copilot.viewer.scan_view import ScanView

    n, px, change, seen = 160, 1.0, 70, 80
    surface = spike_surface((n, n), px, 5, 1)
    fresh = c.NOMINAL_TIP
    double = c.TipParams(radius_nm=4.0, lobes=(c.Lobe(12.0, -7.0, 1.0, 3.0, kind="apex"),))
    tips = [fresh] * change + [double] * (n - change)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "truth_000.json"
        made = write_truth(path, tips, surface)
        truth = read_truth(path)
        assert truth == made and truth.tips == ((0, fresh), (change, double)) and read_truth(Path(tmp) / "no.json") is None
    print(f"ok   truth file reads back equal; depth {truth.depth_nm:.1f} nm")

    as_map = lambda tip, line, first=0: c.TipMap(line, first, px, c.render_tip(tip, px, BOX), 25.0)
    round_ = c.TipParams(radius_nm=4.0)
    err = lambda a, b: tip_error_nm(a, b, px, truth.depth_nm)
    mirrored = c.TipParams(radius_nm=4.0, lobes=(c.Lobe(-12.0, 7.0, 1.0, 3.0, kind="apex"),))
    assert err(double, double) == 0 and err(as_map(double, 9), double) < 1e-5 and abs(err(fresh, double) - err(double, fresh)) < 1e-12
    assert err(fresh, double) > 1 and err(round_, double) > 1 and err(mirrored, double) > err(round_, double)
    print(f"ok   tip error: 0 for the true tip, nominal {err(fresh, double):.2f} nm, round tip of the right radius "
          f"{err(round_, double):.2f} nm, second apex on the wrong side {err(mirrored, double):.2f} nm")

    # a scan without noise; event seen 10 lines late, new tip known 16 lines after that
    world = sample_world(surface, tips, pixel_size_nm=px, line_rate_hz=0.5, noise=NOISE_OFF)
    recs = [world.step() for _ in range(n)]
    view, remover, steps = ScanView(), TipRemover(), []
    view.update([world.header])
    t = 0.0
    for k, rec in enumerate(recs):
        events = (c.TipEvent(line=k, kind="double_tip"),) if k == seen else ()
        view.update([rec, c.TrackerRecord(line=k, p_event=float(k >= seen), events=events)])
        if k == 15:
            view.update([as_map(fresh, k)])
        if k == seen + 16:
            view.update([as_map(double, k, first=20)])
        t0 = time.perf_counter()
        steps.append(remover.update(view))
        t = max(t, time.perf_counter() - t0) if k > 20 else 0.0
    assert estimate_at(view, 10) is None and estimate_at(view, seen) is None and estimate_at(view, n - 1) is view.tip_maps[-1]
    curve = error_curve(view, truth)
    e = curve["estimate"]
    assert np.isnan(e[:15]).all() and np.all(e[15:change] < 1e-5) and np.all(e[change:seen] > 1)
    assert np.isnan(e[seen:seen + 16]).all() and np.all(e[seen + 16:] < 1e-5)
    assert np.all(curve["nominal"][:change] == 0) and np.all(curve["nominal"][change:] > 1)
    assert not curve["few_lines"][:seen + 16].any() and curve["few_lines"][seen + 16:].all()
    print("ok   error curve: none before the first estimate and between a tip event and the next estimate, 0 with the true tip, "
          "above 0 between the change and its detection; 'few lines' marked")

    whole = TipRemover().update(view)
    assert np.allclose(steps[-1], whole, atol=1e-9) and np.isnan(steps[40][41:]).all() and np.isfinite(steps[40][:41]).all()
    from copilot.viewer.replay import _levelled
    image = _levelled(view.height_trace)
    assert np.nanmax(whole - image) < 1e-9
    part = slice(seen + 20, n - 20), slice(20, -20)
    rms = lambda z: float(np.std((z - surface)[part]))
    bad = ScanView()
    bad.update([world.header, *recs, c.TrackerRecord(line=seen, p_event=1.0, events=(c.TipEvent(line=seen),)), as_map(mirrored, n - 1)])
    before, after, wrong = rms(image), rms(whole), rms(TipRemover().update(bad))
    assert after < 0.7 * before and after < 0.7 * wrong, (before, after, wrong)
    print(f"ok   tip removal, line by line == all at once, never above the recorded image; error against the true surface after the "
          f"change {before:.2f} -> {after:.2f} nm, with a mirrored tip {wrong:.2f} nm; slowest update {1e3 * t:.0f} ms")
    print("all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(_self_check())
