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

Noise (all off by default; the DTMicroscope twin itself has none): per line, `loop_noise` (detector noise
in the error signal, filtered by the loop) and `sensor_noise` (white, on the recorded pixels); per scan,
`drift` (x/y in pixels/s, z in m/s), `pink` (1/f noise on the recorded height across the whole scan) and
`line_jump` (random per-line offsets). Pass `rng` (Generator or seed) for reproducible noise.
"""
from __future__ import annotations

import numba
import numpy as np

from dt_server import pi_trace_fast


@numba.njit(cache=True)
def pi_trace_noisy(trace, P, I, length, dz, noise):
    """`dt_server.pi_trace_fast` with `noise[i]` (m) added to the error the controller sees.

    The surface clamp uses the true surface: the noise is in the detector, not in the sample.
    """
    out = np.empty_like(trace)
    out[0] = trace[0]
    buf = np.zeros(length)
    acc = 0.0
    k = 0
    for i in range(len(trace) - 1):
        err = out[i] - trace[i] - dz + noise[i]
        acc += err - buf[k]
        buf[k] = err
        k = (k + 1) % length
        out[i + 1] = max(trace[i + 1], out[i] - P * err - I / 1e4 * acc)
    return out


@numba.njit(cache=True)
def pi_trace_piezo(trace, Kp, Ki, dz, f0, zeta, vmax, fs, nsub, noise):
    """Real-time PI controller driving a second-order Z piezo; returns the piezo position per sample.

    Command c = c0 - Kp*e - Ki*integral(e dt); piezo z'' = w0^2 (c - z) - 2 zeta w0 z', integrated with
    `nsub` semi-implicit Euler substeps per controller sample. vmax > 0 limits |z'| (m/s).
    noise: detector noise per sample (m), added to the error e.
    """
    out = np.empty_like(trace)
    w = 2 * np.pi * f0; dt = 1.0 / fs; h = dt / nsub
    z = trace[0] + dz; v = 0.0; c0 = z; integ = 0.0
    out[0] = z
    for i in range(len(trace) - 1):
        err = z - trace[i] - dz + noise[i]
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
             vmax: float = 0.0, Ki: float = 1000.0, Kp: float = 0.0, loop_noise: float = 0.0,
             sensor_noise: float = 0.0, rng: np.random.Generator | int | None = None) -> np.ndarray:
    """Recorded heights of one line scanned with PI feedback.

    row: true heights on the pixel grid (m). line_time: seconds per line (= 1 / scan_rate).
    speed: relative tip speed per pixel (any scale; None = constant). Other args as upstream `real_PI`.
    f0: Z-piezo resonance in Hz. None = ideal piezo and upstream controller (uses I, P, buffer_length).
    With f0: real-time PI (Ki in 1/s, Kp) drives the piezo; zeta: damping ratio; vmax: slew limit in m/s
    (0 = none). Use sample_rate >= ~10x the loop bandwidth (real controllers: 100 kHz and up).
    loop_noise: white detector noise std (m) per controller sample, added to the error the loop sees.
    sensor_noise: white Z-sensor noise std (m) per recorded pixel, added after feedback.
    rng: Generator or seed for the noise.
    """
    rng = np.random.default_rng(rng)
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
    noise = rng.normal(0, loop_noise, len(surf)) if loop_noise else np.zeros(len(surf))
    if f0 is None:
        z = pi_trace_noisy(surf, P, I, buffer_length, dz, noise) if loop_noise else \
            pi_trace_fast(surf, P, I, buffer_length, dz)
    else:
        nsub = max(1, int(np.ceil(20 * f0 / sample_rate)))   # >= 20 substeps per piezo period
        z = pi_trace_piezo(surf, float(Kp), float(Ki), float(dz), float(f0), float(zeta), float(vmax),
                           float(sample_rate), nsub, noise)
    out = np.bincount(pix, z, n) / np.bincount(pix, minlength=n)
    return out + rng.normal(0, sensor_noise, n) if sensor_noise else out


def pink_noise(n: int, rng: np.random.Generator) -> np.ndarray:
    """Unit-std 1/f noise of length n (power spectrum ~ 1/f), by FFT shaping of white noise."""
    F = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n)
    F[0] = 0; F[1:] /= np.sqrt(f[1:])
    x = np.fft.irfft(F, n)
    return x / x.std()


def pid_scan(scan: np.ndarray, scan_rate: float = 0.5, speed: np.ndarray | None = None,
             drift: tuple[float, float, float] = (0.0, 0.0, 0.0), pink: float = 0.0, line_jump: float = 0.0,
             line_jump_p: float = 1.0, rng: np.random.Generator | int | None = None, **kw) -> np.ndarray:
    """`pid_line` on every line, same orientation as upstream `real_PI` (lines are `scan.T` rows).

    drift: (vx, vy, vz) thermal drift; vx along the line and vy across lines in pixels/s, vz in m/s.
    x/y shift where the tip samples the surface (bilinear, edge values beyond the image); vz adds
    vz * t to the surface, so the loop tracks it. Time t = line index * line_time + time in line
    (pixel time assumes constant speed, also when `speed` is given).
    pink: std (m) of 1/f noise added to the recorded height, one series over the whole scan in scan order.
    line_jump: std (m) of a random z offset added to each recorded line with probability line_jump_p.
    rng: Generator or seed, shared by all noise sources (also `pid_line`'s).
    """
    rng = np.random.default_rng(rng)
    lines = scan.T.astype(float)
    nl, n = lines.shape
    T = 1.0 / scan_rate
    vx, vy, vz = drift
    if vx or vy or vz:
        from scipy.ndimage import map_coordinates
        t = (np.arange(nl)[:, None] + (np.arange(n) + 0.5) / n) * T   # time at each pixel (s)
        xi, yi = np.arange(n)[None, :] + vx * t, np.arange(nl)[:, None] + vy * t
        lines = map_coordinates(scan, [xi, yi], order=1, mode="nearest") if vx or vy else lines
        lines = lines + vz * t
    out = np.stack([pid_line(r, T, speed, rng=rng, **kw) for r in lines])
    if pink:
        out += pink * pink_noise(out.size, rng).reshape(out.shape)
    if line_jump:
        out += (rng.normal(0, line_jump, nl) * (rng.random(nl) < line_jump_p))[:, None]
    return out.T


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
    # noise options
    s = np.cumsum(np.random.default_rng(1).normal(0, 1e-9, (64, 16)), 0)
    for k in ({}, dict(sample_rate=1e5, f0=1e4, Ki=1000.0)):
        assert np.array_equal(pid_scan(s, **k), pid_scan(s, drift=(0, 0, 0), pink=0, line_jump=0, loop_noise=0,
                                                         sensor_noise=0, rng=3, **k)), "noise off: unchanged"
    nz = dict(loop_noise=1e-9, sensor_noise=1e-10, pink=1e-10, line_jump=1e-10, drift=(1.0, 0.5, 1e-10))
    assert np.array_equal(pid_scan(s, rng=5, **nz), pid_scan(s, rng=5, **nz)), "same seed: same scan"
    assert not np.array_equal(pid_scan(s, rng=5, **nz), pid_scan(s, rng=6, **nz)), "other seed: other scan"
    flat = np.zeros((256, 64)); sn = 1e-9
    # loop noise: the loop follows its error, so the recorded height moves by -noise low-passed to the loop
    # bandwidth (~Ki/2pi = 160 Hz: std ~ sn*sqrt(pi*160/1e5) = 0.07 sn), then averaged per pixel (7.8 ms,
    # ~8 loop time constants): expect a few % of sn, assert 0.01-0.5 sn
    lp = pid_scan(flat, sample_rate=1e5, f0=1e4, Ki=1000.0, loop_noise=sn, rng=0).std()
    li = pid_scan(flat, loop_noise=sn, rng=0)
    assert 0.01 * sn < lp < 0.5 * sn, lp / sn
    assert 0 < li.std() < 3 * sn and li.min() >= 0, "ideal path: noisy but never below the surface clamp"
    se = pid_scan(flat, sensor_noise=sn, rng=0).std()
    assert abs(se / sn - 1) < 0.1, se / sn                  # added once per pixel, so std = sn
    T = 2.0; ridge = np.zeros((256, 64)); ridge[100] = 1e-9  # ridge at x = 100 on every line
    pos = pid_scan(ridge, drift=(0.25, 0, 0)).argmax(0)     # sampled at x + vx t: appears at 100 - vx t
    sx = pos[0] - pos[-1]; ex = 0.25 * 63 * T
    assert abs(sx - ex) <= 1, (sx, ex)
    jumps = pid_scan(flat, line_jump=sn, rng=0).mean(0)
    assert abs(jumps.std() / sn - 1) < 0.3, jumps.std() / sn   # 64 lines: sample std within ~20 %
    sparse = pid_scan(flat, line_jump=sn, line_jump_p=0.2, rng=0).mean(0)
    assert 0.05 < np.mean(sparse != 0) < 0.4, "sparse line jumps"
    pn = pink_noise(2 ** 16, np.random.default_rng(0))
    f = np.fft.rfftfreq(len(pn))[1:]; psd = np.abs(np.fft.rfft(pn)[1:]) ** 2
    slope = np.polyfit(np.log(f), np.log(psd), 1)[0]
    assert -1.2 < slope < -0.8, slope
    print(f"ok: noise off bit-identical; seeds; loop noise 1 nm -> recorded std piezo {lp*1e9:.3f} nm, "
          f"ideal {li.std()*1e9:.3f} nm; sensor {se/sn:.3f} x std; drift shift {sx} px (exp {ex:.1f}); "
          f"line jumps std {jumps.std()/sn:.2f} x; pink slope {slope:.2f}")
    print(f"ok: step RMSE uniform {e_uni*1e9:.2f} nm, slowed {e_slow*1e9:.2f} nm; "
          f"smooth vs upstream max diff {d*1e9:.3f} nm")
