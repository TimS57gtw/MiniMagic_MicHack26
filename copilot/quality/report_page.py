"""Quality report of one scan: one Nanosurf `.nhf` file in, one page out. No reference image, no repeat scan, no other file needed.

    conda run -n microhack python -I copilot/quality/report_page.py scan.nhf [page.png]        # default: scan_quality.png in the current folder

In an Anaconda Prompt: conda activate microhack, then python -I copilot\\quality\\report_page.py scan.nhf

On the page, for readers who do not know the method: the image, noise grade and lag grade as 0 to 100 ("low noise", "tip follows the surface";
100 = perfect, 50 = error as high as the structure), the smallest detail a repeat scan is expected to show again, and one sentence on what to
change. No limit between good and poor is drawn, because no labels support one. The full numbers are printed in the terminal.

Error scale. The error signal is not in nm of height; `fit_error_scale` finds the factor from the scan itself. The report card of the 40
Nanosurf files (`results/track_q/report_card.py`) takes the median factor of a run of 8 files, a single file has only its own, so lag and noise
grades differ slightly from the card. --error-scale sets the factor by hand, e.g. the median of a run. If the fit is not
plausible (outside SCALE_OK, or residual above RESIDUAL_MAX; limits set by hand, the 40 files lie at 0.50 to 0.82 and up to 0.10), or the file has no
usable error signal, the grades come from the heights alone and the page says so. The check for smoothed heights does not depend on the factor and
runs whenever there is an error signal: smoothing can spoil the fit, so it must not depend on it. It misses light smoothing (0.5 px) and
smoothing across the lines only.

Tested on the 40 files of the "Roughness silicon" data only (WaveMode, 500 x 500 px, 2 nm per pixel). Other modes and sizes are read if the
loader can read them, but untested. The tip is not assessed.

Self-check (simulation): conda run -n microhack python -I copilot/quality/report_page.py --check
With the data, also against the report card: ... --check <folder with the 40 .nhf files>"""
from __future__ import annotations

import argparse
import csv
import math
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np

from copilot.quality import nhf
from copilot.quality.lateral import lateral_limits, tip_limit
from copilot.quality.nhf import plane_level
from copilot.quality.repeat import EDGES_NM, THRESHOLD, level, predict
from copilot.quality.score import fit_error_scale, quality_score

__all__ = ["assess", "page", "load"]

SCALE_OK = (0.2, 2.0)
RESIDUAL_MAX = 0.3
CLOSE = 0.02                                # grades nearer than this are called equal
SIZE_NM = np.sqrt(np.array(EDGES_NM[:-1]) * np.array(EDGES_NM[1:]))
KEYS = ("height_trace", "height_retrace", "error_trace", "error_retrace")


def load(path) -> dict:
    """The scan; only its heights if the error signal cannot be used (e.g. a setpoint that is not in volt)."""
    try:
        return nhf.load_nhf(path)
    except ValueError as exc:
        d = nhf.load_nhf(path, channels=("height",))
        return dict(d, error_note=str(exc))


def assess(scan: dict, error_scale: float | None = None) -> dict:
    """All numbers of the page. scan: height_trace, height_retrace in nm, pixel_size_nm, optional error_trace, error_retrace."""
    px = scan.get("pixel_size_nm")
    if not px:
        raise ValueError("the file does not give the scan size")
    chans = [scan.get(k) for k in KEYS]
    if any(a is None for a in chans[:2]):
        raise ValueError("forward and backward heights are needed")
    if not all(np.isfinite(a).all() for a in chans if a is not None):
        raise ValueError("the images hold invalid values (is the scan complete?)")
    note, scale, raw_ok = "", error_scale, None
    if chans[2] is None or chans[3] is None:
        note, scale = "no usable error signal", None
    else:
        raw_ok = quality_score(*chans, pixel_size_nm=px)["raw_ok"]                 # before the fit and with any factor: the result is the same
    if raw_ok is not None and scale is None:
        fit = fit_error_scale(*chans)
        scale = fit["error_scale"]
        if not (SCALE_OK[0] <= scale <= SCALE_OK[1] and fit["residual"] <= RESIDUAL_MAX):
            note, scale = f"error signal does not fit the heights (factor {scale:.2f}, residual {fit['residual']:.2f})", None
    q = (quality_score(*chans[:2], pixel_size_nm=px) if scale is None else quality_score(*chans, pixel_size_nm=px, error_scale=scale))
    out = {k: q[k] for k in ("noise_grade", "lag_grade", "within", "noise_nm", "tracking_nm", "signal_nm", "wander_nm", "lag_assessed", "mostly_noise")}
    out.update(raw_ok=raw_ok, error_scale=scale, note=note, curve=np.full(len(SIZE_NM), math.nan), detail_nm=math.nan, detail_at_limit=False)
    if abs((scan.get("pixel_size_y_nm") or px) / px - 1) < 0.01:                    # the detail bands need square pixels
        p = predict(*chans[:2], px)
        seen = np.flatnonzero(np.isfinite(p["curve"]))                             # bands this pixel and image size can show
        out["curve"] = p["curve"]
        if seen.size and seen[0] == 0:
            out["detail_nm"] = p["trusted_nm"]
            out["detail_at_limit"] = bool(np.all(p["curve"][seen] >= THRESHOLD))
    out["detail_text"] = ("not available for this pixel or image size" if math.isnan(out["detail_nm"]) else "none: no detail size is expected to repeat"
                          if math.isinf(out["detail_nm"]) else ("at most " if out["detail_at_limit"] else "") + f"{out['detail_nm']:.1f} nm")
    out.update({f"lateral_{k}": v for k, v in lateral_limits(*(chans if scale is not None else chans[:2]), pixel_size_nm=px, error_scale=scale or 1.0).items()})
    out.update(tip_radius_nm=math.nan, tip_size_nm=math.nan)
    if px <= 2.5 and out["signal_nm"] < 1.0 and abs((scan.get("pixel_size_y_nm") or px) / px - 1) < 0.01 and raw_ok is not False and not out["mostly_noise"]:      # nothing else was tested
        tip = tip_limit(*chans[:2], px)
        out.update(tip_radius_nm=tip["radius_nm"], tip_size_nm=tip["size_nm"])
    out["verdict"] = _verdict(out)
    return out


