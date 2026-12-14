"""Feedback-loop (PI) artefact for DTMicroscope scans, without Fourier resampling ringing.

Upstream `afm_artefacts.real_PI` resamples each line with `scipy.signal.resample` (Fourier, periodic).
At sharp edges that adds Gibbs ringing before the feedback loop, so the tip rises before reaching a step,
plateaus overshoot ~15 % and flat areas dip. This version:

- upsamples the surface with linear interpolation (no new extrema),
- lets the tip speed vary along the line (per-pixel relative speed, same total line time),
- records each pixel as the mean of the controller samples taken while the tip is inside that pixel.

The controller itself is the same as upstream (`dt_server.pi_trace_fast` == `afm_artefacts.PI_trace`).

Optional Z-piezo model (`f0` given): a real-time PI controller (position form, `Kp` dimensionless,
`Ki` in 1/s, so results do not depend on `sample_rate` beyond discretisation) drives a damped second-order
piezo (resonance `f0`, damping `zeta`, optional slew limit `vmax`). The recorded height is the piezo
position, as a real AFM's Z sensor reports it. The error is linear (err = z - surface - dz, contact-like
deflection), without upstream's "tip never below surface" clamp.

Why not upstream's controller with a piezo: upstream adds I/1e4 * (sum of the last 40 errors) to the height
every sample, a windowed double integrator. It is only stable because of that clamp; without it, it diverges
for I >~ 50 whatever the piezo does (tested). Its gains also count per sample: to change `sample_rate` with
the same loop strength, scale `I` by (2000 / sample_rate)**2 and `buffer_length` by sample_rate / 2000.
"""
from __future__ import annotations

import numba
import numpy as np

from dt_server import pi_trace_fast


@numba.njit(cache=True)
def pi_trace_piezo(trace, Kp, Ki, dz, f0, zeta, vmax, fs, nsub):
    """Real-time PI controller driving a second-order Z piezo; returns the piezo position per sample.

    Command c = c0 - Kp*e - Ki*integral(e dt); piezo z'' = w0^2 (c - z) - 2 zeta w0 z', integrated with
    `nsub` semi-implicit Euler substeps per controller sample. vmax > 0 limits |z'| (m/s).
    """
    out = np.empty_like(trace)
    w = 2 * np.pi * f0; dt = 1.0 / fs; h = dt / nsub
    z = trace[0] + dz; v = 0.0; c0 = z; integ = 0.0
    out[0] = z
    for i in range(len(trace) - 1):
        err = z - trace[i] - dz
        integ += err * dt
        c = c0 - Kp * err - Ki * integ
        for _ in range(nsub):
            v += (w * w * (c - z) - 2 * zeta * w * v) * h
            if vmax > 0:
                v = min(max(v, -vmax), vmax)
            z += v * h
        out[i + 1] = z
    return out


def pid_line(row: np.ndarray, line_time: float = 2.0, speed: np.ndarray | None = None,
             sample_rate: float = 2000.0, I: float = 10.0, P: float = 0.0, dz: float = 0.0,
             buffer_length: int = 40, f0: float | None = None, zeta: float = 0.1,
             vmax: float = 0.0, Ki: float = 1000.0, Kp: float = 0.0) -> np.ndarray:
    """Recorded heights of one line scanned with PI feedback.

    row: true heights on the pixel grid (m). line_time: seconds per line (= 1 / scan_rate).
    speed: relative tip speed per pixel (any scale; None = constant). Other args as upstream `real_PI`.
    f0: Z-piezo resonance in Hz. None = ideal piezo and upstream controller (uses I, P, buffer_length).
    With f0: real-time PI (Ki in 1/s, Kp) drives the piezo; zeta: damping ratio; vmax: slew limit in m/s
    (0 = none). Use sample_rate >= ~10x the loop bandwidth (real controllers: 100 kHz and up).
    """
    row = np.asarray(row, float)
    n = len(row)
    dwell = 1.0 / (np.ones(n) if speed is None else np.asarray(speed, float))
    dwell *= line_time / dwell.sum()                        # seconds spent in each pixel
    if dwell.min() * sample_rate < 1:
        raise ValueError("tip too fast: a pixel gets less than one controller sample")
    edges = np.concatenate([[0.0], np.cumsum(dwell)])       # time the tip enters each pixel
    t = (np.arange(int(round(line_time * sample_rate))) + 0.5) / sample_rate
    pix = np.searchsorted(edges, t, side="right") - 1       # pixel the tip is in at each sample
    x = pix - 0.5 + (t - edges[pix]) / dwell[pix]           # position in pixel units (centres at 0..n-1)
    surf = np.interp(x, np.arange(n), row)
    if f0 is None:
        z = pi_trace_fast(surf, P, I, buffer_length, dz)
    else:
        nsub = max(1, int(np.ceil(20 * f0 / sample_rate)))   # >= 20 substeps per piezo period
        z = pi_trace_piezo(surf, float(Kp), float(Ki), float(dz), float(f0), float(zeta), float(vmax),
                           float(sample_rate), nsub)
    return np.bincount(pix, z, n) / np.bincount(pix, minlength=n)


