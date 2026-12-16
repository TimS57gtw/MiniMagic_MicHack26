"""Quality report of one scan: one Nanosurf `.nhf` file in, one page out. No reference image, no repeat scan, no other file needed.

    conda run -n microhack python -I copilot/quality/report_page.py scan.nhf [page.png]        # default: scan_quality.png in the current folder

On the page: the image, the noise grade and the lag grade (1 = perfect, 0.5 = error as high as the structure), the smallest detail a
repeat scan is expected to show again, the check for smoothed heights, and one sentence on what limits the scan. The same values are printed.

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
    out["verdict"] = _verdict(out)
    return out


def _verdict(q: dict) -> str:
    if q["raw_ok"] is False:
        return "The heights look smoothed after the scan, so the grades do not count. Use the raw data."
    if math.isnan(q["noise_grade"]):
        return "The scan cannot be graded."
    if q["mostly_noise"]:
        return "Mostly noise: the noise is at least as high as the structure."
    if not q["lag_assessed"]:
        return "Feedback lag could not be measured here. The noise grade is only half of the answer."
    gap = q["noise_grade"] - q["lag_grade"]
    if abs(gap) < CLOSE:
        return "Feedback lag and noise cost about the same."
    if gap > 0:
        return "Feedback lag costs more than noise: a slower scan or a higher gain is expected to help more than averaging."
    return "Noise costs more than feedback lag: averaging or a quieter setup is expected to help more than a higher gain."


def page(scan: dict, q: dict, path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ink, grey, blue, orange = "#191919", "#5a5a5a", "#257de0", "#f47230"
    with plt.rc_context({"font.size": 10.5, "text.color": ink, "axes.labelcolor": grey, "xtick.color": grey, "ytick.color": grey}):
        fig = plt.figure(figsize=(11.7, 8.3), facecolor="white")
        fig.text(0.05, 0.935, f"Scan quality: {scan.get('name', 'scan')}", fontsize=18, weight="bold")
        fig.text(0.05, 0.89, q["verdict"], fontsize=12.5)

        a = fig.add_axes((0.085, 0.27, 0.38, 0.56))
        z = level(plane_level(np.asarray(scan["height_trace"], float)))
        ny, nx = z.shape
        px, py = scan["pixel_size_nm"], scan.get("pixel_size_y_nm") or scan["pixel_size_nm"]
        lo, hi = np.percentile(z, (0.5, 99.5))
        im = a.imshow(z, cmap="gray", vmin=lo, vmax=hi, origin="lower", extent=(0, nx * px, 0, ny * py), interpolation="nearest")
        a.set(xlabel="nm (forward pass, tilt and line offsets removed)", ylabel="nm")
        bar = fig.colorbar(im, ax=a, fraction=0.046, pad=0.03)
        bar.set_label("height, nm")
        bar.outline.set_visible(False)

        b = fig.add_axes((0.585, 0.635, 0.365, 0.175))
        for y, key, color in ((1, "noise_grade", blue), (0, "lag_grade", orange)):
            v = q[key]
            color = "#c2c2c2" if q["raw_ok"] is False else color
            if math.isnan(v):
                b.text(0.02, y, "not measurable", va="center", color=grey)
                continue
            b.barh(y, v, height=0.42, color=color)
            b.text(v + 0.015, y, f"{v:.2f}", va="center", fontsize=13, weight="bold")
        b.set(xlim=(0, 1.0), ylim=(-0.5, 1.5), yticks=(0, 1), yticklabels=("feedback lag", "noise"), xlabel="1 = perfect, 0.5 = error as high as the structure")
        b.set_title("Grades" if q["raw_ok"] is not False else "Grades (do not count: smoothed heights)", loc="left", fontsize=12, color=ink)

        c = fig.add_axes((0.585, 0.27, 0.365, 0.235))
        ok = np.isfinite(q["curve"])
        c.axhline(THRESHOLD, color=grey, lw=1, ls=(0, (4, 3)))
        if ok.any():
            c.plot(SIZE_NM[ok], q["curve"][ok], color=blue, lw=2, marker="o", ms=5.5)
        if math.isfinite(q["detail_nm"]):
            c.axvline(q["detail_nm"], color=ink, lw=1.2)
        c.set(xscale="log", xlim=(130, 4), ylim=(0, 1.05), xticks=(100, 50, 20, 10, 5), xticklabels=("100", "50", "20", "10", "5"), xlabel="detail size, nm (right = finer)",
              ylabel="expected agreement")
        c.minorticks_off()
        c.set_title(f"Smallest repeatable detail: {q['detail_text']}", loc="left", fontsize=12, color=ink)
        for p, axis in ((b, "x"), (c, "y")):
            p.spines[["top", "right"]].set_visible(False)
            p.spines[["left", "bottom"]].set_color("#c2c2c2")
            p.grid(axis=axis, color="#ececec", lw=0.8)
            p.set_axisbelow(True)
            p.tick_params(length=0)
        b.tick_params(axis="y", labelcolor=ink)

        rate = scan.get("line_rate_hz")
        raw = {True: "passed (it misses light smoothing and smoothing across the lines only)", False: "FAILED, height and error signal do not fit together",
               None: "not possible"}[q["raw_ok"]]
        lag = "not measurable" if math.isnan(q["tracking_nm"]) else f"{q['tracking_nm']:.3f} nm"
        source = "heights alone: " + q["note"] if q["error_scale"] is None else f"error signal, factor {q['error_scale']:.2f}"
        text = [f"Noise {q['noise_nm']:.3f} nm, feedback lag {lag}, structure {q['signal_nm']:.3f} nm (rms). Line wander {q['wander_nm']:.2f} nm, not graded.",
                f"Scan: {nx} x {ny} px, {px:.3g} nm per pixel" + (f", {rate:g} lines per second" if rate else "") + f". Lag from the {source}.",
                f"Check for smoothing after the scan: {raw}.",
                "Repeatable is not the same as true: a blunt tip or a slow feedback loop repeats its error. The tip is not assessed."]
        for i, t in enumerate(text):
            fig.text(0.05, 0.165 - 0.034 * i, t, fontsize=9.8, color=grey)
        fig.savefig(path, dpi=150)
        plt.close(fig)


def show(name: str, q: dict) -> str:
    scale = "heights alone, " + q["note"] if q["error_scale"] is None else f"error factor {q['error_scale']:.3f}"
    return (f"{name}: noise grade {q['noise_grade']:.2f}, lag grade {q['lag_grade']:.2f}, smallest repeatable detail {q['detail_text']}, raw-data check "
            f"{ {True: 'passed', False: 'FAILED', None: 'not possible'}[q['raw_ok']]} ({scale})\n{q['verdict']}")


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
            page(x, y, Path(tmp) / f"{i}.png")
        report("pages", all((Path(tmp) / f"{i}.png").stat().st_size > 20_000 for i in range(4)), "4 pages written")
    if folder:
        _against_card(folder, report)
    print(f"FAILED: {', '.join(fails)}" if fails else "all checks passed")
    return 1 if fails else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Quality report of one Nanosurf .nhf scan: one page, no reference needed.")
    ap.add_argument("scan", nargs="?", help="the .nhf file; with --check: folder with the 40 files (optional)")
    ap.add_argument("out", nargs="?", help="picture to write (.png or .pdf); default <scan>_quality.png in the current folder")
    ap.add_argument("--error-scale", type=float, help="nm of height per nm of the error signal; default: fitted from the scan")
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
    page(scan, q, out)
    print(show(scan["name"], q) + f"\npage: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