def _verdict(q: dict) -> str:
    """One sentence for a reader who does not know the method."""
    if q["raw_ok"] is False:
        return "This image was smoothed after the scan: use the original file."
    if math.isnan(q["noise_grade"]):
        return "This scan cannot be judged."
    if q["mostly_noise"]:
        return "Mostly noise: the noise is at least as strong as the structure."
    if not q["lag_assessed"]:
        return "Only the noise could be judged in this scan."
    gap = q["noise_grade"] - q["lag_grade"]
    if abs(gap) < CLOSE:
        return "Noise and slow feedback limit this scan about equally."
    return "To improve this scan: scan slower or raise the gain." if gap > 0 else "To improve this scan: reduce the noise, for example by averaging."


INK, GREY, BLUE, LIGHT = "#191919", "#5a5a5a", "#257de0", "#d9d9d9"


def _nice(length: float) -> float:
    """Largest of 1, 2, 5 x 10^n that is not longer."""
    ten = 10.0 ** math.floor(math.log10(length))
    return max(m * ten for m in (1, 2, 5) if m * ten <= length * (1 + 1e-9))


def _length(nm: float) -> str:
    return f"{nm / 1000:g} \u00b5m" if nm >= 1000 else f"{nm:g} nm"


def _image(ax, z, px: float, py: float, limits) -> None:
    """Image with a scale bar, no axes."""
    ny, nx = z.shape
    ax.imshow(z, cmap="gray", vmin=limits[0], vmax=limits[1], origin="lower", extent=(0, nx * px, 0, ny * py), interpolation="nearest")
    ax.set_axis_off()
    w, h = nx * px, ny * py
    bar = _nice(w / 4)
    from matplotlib.patches import Rectangle
    ax.add_patch(Rectangle((0.03 * w, 0.03 * h), bar + 0.04 * w, 0.105 * h, color="white", lw=0))
    ax.add_patch(Rectangle((0.05 * w, 0.05 * h), bar, 0.014 * h, color=INK, lw=0))
    ax.text(0.05 * w + bar / 2, 0.075 * h, _length(bar), ha="center", va="bottom", fontsize=13, color=INK)


def _scales(fig, box, q: dict) -> None:
    """Two sliders from poor to perfect."""
    ax = fig.add_axes(box)
    ax.set(xlim=(0, 1), ylim=(-0.75, 1.55))
    ax.set_axis_off()
    for y, name, key in ((1, "Low noise", "noise_grade"), (0, "Tip follows the surface", "lag_grade")):
        v = q[key]
        void = math.isnan(v) or q["raw_ok"] is False
        ax.text(0, y + 0.2, name, fontsize=14, color=INK, va="bottom")
        ax.plot([0, 1], [y, y], color=LIGHT, lw=11, solid_capstyle="butt")
        if void:
            ax.text(1, y + 0.2, "not judged", fontsize=14, color=GREY, va="bottom", ha="right")
            continue
        ax.plot([0, v], [y, y], color=BLUE, lw=11, solid_capstyle="butt")
        ax.text(1, y + 0.2, f"{100 * v:.0f} / 100", fontsize=16, weight="bold", color=INK, va="bottom", ha="right")
    ax.text(0, -0.3, "poor", fontsize=11.5, color=GREY, va="center")
    ax.text(1, -0.3, "perfect", fontsize=11.5, color=GREY, va="center", ha="right")


def _budget(fig, box, q: dict) -> None:
    """Structure and the errors as bars on one nm axis, in the language of the demo's error budget."""
    ax = fig.add_axes(box)
    void = q["raw_ok"] is False
    rows = (("Surface structure", "typical height, for comparison", q["signal_nm"], "#8a8a8a"), ("Error from noise", "random, different in every scan", q["noise_nm"], BLUE),
            ("Error from slow feedback", "the tip trails the surface", q["tracking_nm"], BLUE), ("Error from the tip shape", "", math.nan, BLUE))
    top = max([v for *_, v, _ in rows if math.isfinite(v)], default=1.0) or 1.0
    ax.set(xlim=(0, 1.28 * top), ylim=(3.6, -0.75))
    ax.set_axis_off()
    for y, (name, what, v, color) in enumerate(rows):
        ax.text(0, y - 0.3, name, fontsize=13.5, color=INK, va="bottom")
        ax.text(1.28 * top, y - 0.3, what, fontsize=10.5, color=GREY, va="bottom", ha="right")
        if void or math.isnan(v):
            ax.text(0, y, "not judged from a single scan" if y == 3 and not void else "not judged", fontsize=12.5, color=GREY, va="center")
            continue
        ax.barh(y, v, height=0.34, color=color)
        ax.text(v + 0.025 * top, y, f"{v:.2f} nm" if v >= 0.01 else f"{v:.3f} nm", fontsize=14, weight="bold", color=INK, va="center")


def _size_text(v: float, finest: float = 0.0) -> str:
    return ("≤ " if v <= finest * 1.001 else "") + (f"{v:.0f} nm" if v >= 9.95 else f"{v:.1f} nm")