def pid_scan(scan: np.ndarray, scan_rate: float = 0.5, speed: np.ndarray | None = None, **kw) -> np.ndarray:
    """`pid_line` on every line, same orientation as upstream `real_PI` (lines are `scan.T` rows)."""
    return np.stack([pid_line(r, 1.0 / scan_rate, speed, **kw) for r in scan.T]).T


if __name__ == "__main__":  # self-check
    from DTMicroscope.base.afm_artefacts import real_PI

    step = np.zeros(256); step[100:140] = 50e-9
    out = pid_line(step)
    # pixel 99 legitimately sees the start of the linear ramp between pixel centres 99 and 100
    assert np.all(out[:99] == 0), "causality: tip must not rise before the step"
    assert out.max() <= 50e-9 + 1e-18 and out.min() >= 0, "no overshoot / undershoot from resampling"
    assert np.allclose(pid_line(np.full(256, 7e-9)), 7e-9), "flat surface is recorded exactly"
    slow = np.ones(256); slow[90:150] = 0.25
    e_uni, e_slow = [np.sqrt(np.mean((pid_line(step, speed=s) - step)[90:150] ** 2)) for s in (None, slow)]
    assert e_slow < e_uni, "slowing down over the step must reduce its error"
    x = np.linspace(0, 2 * np.pi, 256, endpoint=False)
    smooth = np.tile(20e-9 * np.sin(3 * x), (4, 1)).T       # smooth periodic lines: both methods agree
    d = np.abs(pid_scan(smooth) - real_PI(smooth)).max()
    assert d < 0.5e-9, d
    # piezo model
    fl = pid_line(np.full(256, 7e-9), f0=1e4, dz=5e-9, sample_rate=1e5)
    assert np.allclose(fl, 12e-9, atol=1e-15), "flat surface: piezo settles at surface + dz"
    r = lambda **k: np.sqrt(np.mean((pid_line(step, sample_rate=1e5, **k) - step) ** 2))
    e_lo, e_hi = r(f0=1e4, Ki=300.0), r(f0=1e4, Ki=3000.0)
    assert e_hi < e_lo, "more integral gain must track a step better (stable regime)"
    lim = 2 * 0.05 * 2 * np.pi * 1e3                         # Routh limit for I control: Ki < 2 zeta w0
    with np.errstate(over="ignore", invalid="ignore"):
        e_in, e_out = r(f0=1e3, zeta=0.05, Ki=0.8 * lim), r(f0=1e3, zeta=0.05, Ki=1.1 * lim)
    assert e_in < 5e-9 and not e_out < 1e-6, "loop must be stable below and diverge above Ki = 2 zeta w0"
    a = pid_line(step, sample_rate=1e5, f0=1e4, Ki=3000.0); b = pid_line(step, sample_rate=4e5, f0=1e4, Ki=3000.0)
    assert np.abs(a - b).max() < 0.5e-9, "real-time gains: result must not depend on the controller clock"
    print(f"ok: piezo step RMSE Ki 300 {e_lo*1e9:.2f} nm, Ki 3000 {e_hi*1e9:.2f} nm; "
          f"f0 1 kHz/zeta 0.05: stable at 0.8x Routh limit ({e_in*1e9:.2f} nm), diverges at 1.1x; clock 100 vs 400 kHz "
          f"{np.abs(a-b).max()*1e9:.3f} nm")
    print(f"ok: step RMSE uniform {e_uni*1e9:.2f} nm, slowed {e_slow*1e9:.2f} nm; "
          f"smooth vs upstream max diff {d*1e9:.3f} nm")