def _sketch(fig, box, q: dict) -> None:
    """Cross-section of surface and tip with the numbers of this scan where they belong. Heights of noise band and feedback error are drawn in the measured
    proportion to the structure (up to a limit, so that the sketch stays readable); sideways nothing is to scale."""
    from matplotlib.patches import Polygon
    ORANGE, GROUND = "#e0601c", "#cfc8bd"
    ax = fig.add_axes(box)
    ax.set(xlim=(0, 100), ylim=(-23, 43))
    ax.set_axis_off()
    x = np.linspace(-20, 100, 2401)
    high, d = 10.0, 13.0                                                            # sketch height of the wide bumps (amplitude), width of the limiting detail
    blend = lambda a, b: 1 / (1 + np.exp(-(x - a) / 0.8)) * (1 - 1 / (1 + np.exp(-(x - b) / 0.8)))                                          # noqa: E731
    true = (high * np.cos(2 * np.pi * (x - 13) / 27) * blend(-40, 55) + (0.62 * high * np.cos(2 * np.pi * (x - 62) / d)) * blend(55, 82)
            + 0.28 * high * np.cos(2 * np.pi * (x - 84) / 4.0) * blend(82, 130))
    wide = (x > 0) & (x < 54)
    part = float(np.clip(q["tracking_nm"] / q["signal_nm"], 0.12, 0.6)) if math.isfinite(q["tracking_nm"]) else 0.0

    def trail(length):
        out, keep = np.empty_like(true), math.exp(-(x[1] - x[0]) / length)
        out[0] = true[0]
        for i in range(1, len(x)):
            out[i] = keep * out[i - 1] + (1 - keep) * true[i]
        return out
    seen = true
    if part:
        low, top = 0.05, 12.0
        for _ in range(30):                                                        # trailing length that gives the measured share of height error
            mid = (low + top) / 2
            seen = trail(mid)
            low, top = (mid, top) if np.std((seen - true)[wide]) < part * np.std(true[wide]) else (low, mid)
    band = high * 0.71 * float(np.clip(q["noise_nm"] / q["signal_nm"], 0.08, 0.6))
    show = x >= 0
    at = lambda y, where: float(np.interp(where, x, y))                                                                                      # noqa: E731
    ax.fill_between(x[show], -23, true[show], color=GROUND, lw=0)
    ax.plot(x[show], true[show], color="#8d857a", lw=1.6)
    ax.fill_between(x[show], (seen - band)[show], (seen + band)[show], color=BLUE, alpha=0.22, lw=0)
    ax.plot(x[show], seen[show], color=BLUE, lw=2.4)
    ax.text(1, -21.5, "real surface", fontsize=12, color="#5f574c", va="bottom")

    def arrow(a, b, color, both=True, lw=2.0):
        ax.annotate("", b, a, arrowprops=dict(arrowstyle="<|-|>" if both else "-|>", color=color, lw=lw, shrinkA=0, shrinkB=0, mutation_scale=13))

    def label(px, py, name, value, color, ha="center"):
        ax.text(px, py, value, fontsize=16, weight="bold", color=color, ha=ha, va="bottom")
        ax.text(px, py - 0.6, name, fontsize=11.5, color=INK, ha=ha, va="top", linespacing=1.25)

    # height of the structure
    top, foot = at(true, 13), at(true, 26.5)
    ax.plot([13, 22], [top, top], color=INK, lw=0.9, ls=(0, (3, 3)))
    ax.plot([18, 26.5], [foot, foot], color=INK, lw=0.9, ls=(0, (3, 3)))
    arrow((20, foot), (20, top), INK)
    ax.plot([20, 14], [top, 18.6], color=INK, lw=0.9)
    label(11, 24.5, "height of the\nsurface structure", f"{q['signal_nm']:.2f} nm", INK)
    # noise band
    where = 30.0
    ax.plot([where, 32], [at(seen, where) + band, 18.6], color=BLUE, lw=0.9)
    label(33, 24.5, "noise: the recorded\nline jitters", f"{q['noise_nm']:.2f} nm", BLUE)
    # tip, on its way down the second bump: it rests on the recorded line and hangs above the real surface
    home = 47.0
    u = np.linspace(-7.5, 7.5, 201)
    shape = np.where(np.abs(u) < 1.0, u ** 2 / 1.0, 2 * np.abs(u) - 1.0)
    rest = at(seen, home)
    ax.add_patch(Polygon(np.c_[home + u, rest + shape], closed=True, facecolor="#5a5a5a", edgecolor="none"))
    ax.text(home, rest + 10.6, "tip", fontsize=12.5, color="white", ha="center", va="center")
    arrow((home + 8.5, rest + 12.5), (home + 15, rest + 12.5), GREY, both=False, lw=1.6)
    ax.text(home + 11.7, rest + 13.4, "scan", fontsize=11, color=GREY, ha="center", va="bottom")
    if math.isfinite(q["tip_radius_nm"]):
        ax.text(home, 36.6, "no sign of\na blunt tip" if q["tip_radius_nm"] <= 40 else "tip shape:\nhardly known", fontsize=14, weight="bold", color=INK, ha="center", va="bottom", linespacing=1.2)
        ax.text(home, 35.6, f"radius at most {q['tip_radius_nm']:.0f} nm", fontsize=10.5, color=GREY, ha="center", va="top")
    # feedback
    if part:
        arrow((home, at(true, home)), (home, rest), ORANGE)
        ax.plot([home, home], [at(true, home), -12.4], color=ORANGE, lw=0.9)
    ax.text(home, -14.4, f"{q['tracking_nm']:.2f} nm" if part else "not measured", fontsize=16, weight="bold", color=ORANGE, ha="center", va="center")
    ax.text(home, -16.6, "slow feedback: the tip\ntrails the surface", fontsize=11.5, color=INK, ha="center", va="top", linespacing=1.25)
    # smallest reliable detail
    both, finest = q["lateral_both_nm"], q["lateral_finest_nm"]
    a, b = 62 + 0.0, 62 + d
    near = lambda c: float(x[np.argmax(np.where(np.abs(x - c) < 4, seen, -99))])                                                            # noqa: E731
    a, b = near(a + 1.5), near(b + 1.5)
    level_y = 15.5
    for c in (a, b):
        ax.plot([c, c], [at(seen, c) + band, level_y + 1.2], color=BLUE, lw=0.9, ls=(0, (3, 3)))
    arrow((a, level_y), (b, level_y), BLUE, lw=2.6)
    ax.text(b + 2.5, level_y + 5.2, "none" if not both < 199 else _size_text(both, finest), fontsize=26, weight="bold", color=BLUE, ha="left", va="center")
    ax.text(b + 2.5, level_y + 1.9, "smallest reliable\ndetail (sideways)", fontsize=11.5, color=INK, ha="left", va="top", linespacing=1.25)
    ax.text(91, -10.5, "finer detail is\nlost in the errors", fontsize=11, color="#5f574c", ha="center", va="center", linespacing=1.25)


def _page_e(fig, z, limits, q: dict, px: float, py: float) -> None:
    """Image and magnified part on the left, the sketch on the right."""
    from matplotlib.patches import Rectangle
    void = q["raw_ok"] is False or not math.isfinite(q["lateral_both_nm"]) or not q["signal_nm"] > 0
    a = fig.add_axes((0.04, 0.375, 0.285, 0.475))
    _image(a, z, px, py, limits)
    a.set_anchor("NW")
    if void:
        fig.text(0.36, 0.6, "not judged", fontsize=30, weight="bold", color=GREY)
        return
    both = q["lateral_both_nm"]
    ny, nx = z.shape
    n = int(np.clip(round(8 * both / px), 24, min(nx, ny) // 3))
    i, j, w = (ny - n) // 2, (nx - n) // 2, n * px
    c = fig.add_axes((0.04, 0.085, 0.153, 0.255))
    c.imshow(z[i:i + n, j:j + n], cmap="gray", vmin=limits[0], vmax=limits[1], origin="lower", extent=(0, w, 0, n * py), interpolation="nearest")
    c.set(xticks=(), yticks=())
    c.set_anchor("NW")
    c.spines[:].set(color=BLUE, linewidth=2)
    a.add_patch(Rectangle((j * px, i * py), w, n * py, fill=False, ec=BLUE, lw=2))
    if both < 199:
        c.add_patch(Rectangle((0.04 * w, 0.04 * w), max(both, 0.3 * w) + 0.06 * w, 0.2 * w, color="white", lw=0))
        c.add_patch(Rectangle((0.07 * w, 0.07 * w), both, 0.03 * w, color=BLUE, lw=0))
        c.text(0.07 * w, 0.12 * w, _size_text(both), fontsize=11, color=INK, va="bottom")
    fig.text(0.207, 0.325, "magnified", fontsize=11.5, color=GREY, va="top")
    _sketch(fig, (0.35, 0.085, 0.635, 0.775), q)


def _page_d(fig, a, z, limits, q: dict, px: float, py: float) -> None:
    """Right side of variant d: the budget in lateral size, a magnified square with the resulting size, the heights as a small line.
    f (default): design brief of the supervisor, image and cross-section with two bumps, result below (`_page_f`).
    e: image and magnified part, and a cross-section sketch of surface and tip with the numbers where they belong."""
    from matplotlib.patches import Rectangle
    both, finest, tip = q["lateral_both_nm"], q["lateral_finest_nm"], q["tip_size_nm"]
    void = q["raw_ok"] is False or math.isnan(both)
    coarse = not void and both >= 199.0
    fig.text(0.565, 0.845, "Smallest reliable detail", fontsize=14)
    fig.text(0.565, 0.815, "sideways (xy), bump to bump; noise and feedback together", fontsize=11, color=GREY)
    fig.text(0.565, 0.715, "not judged" if void else "none" if coarse else _size_text(both, finest), fontsize=40, weight="bold", color=GREY if void or coarse else BLUE)
    ax = fig.add_axes((0.565, 0.4, 0.395, 0.285))
    rows = [("Limited by noise alone", q["lateral_noise_nm"], BLUE), ("Limited by slow feedback alone", q["lateral_feedback_nm"], BLUE), ("Limited by the tip alone", tip, None)]
    top = max([v for _, v, _ in rows if math.isfinite(v) and v < 199.0] + [1.0])
    ax.set(xlim=(0, 1.5 * top), ylim=(2.45, -0.6))
    ax.set_axis_off()
    for y, (name, v, color) in enumerate(rows):
        ax.text(0, y - 0.2, name, fontsize=12.5, va="bottom")
        if void or math.isnan(v) or v >= 199.0:
            note = "surface too flat or too smooth to show it" if color is None and math.isinf(q["tip_radius_nm"]) else "no detail is free of it" if not void and v >= 199.0 else "not judged"
            ax.text(0, y + 0.05, note, fontsize=11.5, color=GREY, va="center")
        elif color is None:                                                        # only an upper bound is known
            ax.barh(y + 0.05, v, height=0.26, facecolor="white", edgecolor=BLUE, lw=1.4, ls=(0, (4, 3)))
            ax.text(v + 0.03 * top, y + 0.05, f"at most {v:.0f} nm", fontsize=13, weight="bold", va="center")
            ax.text(1.5 * top, y - 0.2, f"tip radius at most {q['tip_radius_nm']:.0f} nm", fontsize=10.5, color=GREY, va="bottom", ha="right")
        else:
            ax.barh(y + 0.05, v, height=0.26, color=color)
            ax.text(v + 0.03 * top, y + 0.05, _size_text(v, finest), fontsize=13, weight="bold", va="center")
    lag = "?" if math.isnan(q["tracking_nm"]) else f"{q['tracking_nm']:.2f}"
    if q["raw_ok"] is not False:
        fig.text(0.565, 0.1, f"Heights (z, rms)\nsurface structure {q['signal_nm']:.2f} nm\nerror by noise {q['noise_nm']:.2f} nm\nerror by slow feedback {lag} nm", fontsize=11.5, color=GREY, linespacing=1.6, va="bottom")
    if void or coarse:
        return
    ny, nx = z.shape
    n = int(np.clip(round(8 * both / px), 24, min(nx, ny) // 3))
    i, j, w = (ny - n) // 2, (nx - n) // 2, n * px
    c = fig.add_axes((0.785, 0.1, 0.175, 0.29))
    c.imshow(z[i:i + n, j:j + n], cmap="gray", vmin=limits[0], vmax=limits[1], origin="lower", extent=(0, w, 0, n * py), interpolation="nearest")
    c.set(xticks=(), yticks=())
    c.spines[:].set(color=BLUE, linewidth=2)
    c.add_patch(Rectangle((0.04 * w, 0.04 * w), max(both, 0.28 * w) + 0.06 * w, 0.2 * w, color="white", lw=0))
    c.add_patch(Rectangle((0.07 * w, 0.07 * w), both, 0.03 * w, color=BLUE, lw=0))
    c.text(0.07 * w, 0.12 * w, _size_text(both), fontsize=11, color=INK, va="bottom")
    a.add_patch(Rectangle((j * px, i * py), w, n * py, fill=False, ec=BLUE, lw=2))


def _detail_number(q: dict) -> str:
    return "none" if math.isinf(q["detail_nm"]) else "?" if math.isnan(q["detail_nm"]) else ("\u2264 " if q["detail_at_limit"] else "") + f"{q['detail_nm']:.1f} nm"


# layout f, from the design brief `results/supervisor/report_page_design_brief.md`: inches, type sizes in pt, colour roles
W_IN, H_IN, MARGIN, FONTS = 7.2, 4.05, 0.26, ["Segoe UI", "Arial", "DejaVu Sans"]
F_INK, F_GREY, F_RULE, F_BLUE, F_BAND, F_ORANGE, F_GROUND, F_EDGE = "#1a1a1a", "#5c5c5c", "#c9c9c9", "#1f6fd0", "#bcd6f5", "#d55e00", "#e3ddd3", "#7d756a"
HEAD, HERO, NUMBER, LABEL, SMALL = 16, 22, 12.5, 9, 7.5


def _trailing(true, step: float, gap: float, where, smooth: float):
    """Recorded line: the surface smoothed by a first-order lag and delayed until the largest height error in `where` is `gap`."""
    soft, a = np.empty_like(true), step / (smooth + step)
    soft[0] = true[0]
    for i in range(1, len(true)):
        soft[i] = soft[i - 1] + a * (true[i] - soft[i - 1])
    x = np.arange(len(true)) * step
    low, high = 0.0, 14.0
    for _ in range(30):
        mid = (low + high) / 2
        low, high = (mid, high) if (np.interp(x - mid, x, soft) - true)[where].max() < gap else (low, mid)
    return np.interp(x - high, x, soft)


def _profile(ax, q: dict) -> None:
    """Cross-section with two bumps of the same height. On the wide one noise band and feedback gap have their measured proportion to the structure. The narrow one has
    the limiting width: there the drawn errors together are 0.7 of its height, which is the definition in `lateral`. Sideways nothing is to scale, also not
    between the two bumps. The bumps are equally tall because the real scans do not show that wide structure is the tallest."""
    from matplotlib.patches import Polygon
    k = 10.0 / q["signal_nm"]
    noise = min(q["noise_nm"] * k, 6.0)
    lag = min(q["tracking_nm"] * k, 8.0) if math.isfinite(q["tracking_nm"]) else 0.0
    x, floor = np.linspace(0, 106, 2121), -12.5
    bump = lambda c, half: np.where(abs(x - c) < half, 5.0 * (1 + np.cos(np.pi * (x - c) / half)), 0.0)                                    # noqa: E731
    true = bump(41, 15) + bump(90, 6)
    rest = math.sqrt(max(7.0 ** 2 - noise ** 2, 1.0)) if lag else 0.0                                                      # feedback error that makes it 0.7 of 10
    left, right = x < 76, (x > 90) & (x < 106)
    seen = np.where(left, _trailing(np.where(left, true, 0), x[1], lag, (x > 41) & (x < 70), 3.0), _trailing(np.where(left, 0, true), x[1], rest, right, 1.2))
    ax.set(xlim=(0, 106), ylim=(floor, 22.5))
    ax.fill_between(x, floor, true, color=F_GROUND, lw=0)
    ax.fill_between(x, seen - noise, seen + noise, color=F_BAND, alpha=0.7, lw=0)
    ax.plot(x, true, color=F_EDGE, lw=1.1)
    ax.plot(x, seen, color=F_BLUE, lw=1.8)

    def arrow(a, b, color, lw=1.3):
        ax.annotate("", a, b, arrowprops=dict(arrowstyle="<->", color=color, lw=lw, shrinkA=0, shrinkB=0, mutation_scale=7))

    def label(px, py, value, name, ha="center"):
        ax.text(px, py, value, fontsize=NUMBER, weight="bold", ha=ha, va="bottom")
        ax.text(px, py - 0.3, name, fontsize=LABEL, ha=ha, va="top")
    arrow((9, -noise), (9, noise), F_BLUE, 1.4)
    label(1, 7.6, f"{q['noise_nm']:.2f} nm", "noise", "left")
    arrow((41, 0), (41, 10), F_INK, 1.5)
    label(31, 16.6, f"{q['signal_nm']:.2f} nm", "typical height")
    side = np.flatnonzero((x > 41) & (x < 62))
    i = int(side[np.argmax((seen - true)[side])]) if lag else int(np.searchsorted(x, 49))
    tx, ty = float(x[i]), float(seen[i])
    ax.add_patch(Polygon([[tx, ty], [tx - 3.2, ty + 10.5], [tx + 3.2, ty + 10.5]], closed=True, facecolor="#4d4d4d", edgecolor="none"))
    ax.text(tx, ty + 8.2, "tip", fontsize=SMALL, color="white", ha="center", va="center")
    ax.annotate("", (tx + 13, ty + 8.2), (tx + 5, ty + 8.2), arrowprops=dict(arrowstyle="-|>", color=F_GREY, lw=0.9, mutation_scale=7))
    ax.text(tx + 14, ty + 8.2, "scan", fontsize=SMALL, color=F_GREY, va="center")
    if lag:
        arrow((tx, true[i]), (tx, ty), F_ORANGE, 1.6)
        ax.plot([tx, tx], [true[i], -3.2], color=F_ORANGE, lw=0.8)
    label(tx, -7.4, f"{q['tracking_nm']:.2f} nm" if lag else "not measured", "feedback lag")
    both, top = q["lateral_both_nm"], max(10.0, float((seen + noise)[~left].max())) + 2.0
    for edge in (84, 96):
        ax.plot([edge, edge], [0.4, top + 0.8], color=F_INK, lw=0.7, ls=(0, (2, 2)))
    arrow((84, top), (96, top), F_INK)
    ax.text(90, top + 0.9, _size_text(both, q["lateral_finest_nm"]) if both < 199 else "none", fontsize=NUMBER, weight="bold", ha="center", va="bottom")
    ax.text(25, -5.2, "wider: reliable", fontsize=SMALL, color=F_GREY, ha="center", va="center")
    ax.text(90, -8.2, "narrower: unreliable", fontsize=SMALL, color=F_GREY, ha="center", va="center")


def _page_f(scan: dict, q: dict, z, limits, px: float, py: float, path) -> None:
    """Default page: image left, cross-section right, below it the magnified part and the result."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle

    def box(x, y, w, h):
        ax = fig.add_axes([x / W_IN, y / H_IN, w / W_IN, h / H_IN])
        ax.set_axis_off()
        return ax

    def text(x, y, s, **kw):
        return fig.text(x / W_IN, y / H_IN, s, va="baseline", **kw)

    def scale_bar(ax, width, bar, name, size, plate):
        ax.add_patch(Rectangle((0.04 * width, 0.04 * width), max(plate[0] * width, bar + 0.07 * width), plate[1] * width, facecolor="white", edgecolor="none"))
        ax.plot([0.075 * width, 0.075 * width + bar], [0.08 * width] * 2, color=F_INK, lw=2.6, solid_capstyle="butt")
        ax.text(0.075 * width, 0.11 * width, name, fontsize=size, va="bottom")
    with plt.rc_context({"font.family": FONTS, "text.color": F_INK}):
        fig = plt.figure(figsize=(W_IN, H_IN), facecolor="white")
        text(MARGIN, 3.74, f"Scan quality  |  {scan.get('name', 'scan')}", fontsize=LABEL, color=F_GREY)
        text(MARGIN, 3.40, q["verdict"], fontsize=HEAD, weight="bold")
        text(MARGIN, 0.14, "Judged from this one scan, without a reference. Sketch, not to scale.", fontsize=SMALL, color=F_GREY)
        side, y0, cut = 2.82, 0.40, 1.06
        ny, nx = z.shape
        wide, high = nx * px, ny * py
        a = box(MARGIN, y0, side, side)
        a.imshow(z, cmap="gray", vmin=limits[0], vmax=limits[1], origin="lower", extent=(0, wide, 0, high), interpolation="nearest")
        a.set_anchor("NW")
        scale_bar(a, wide, _nice(wide / 4), _length(_nice(wide / 4)), LABEL, (0.26, 0.15))
        x1 = MARGIN + side + 0.30
        both, void = q["lateral_both_nm"], q["raw_ok"] is False or not math.isfinite(q["lateral_both_nm"]) or not q["signal_nm"] > 0
        if void:
            text(x1, 2.2, "not judged", fontsize=HERO, weight="bold", color=F_GREY)
        else:
            _profile(box(x1, y0 + cut + 0.20, W_IN - MARGIN - x1, side - cut - 0.20), q)
            fig.add_artist(plt.Line2D([x1 / W_IN, (W_IN - MARGIN) / W_IN], [(y0 + cut + 0.10) / H_IN] * 2, color=F_RULE, lw=0.6))
            reliable = both < 199
            n = int(np.clip(round((6 * both if reliable else 0.1 * wide) / px), 24, min(nx, ny) // 3))
            i, j, w = (ny - n) // 2, (nx - n) // 2, n * px
            for color, lw in (("white", 2.6), (F_INK, 1.2)):
                a.add_patch(Rectangle((j * px, i * py), w, n * py, fill=False, edgecolor=color, lw=lw))
            c = box(x1, y0, cut, cut)
            c.imshow(z[i:i + n, j:j + n], cmap="gray", vmin=limits[0], vmax=limits[1], origin="lower", extent=(0, w, 0, n * py), interpolation="nearest")
            c.add_patch(Rectangle((0, 0), w, n * py, fill=False, edgecolor=F_INK, lw=2.4))
            size = _size_text(both, q["lateral_finest_nm"]) if reliable else "none"
            if reliable:
                scale_bar(c, w, both, size, SMALL, (0.40, 0.20))
            tx = x1 + cut + 0.16
            hero = text(tx, y0 + 0.66, size, fontsize=HERO, weight="bold")
            fig.canvas.draw()
            after = hero.get_window_extent().x1 / fig.dpi + 0.1
            text(after, y0 + 0.78, "smallest", fontsize=LABEL)
            text(after, y0 + 0.64, "reliable detail", fontsize=LABEL)
            r = q["tip_radius_nm"]
            if math.isfinite(r):
                text(tx, y0 + 0.24, "No sign of a blunt tip" if r <= 40 else "Tip shape: hardly known", fontsize=LABEL + 1, weight="bold")
                text(tx, y0 + 0.07, f"radius at most {r:.0f} nm", fontsize=SMALL, color=F_GREY)
            else:
                text(tx, y0 + 0.24, "Tip shape: not known", fontsize=LABEL + 1, weight="bold")
        fig.savefig(path, dpi=300, facecolor="white")
        plt.close(fig)


def page(scan: dict, q: dict, path, variant: str = "f") -> None:
    """variant a: image, two sliders, the detail size as a number. b: as a, with a magnified part of the image that shows this size.
    c: instead of the sliders the structure and the errors in nm as bars on one axis.
    d: the budget in lateral size (`lateral`), a magnified square with the resulting size, the heights as a small line."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    z = level(plane_level(np.asarray(scan["height_trace"], float)))
    ny, nx = z.shape
    px, py = scan["pixel_size_nm"], scan.get("pixel_size_y_nm") or scan["pixel_size_nm"]
    limits = np.percentile(z, (0.5, 99.5))
    if variant == "f":
        return _page_f(scan, q, z, limits, px, py, path)
    known = math.isfinite(q["detail_nm"]) and q["raw_ok"] is not False
    with plt.rc_context({"font.size": 12, "text.color": INK}):
        fig = plt.figure(figsize=(12, 7.2), facecolor="white")
        fig.text(0.04, 0.955, f"Scan quality: {scan.get('name', 'scan')}", fontsize=12.5, color=GREY)
        fig.text(0.04, 0.9, q["verdict"], fontsize=20, weight="bold")
        fig.text(0.04, 0.045, "Judged from this one scan, without a reference." + (" Typical heights (rms)." if variant == "c" else "" if variant == "d" else " Sketch, not to scale. Heights are typical values (rms)." if variant == "e" else " Wear of the tip is not judged."), fontsize=11, color=GREY)
        if variant == "e":
            _page_e(fig, z, limits, q, px, py)
            fig.savefig(path, dpi=150)
            plt.close(fig)
            return
        a = fig.add_axes((0.04, 0.1, 0.465, 0.765))
        _image(a, z, px, py, limits)
        a.set_anchor("W")
        if variant == "d":
            _page_d(fig, a, z, limits, q, px, py)
            fig.savefig(path, dpi=150)
            plt.close(fig)
            return
        if variant == "c":
            _budget(fig, (0.565, 0.335, 0.395, 0.54), q)
        else:
            _scales(fig, (0.565, 0.53, 0.395, 0.335), q)
        fig.text(0.565, 0.265 if variant == "c" else 0.425, "Smallest detail that a second scan shows again", fontsize=14)
        number = _detail_number(q) if q["raw_ok"] is not False else "not judged"
        if variant != "b" or not known:
            fig.text(0.565, 0.14 if variant == "c" else 0.285, number, fontsize=40 if variant == "c" else 46, weight="bold", color=BLUE if known else GREY)
        else:
            fig.text(0.565, 0.325, number, fontsize=32, weight="bold", color=BLUE)
            n = int(np.clip(round(16 * q["detail_nm"] / px), 24, min(nx, ny) // 3))
            i, j = (ny - n) // 2, (nx - n) // 2
            c = fig.add_axes((0.785, 0.1, 0.175, 0.29))
            c.imshow(z[i:i + n, j:j + n], cmap="gray", vmin=limits[0], vmax=limits[1], origin="lower", extent=(0, n * px, 0, n * py), interpolation="nearest")
            c.set(xticks=(), yticks=())
            c.spines[:].set(color=BLUE, linewidth=2)
            w = n * px
            c.add_patch(Rectangle((0.05 * w, 0.05 * w), q["detail_nm"] + 0.06 * w, 0.09 * w, color="white", lw=0))
            c.add_patch(Rectangle((0.08 * w, 0.08 * w), q["detail_nm"], 0.03 * w, color=BLUE, lw=0))
            a.add_patch(Rectangle((j * px, i * py), n * px, n * py, fill=False, ec=BLUE, lw=2))
            fig.text(0.565, 0.155, f"Blue bar: this size, in the\nmagnified blue square\n({_length(float(f'{w:.0f}'))} wide)", fontsize=12, color=GREY, linespacing=1.45)
        fig.savefig(path, dpi=150)
        plt.close(fig)


def show(name: str, q: dict) -> str:
    """The numbers behind the page, for the terminal."""
    lag = "lag not measurable" if math.isnan(q["tracking_nm"]) else f"feedback lag {q['tracking_nm']:.3f} nm"
    scale = "heights alone, " + q["note"] if q["error_scale"] is None else f"error factor {q['error_scale']:.3f}"
    return (f"{name}: noise grade {q['noise_grade']:.2f}, lag grade {q['lag_grade']:.2f}, smallest repeatable detail {q['detail_text']}\n"
            f"  rms: structure {q['signal_nm']:.3f} nm, noise {q['noise_nm']:.3f} nm, {lag}; line wander {q['wander_nm']:.2f} nm, not graded\n"
            f"  lateral, limited by: noise {q['lateral_noise_nm']:.1f} nm, feedback {q['lateral_feedback_nm']:.1f} nm, both {q['lateral_both_nm']:.1f} nm; tip radius at most {q['tip_radius_nm']:.0f} nm, size at most {q['tip_size_nm']:.1f} nm\n"
            f"  check for smoothing { {True: 'passed', False: 'FAILED', None: 'not possible'}[q['raw_ok']]} ({scale})\n{q['verdict']}")


def _against_card(folder, report) -> None:
    """Every file alone against `report_card.csv`, where the error factor is the median of the run."""
    from scipy import ndimage
    with open(ROOT / "results/track_q/report_card.csv", encoding="utf-8") as f:
        card = {r["file"]: r for r in csv.DictReader(f)}
    rows = []
    for p in nhf.list_files(folder):
        if p.stem not in card:
            continue
        q, r = assess(load(p)), card[p.stem]
        rows.append((p.stem, r["run"], q["lag_grade"] - float(r["lag_grade"]), q["noise_grade"] - float(r["noise_grade"]), q["detail_nm"] / float(r["trusted_detail_predicted_nm"]) - 1,
                     str(q["raw_ok"]) == r["raw_data_check"], q["noise_grade"] > q["lag_grade"], q["error_scale"] is not None, q["lag_grade"]))
    lag, noise, detail = (np.array([r[i] for r in rows]) for i in (2, 3, 4))
    for name, d in (("lag", lag), ("noise", noise)):
        i = int(np.argmax(np.abs(d)))
        print(f"     {name} grade, single file minus report card: median size {np.median(np.abs(d)):.4f}, 95 % below {np.percentile(np.abs(d), 95):.4f}, largest {d[i]:+.4f} "
              f"({rows[i][0]})")
    for run in dict.fromkeys(r[1] for r in rows):
        v = [r[8] for r in rows if r[1] == run]
        print(f"     {run}: lag grade of single files {min(v):.3f} to {max(v):.3f}")
    smoothed = []
    for p in nhf.list_files(folder):
        d = load(p)
        smoothed.append(assess(dict(d, **{k: ndimage.gaussian_filter(d[k], 1.0) for k in KEYS[:2]}))["raw_ok"] is False)
    report("real files smoothed by 1 px", all(smoothed), f"recognised in {sum(smoothed)} of {len(smoothed)}")
    report("same files as the card", len(rows) == len(card) == 40, f"{len(rows)} files")
    report("grades near the card", np.abs(lag).max() < 0.03 and np.abs(noise).max() < 0.03, "all within 0.03")
    report("detail as in the card", np.abs(detail).max() < 1e-3, f"largest difference {100 * np.abs(detail).max():.2f} %")
    report("raw-data check, limiting part, own error factor", all(r[5] and r[6] and r[7] for r in rows), "same raw-data result, lag named first, fit plausible in every file")


def _self_check(folder=None) -> int:
    from scipy import ndimage

    from copilot.samples.silicon_wave import silicon_wave_scan
    fails = []

    def report(tag, ok, text):
        print(f"{'ok  ' if ok else 'FAIL'} {tag}: {text}", flush=True)
        if not ok:
            fails.append(tag)

    s = silicon_wave_scan(1)
    scan = {"name": "simulated", "pixel_size_nm": 2.0, **{k: s[k] for k in KEYS}}
    q = assess(scan)
    report("simulated scan", q["raw_ok"] is True and q["error_scale"] is not None and q["lag_assessed"], show("simulated", q).replace("\n", " "))
    f = assess(dict(scan, **{k: ndimage.gaussian_filter(s[k], 1.5) for k in KEYS[:2]}))
    report("smoothed heights", f["raw_ok"] is False and f["error_scale"] is None and "smoothed" in f["verdict"], f"{f['verdict']} ({f['note']})")
    h = assess({k: v for k, v in scan.items() if not k.startswith("error")})
    report("no error signal", h["raw_ok"] is None and h["error_scale"] is None and "no usable" in h["note"] and abs(h["noise_grade"] - q["noise_grade"]) < 0.05,
           f"noise {h['noise_grade']:.2f}, lag {h['lag_grade']:.2f}")
    rng = np.random.default_rng(0)
    r = assess(dict(scan, **{k: rng.normal(0, 0.1, s[k].shape) for k in KEYS}))
    report("pure noise", r["error_scale"] is None and r["mostly_noise"] and math.isinf(r["detail_nm"]), f"{r['verdict']} {r['note']}; detail {r['detail_text']}")
    w = assess(dict(scan, pixel_size_nm=10.0))
    report("coarse pixels", math.isfinite(w["detail_nm"]) and w["detail_nm"] > 15, f"10 nm per pixel: detail {w['detail_text']}")
    with tempfile.TemporaryDirectory() as tmp:
        for i, (x, y) in enumerate(((scan, q), (scan, f), (scan, r), ({k: v for k, v in scan.items() if not k.startswith("error")}, h))):
            for v in "abcdef":
                page(x, y, Path(tmp) / f"{i}{v}.png", v)
        report("pages", all((Path(tmp) / f"{i}{v}.png").stat().st_size > 20_000 for i in range(4) for v in "abcdef"), "24 pages written")
    if folder:
        _against_card(folder, report)
    print(f"FAILED: {', '.join(fails)}" if fails else "all checks passed")
    return 1 if fails else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Quality report of one Nanosurf .nhf scan: one page, no reference needed.")
    ap.add_argument("scan", nargs="?", help="the .nhf file; with --check: folder with the 40 files (optional)")
    ap.add_argument("out", nargs="?", help="picture to write (.png or .pdf); default <scan>_quality.png in the current folder")
    ap.add_argument("--error-scale", type=float, help="nm of height per nm of the error signal; default: fitted from the scan")
    ap.add_argument("--variant", choices=("a", "b", "c", "d", "e", "f"), default="f", help="layout of the page")
    ap.add_argument("--check", action="store_true", help="self-check")
    args = ap.parse_args(argv)
    if args.check:
        return _self_check(args.scan)
    if not args.scan:
        ap.error("give a .nhf file")
    try:
        scan = load(args.scan)
        q = assess(scan, args.error_scale)
    except (OSError, ValueError, KeyError) as exc:
        print(f"cannot grade {args.scan}: {exc}", file=sys.stderr)
        return 1
    if "error_note" in scan:
        q["note"] = "no usable error signal"
    out = Path(args.out or f"{scan['name']}_quality.png")
    page(scan, q, out, args.variant)
    print(show(scan["name"], q) + f"\npage: {out.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
