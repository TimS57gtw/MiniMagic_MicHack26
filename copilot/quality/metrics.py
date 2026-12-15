"""Reference-free quality candidates for one AFM scan: trace/retrace pair plus (optional) error channels.

Track Q, challenge 1.12. `analyse` turns the four images of one scan into a flat dict of scalars (the
candidates the metric bench ranks against the true image error), `spectra` returns the same quantities per
fast-axis spatial frequency, `truth` computes the true error of a simulated scan against its noise-free
contact image. Nothing here is fitted to a data set and nothing needs a reference image.

Data model (all arrays (ny, nx) in nm, stored by position: row = line, column = fast-axis pixel)
    T, R        height trace / retrace          E_T, E_R    error trace / retrace (deflection - setpoint)
    T + E_T = h + n   (contact height h = surface dilated by the tip, plus distance disturbance and sensor
    noise), so U = T + E is the "tracking-corrected" image. The loop lags: T is h filtered causally in +x,
    R in -x. First-order loop with lag length delta (px), k in rad/px:
        T^ = h^ / (1 + i k delta),  R^ = h^ / (1 - i k delta),  E_T^ = h^ i k delta / (1 + i k delta)
    The tracking error is direction-odd; arg(T^ conj(R^)) = -2 atan(k delta), about -2 k delta at small k.

Fixed preprocessing (part of the metric)
    Crop `edge_px` columns on both sides of every channel; fit one least-squares plane to M = (T + R) / 2
    and subtract it from T and R (not from the errors). No per-line levelling: the line means are the k = 0
    part and get their own estimators.

Fast-axis spectra (k > 0), per line: remove the line mean, Hann window, rfft; one-sided power normalised
so that the sum over k > 0 is the mean variance per pixel (window power compensated). Averages over the
L lines: P_T, P_R, C_TR = <T^ conj(R^)>, the same for the errors (C_E) and for U (C_U). The magnitude of an
averaged cross-spectrum needs no registration but is biased upward by about sqrt(P_a P_b / L) where
nothing is coherent: |C|_d = sqrt(max(|C|^2 - (P_a P_b - |C|^2) / (L - 1), 0)). (This is the unbiased
coherence estimate (L g^2 - 1) / (L - 1). Subtracting P_a P_b / L instead would leave a noise floor of
P / (2 L) under a fully coherent signal, i.e. cap the measurable signal-to-noise ratio at 2 L.)
    S_rep  = |C_TR|_d                    power both passes share (repeatable)
    N      = max((P_T + P_R)/2 - S_rep, 0)   pass-independent noise power in one height image
    Trk    = |C_E|_d                     tracking-error power of one pass (error-channel noise drops out)
    S_true = |C_U|_d                     power of the true contact surface
    pair_shift_px: weighted linear fit of arg(C_TR) = -k s over bins with coherence > 0.5 (the lateral
                   shift that registers the pair; positive = trace displaced towards +x, as a lag does)
    lag_px:        weighted fit of arg(C_TR) = -2 atan(k delta) over the same bins (first-order loop).
                   |pair_shift_px| / 2 is the small-k limit of the same number and reads low once
                   k delta is not small (reported as lag_lin_px). lag_fit_ratio = squared phase residual
                   of the first-order fit over that of the linear fit: below 1 the phase bends like a
                   loop lag, above 1 it is straight like a pure lateral offset (scanner, timing)
    Trk_h  = S_rep (k lag_px)^2,  S_true_h = S_rep (1 + (k lag_px)^2)      height-only estimates
    eps = (Trk + N) / S_true    error-to-signal ratio of one pass against the true contact surface
    eps_pair = N / S_rep        classical pair SSNR^-1 (FRC = 0.5 at eps_pair = 1);  eps_h: height-only
Both weights of the two fits are S_rep (coherent power), so the fits describe the wavelengths that carry
the image; the phase is unwrapped against the integer cross-correlation peak.

Line means (k = 0, slow axis), m_T(y), m_R(y) after the plane removal
    line_indep_rms_nm       sqrt(var_y(m_T - m_R) / 2), pass-independent line offsets (added to the noise)
    line_common_raw_rms_nm  sqrt(cov_y(m_T, m_R)): everything the two passes share line by line
    line_common_rms_nm      the same after subtracting V_s, the variance an isotropic surface gives to the
                            mean of the n pixels of a line: V_s = (two-sided power per bin at k -> 0)
                            = half the mean of bins 2..5 of the surface spectrum (S_true, or S_rep
                            without error channels; bin 1 is lowered by the mean removal). Assumes a
                            spectrum that is flat below k = 5 / n, i.e. no structure longer than about
                            n / 5; longer structure is counted as line noise. (The autocovariance sum
                            sum_lag (n - |lag|) / n^2 a(lag) is the same number, but it is identically
                            zero for the autocovariance of mean-removed lines.)
    line_jump_rms_nm        sqrt(<d_T d_R> / 2), d = first difference of the line means along y: white
                            per-line offsets of std s give s; smooth surface relief gives little
    stripe_peak_ratio, stripe_period_lines: Hann periodogram of the detrended mean line offset, largest
                            bin over the median bin and its period
    drift_nm_per_line       slow-axis slope of the fitted plane (sample tilt and drift, not separable)

Scalars (all in `analyse`; `CANDIDATES` gives the direction of each quality candidate)
    noise_rms_nm = sqrt(sum N + line_indep^2), tracking_rms_nm = sqrt(sum Trk), signal_rms_nm =
    sqrt(sum S_true); err_est_nm = sqrt(noise^2 + tracking^2 + line_common^2) is the reference-free
    estimate of the RMS error of one pass against the true contact surface (plane removed). `_h` = the
    same without error channels (identical whether or not error channels are passed), `_nolines` without
    the common line term, `_jump` with line_jump instead of line_common. snr_est = signal^2 / err_est^2.
    lambda_nm: smallest trustworthy wavelength. eps is summed in 16 log-spaced k bands (sum of error
    power over sum of signal power per band); lambda is where the band ratio first reaches 0.5 going up
    in k (crossing interpolated in log k), 2 * pixel if it never does, the scan width if the lowest band
    already does. lambda_pair_nm: eps_pair with threshold 1; lambda_h_nm: eps_h with 0.5.
    bits_per_um = sum_k log2(1 + S_true / (Trk + N)) dk (k in cycles/um, ratio capped at 1e6).
    raw_ratio (not a quality candidate): flag for heights that were filtered after the scan. An integral
    controller moves z with Ki * error, so k^2 P_height / P_error is the same at every k, whatever the
    sample, the gain, the speed and the sensor noise. raw_ratio = that quantity in the top quarter of k
    over its value at 0.02..0.1 cycles/px (geometric means, both passes): about 1 for raw data, larger
    with readout noise on the height, far below 1 after smoothing the heights. Needs the recorded
    error channels. Derived for Kp = 0; with Kp up to 0.2 raw data still gave 0.9 to 2.1 in the simulator.
    Baselines: pair (pair_noise_rms_nm, snr_pair, pair_diff_rms_nm, pair_corr, pair_corr_shifted,
    liu_mismatch), error channel (error_rms_nm), single image on T only (acf_nugget_rms_nm,
    immerkaer_slow_nm, psd_floor_rms_nm), sq_nm.

What the estimators cannot see (by construction): anything both passes share at k > 0 with a stable phase
counts as surface. That is the tip (accepted: the tip has its own score), scanner bow, and a vibration
whose period divides twice the line period (its phase then repeats in every line). Common line offsets
are caught only through the k = 0 part.

Needs numpy; the self-check also needs scipy and `copilot.sim.afm_sim` (numba).
Self-check, from the repo root: `conda run -n microhack python -m copilot.quality.metrics`.
"""
from __future__ import annotations

import math
import sys

import numpy as np

__all__ = ["analyse", "spectra", "truth", "CANDIDATES"]

_N_BANDS = 16                 # log-spaced k bands of the wavelength rule
_COH_MIN = 0.5                # coherence a bin needs to enter the lag fits
_RATIO_CAP = 1e6              # cap of the per-bin signal-to-error ratio in bits_per_um
_MIN_PX = 16                  # fewest columns left after the crop
_SHIFT_RANGE = 5              # pair_corr_shifted searches integer shifts within +- this many px

# quality candidates of `analyse`: +1 = larger means a worse image, -1 = larger means a better image
CANDIDATES: dict[str, int] = {
    "err_est_nm": +1, "err_est_h_nm": +1, "err_est_nolines_nm": +1, "err_est_jump_nm": +1,
    "noise_rms_nm": +1, "tracking_rms_nm": +1, "tracking_h_rms_nm": +1,
    "snr_est": -1, "snr_est_h": -1, "mostly_noise": +1,
    "lambda_nm": +1, "lambda_pair_nm": +1, "lambda_h_nm": +1,
    "bits_per_um": -1, "bits_pair_per_um": -1,
    "lag_px": +1, "lag_nm": +1,
    "line_indep_rms_nm": +1, "line_common_rms_nm": +1, "line_common_raw_rms_nm": +1, "line_jump_rms_nm": +1,
    "stripe_peak_ratio": +1,
    "pair_noise_rms_nm": +1, "snr_pair": -1, "pair_diff_rms_nm": +1, "pair_corr": -1, "pair_corr_shifted": -1,
    "liu_mismatch": +1,
    "error_rms_nm": +1,
    "acf_nugget_rms_nm": +1, "immerkaer_slow_nm": +1, "psd_floor_rms_nm": +1,
}

# every key of `analyse` (the rest are descriptions of the scan, not quality candidates)
_INFO_KEYS = ("signal_rms_nm", "signal_h_rms_nm", "sq_nm", "pair_shift_px", "lag_lin_px", "lag_fit_ratio",
              "drift_nm_per_line", "stripe_period_lines", "error_gain_fit", "raw_ratio")
_SPECTRA_KEYS = ("k_cyc_per_nm", "wavelength_nm", "P_T", "P_R", "S_rep", "N", "Trk", "S_true", "Trk_h",
                 "S_true_h", "eps", "eps_pair", "eps_h", "coherence", "phase")


# ----------------------------------------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------------------------------------
def _rms(a) -> float:
    return float(np.sqrt(np.mean(np.square(a)))) if np.size(a) else math.nan


def _sqrt_pos(v: float) -> float:
    return math.sqrt(v) if v > 0 else (0.0 if v == v else math.nan)


def _images(arrays, edge_px: int, pixel_size_nm: float) -> list:
    """Check shapes, crop `edge_px` columns on both sides. None stays None."""
    if not (pixel_size_nm > 0 and math.isfinite(pixel_size_nm)):
        raise ValueError("pixel_size_nm must be positive")
    if edge_px < 0:
        raise ValueError("edge_px must be >= 0")
    out, shape = [], None
    for a in arrays:
        if a is None:
            out.append(None)
            continue
        a = np.asarray(a, dtype=np.float64)
        if a.ndim != 2:
            raise ValueError("images must be 2D (ny, nx)")
        if shape is None:
            shape = a.shape
        elif a.shape != shape:
            raise ValueError(f"image shapes differ: {a.shape} vs {shape}")
        out.append(a[:, edge_px:a.shape[1] - edge_px])
    if shape[1] - 2 * edge_px < _MIN_PX:
        raise ValueError(f"fewer than {_MIN_PX} columns left after cropping {edge_px} px on both sides")
    return out


def _plane(a: np.ndarray) -> tuple[np.ndarray, float, float]:
    """Least-squares plane of an image: (plane, slope per pixel along x, slope per line along y)."""
    ny, nx = a.shape
    x = np.arange(nx) - 0.5 * (nx - 1)
    y = np.arange(ny) - 0.5 * (ny - 1)
    sx = float(a.mean(axis=0) @ x / (x @ x))
    sy = float(a.mean(axis=1) @ y / (y @ y)) if ny > 1 else 0.0
    return a.mean() + sx * x[None, :] + sy * y[:, None], sx, sy


def _hann(n: int) -> np.ndarray:
    return 0.5 - 0.5 * np.cos(2 * np.pi * (np.arange(n) + 0.5) / n)


def _line_fft(a: np.ndarray, win: np.ndarray) -> np.ndarray:
    """Windowed rfft of every line (mean removed), bins k > 0, scaled so that mean_lines |.|^2 is the
    one-sided power per bin and its sum over the bins is the variance per pixel."""
    n = a.shape[1]
    f = np.fft.rfft((a - a.mean(axis=1, keepdims=True)) * win, axis=1)[:, 1:]
    scale = np.full(f.shape[1], 2.0 / (n * float(win @ win)))
    if n % 2 == 0:
        scale[-1] *= 0.5                                  # the Nyquist bin has no mirror bin
    return f * np.sqrt(scale)


def _power(f: np.ndarray) -> np.ndarray:
    return (f.real ** 2 + f.imag ** 2).mean(axis=0)


def _cross(fa: np.ndarray, fb: np.ndarray) -> np.ndarray:
    return (fa * fb.conj()).mean(axis=0)


def _debiased(c: np.ndarray, pa: np.ndarray, pb: np.ndarray, n_lines: int) -> np.ndarray:
    """|C| of a cross-spectrum averaged over n_lines, without the floor two incoherent channels leave:
    |C|^2 - (P_a P_b - |C|^2) / (L - 1), i.e. the unbiased coherence estimate (L g^2 - 1) / (L - 1)."""
    if n_lines < 2:
        return np.zeros(c.shape)
    c2 = c.real ** 2 + c.imag ** 2
    return np.sqrt(np.maximum(c2 - (pa * pb - c2) / (n_lines - 1), 0.0))


def _ratio(num: np.ndarray, den: np.ndarray) -> np.ndarray:
    """num / den; inf where only den is 0, NaN where both are."""
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(den > 0, num / den, np.where(num > 0, np.inf, np.nan))


def _pair_lag(k_rad: np.ndarray, c: np.ndarray, coherence: np.ndarray, weight: np.ndarray, n: int):
    """Lateral shift s (linear phase -k s) and first-order lag delta (phase -2 atan(k delta)) of a pair
    from its cross-spectrum; both signed, positive = first channel displaced towards +x. Third value: the
    weighted squared phase residual of the first-order fit over that of the linear fit. All NaN if fewer
    than three bins are coherent."""
    sel = (coherence > _COH_MIN) & (weight > 0)
    if sel.sum() < 3:
        return math.nan, math.nan, math.nan
    xc = np.fft.irfft(np.concatenate([[0.0], np.where(sel, c, 0.0)]), n)     # cross-correlation, peak at s
    lags = np.fft.fftfreq(n, 1.0 / n)
    near = np.abs(lags) <= n // 4
    s = float(lags[near][np.argmax(xc[near])])
    k, cs, w = k_rad[sel], c[sel], weight[sel]
    for _ in range(3):                                    # linear model: exact after the first unwrap
        r = np.angle(cs * np.exp(1j * k * s))
        s -= float((w * k * r).sum() / (w * k * k).sum())
    cost_lin = float((w * np.angle(cs * np.exp(1j * k * s)) ** 2).sum())

    def cost(d_: float) -> float:
        return float((w * np.angle(cs * np.exp(2j * np.arctan(k * d_))) ** 2).sum())

    d = 0.5 * s
    for _ in range(30):                                   # Gauss-Newton on the first-order model
        r = np.angle(cs * np.exp(2j * np.arctan(k * d)))
        jac = 2 * k / (1 + (k * d) ** 2)
        curv = float((w * jac * jac).sum())
        if not curv > 1e-12 * float((w * k * k).sum()):   # ran off to a huge lag, where the phase is flat
            d = math.nan
            break
        step = float((w * jac * r).sum()) / curv
        d -= step
        if abs(step) < 1e-6:
            break
    if not (math.isfinite(d) and cost(d) <= cost(0.5 * s)):
        lo, hi = -0.125 * n, 0.125 * n                    # diverged: search the lag on a grid, refined 5 times
        for _ in range(5):
            grid = np.linspace(lo, hi, 101)
            d = float(grid[int(np.argmin([cost(v) for v in grid]))])
            lo, hi = d - (grid[1] - grid[0]), d + (grid[1] - grid[0])
        if cost(0.5 * s) < cost(d):
            d = 0.5 * s                                   # no gain over the small-k limit: keep that
    return s, d, (cost(d) / cost_lin if cost_lin > 0 else math.nan)


def _mean_variance(spec: np.ndarray) -> float:
    """V_s: variance of the mean of the n pixels of a line of a stationary surface with one-sided power
    `spec` (bins k > 0): half the power per bin at k -> 0, taken as the mean of bins 2..5."""
    return 0.5 * float(spec[1:5].mean()) if spec.size >= 5 else 0.0


def _band_starts(nk: int) -> np.ndarray:
    """First bin (0-based) of each of up to `_N_BANDS` log-spaced, non-empty bands over nk bins."""
    edges = np.unique(np.round(np.geomspace(1.0, nk + 1.0, _N_BANDS + 1)).astype(int))
    return edges[:-1] - 1


def _limit_wavelength(num: np.ndarray, den: np.ndarray, threshold: float, n: int, pixel_size_nm: float) -> float:
    """Wavelength (nm) where the band ratio sum(num) / sum(den) first reaches `threshold` going up in k."""
    if not (np.isfinite(num).all() and np.isfinite(den).all()):
        return math.nan
    starts = _band_starts(num.size)
    nb, db = np.add.reduceat(num, starts), np.add.reduceat(den, starts)
    if not (nb.sum() > 0 or db.sum() > 0):
        return math.nan
    ratio = _ratio(nb, db)
    logj = np.log(np.arange(1, num.size + 1))
    stops = np.append(starts[1:], num.size)
    centre = np.array([logj[a:b].mean() for a, b in zip(starts, stops)])     # log of the band's bin number
    hit = np.flatnonzero(ratio >= threshold)
    if hit.size == 0:
        return 2.0 * pixel_size_nm
    b = int(hit[0])
    if b == 0:
        return n * pixel_size_nm
    r0, r1 = ratio[b - 1], ratio[b]
    if not (np.isfinite(r0) and np.isfinite(r1)):
        t = 1.0
    elif r0 > 0:
        t = math.log(threshold / r0) / math.log(r1 / r0)
    else:
        t = (threshold - r0) / (r1 - r0)
    return n * pixel_size_nm / math.exp(centre[b - 1] + t * (centre[b] - centre[b - 1]))


def _bits_per_um(sig: np.ndarray, err: np.ndarray, n: int, pixel_size_nm: float) -> float:
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(sig > 0, np.minimum(sig / err, _RATIO_CAP), 0.0)
    return float(np.log2(1.0 + np.nan_to_num(r, nan=_RATIO_CAP)).sum() * 1e3 / (n * pixel_size_nm))


def _pearson(a: np.ndarray, b: np.ndarray) -> float:
    a = a - a.mean()
    b = b - b.mean()
    den = math.sqrt(float((a * a).sum()) * float((b * b).sum()))
    return float((a * b).sum() / den) if den > 0 else math.nan


# ----------------------------------------------------------------------------------------------------------
# analysis
# ----------------------------------------------------------------------------------------------------------
def _core(height_trace, height_retrace, error_trace, error_retrace, pixel_size_nm: float, edge_px: int):
    """Everything `analyse` and `spectra` return: (scalars, spectra)."""
    px = float(pixel_size_nm)
    if error_trace is None or error_retrace is None:
        error_trace = error_retrace = None
    T, R, ET, ER = _images((height_trace, height_retrace, error_trace, error_retrace), int(edge_px), px)
    ny, n = T.shape
    have_err = ET is not None
    nk = n // 2
    nan_spec = np.full(nk, math.nan)
    sc = {key: math.nan for key in (*CANDIDATES, *_INFO_KEYS)}
    jbin = np.arange(1, nk + 1)
    sp = {key: nan_spec.copy() for key in _SPECTRA_KEYS}
    sp["k_cyc_per_nm"] = jbin / (n * px)
    sp["wavelength_nm"] = n * px / jbin
    if not all(np.isfinite(a).all() for a in (T, R, ET, ER) if a is not None):
        return sc, sp                                     # non-finite input (e.g. a diverged loop): all NaN

    plane, _, slope_y = _plane(0.5 * (T + R))
    T = T - plane
    R = R - plane
    win = _hann(n)
    k_rad = 2 * np.pi * jbin / n

    # ---- fast-axis spectra -------------------------------------------------------------------------------
    fT, fR = _line_fft(T, win), _line_fft(R, win)
    P_T, P_R, C_TR = _power(fT), _power(fR), _cross(fT, fR)
    S_rep = _debiased(C_TR, P_T, P_R, ny)
    N = np.maximum(0.5 * (P_T + P_R) - S_rep, 0.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        coh = np.where(P_T * P_R > 0, np.abs(C_TR) / np.sqrt(P_T * P_R), 0.0)
    shift, lag, fit_ratio = _pair_lag(k_rad, C_TR, coh, S_rep, n)
    lag_abs = abs(lag) if lag == lag else 0.0             # nothing coherent: nothing to mistrack
    Trk_h = S_rep * (k_rad * lag_abs) ** 2
    S_true_h = S_rep + Trk_h
    sp.update(P_T=P_T, P_R=P_R, S_rep=S_rep, N=N, Trk_h=Trk_h, S_true_h=S_true_h, coherence=coh,
              phase=np.angle(C_TR), eps_pair=_ratio(N, S_rep), eps_h=_ratio(Trk_h + N, S_true_h))
    if have_err:
        fET, fER = _line_fft(ET, win), _line_fft(ER, win)
        Trk = _debiased(_cross(fET, fER), _power(fET), _power(fER), ny)
        fUT, fUR = fT + fET, fR + fER                     # U = T + E (the transform is linear)
        S_true = _debiased(_cross(fUT, fUR), _power(fUT), _power(fUR), ny)
        sp.update(Trk=Trk, S_true=S_true, eps=_ratio(Trk + N, S_true))
        p_err = _power(fET) + _power(fER)
        low, top_k = (jbin >= 0.02 * n) & (jbin <= 0.1 * n), jbin >= 0.375 * n
        if low.any() and (p_err > 0).all() and (P_T + P_R > 0).all():
            transfer = np.log(k_rad ** 2 * (P_T + P_R) / p_err)
            sc["raw_ratio"] = math.exp(float(transfer[top_k].mean() - transfer[low].mean()))

    # ---- line means (k = 0) ------------------------------------------------------------------------------
    mT, mR = T.mean(axis=1), R.mean(axis=1)
    v_common = v_jump = 0.0
    if ny >= 3:
        sc["line_indep_rms_nm"] = math.sqrt(float(np.var(mT - mR)) / 2)
        v_common = float(np.mean((mT - mT.mean()) * (mR - mR.mean())))
        v_jump = float(np.mean(np.diff(mT) * np.diff(mR))) / 2
        sc["line_common_raw_rms_nm"] = _sqrt_pos(v_common)
        sc["line_jump_rms_nm"] = _sqrt_pos(v_jump)
    line_indep2 = sc["line_indep_rms_nm"] ** 2 if ny >= 3 else 0.0
    common_h2 = max(v_common - _mean_variance(S_rep), 0.0)
    common2 = max(v_common - _mean_variance(S_true), 0.0) if have_err else common_h2
    if ny >= 3:
        sc["line_common_rms_nm"] = math.sqrt(common2)
    if ny >= 16:
        y = np.arange(ny) - 0.5 * (ny - 1)
        mM = 0.5 * (mT + mR)
        mM = mM - mM.mean() - (mM @ y) / (y @ y) * y
        pg = np.abs(np.fft.rfft(mM * _hann(ny))[1:]) ** 2
        med = float(np.median(pg))
        if med > 0:
            sc["stripe_peak_ratio"] = float(pg.max() / med)
            sc["stripe_period_lines"] = ny / (int(np.argmax(pg)) + 1.0)
    sc["drift_nm_per_line"] = slope_y

    # ---- error estimates ---------------------------------------------------------------------------------
    pair_noise2 = float(N.sum())
    noise2 = pair_noise2 + line_indep2
    trk_h2, sig_h2 = float(Trk_h.sum()), float(S_true_h.sum())
    err_h2 = noise2 + trk_h2 + common_h2
    sc.update(noise_rms_nm=math.sqrt(noise2), tracking_h_rms_nm=math.sqrt(trk_h2),
              signal_h_rms_nm=math.sqrt(sig_h2), err_est_h_nm=math.sqrt(err_h2),
              snr_est_h=sig_h2 / err_h2 if err_h2 > 0 else math.nan,
              pair_shift_px=shift, lag_lin_px=0.5 * abs(shift), lag_px=abs(lag), lag_nm=abs(lag) * px,
              lag_fit_ratio=fit_ratio,
              lambda_pair_nm=_limit_wavelength(N, S_rep, 1.0, n, px),
              lambda_h_nm=_limit_wavelength(Trk_h + N, S_true_h, 0.5, n, px),
              bits_pair_per_um=_bits_per_um(S_rep, N, n, px),
              pair_noise_rms_nm=math.sqrt(pair_noise2),
              snr_pair=float(S_rep.sum()) / pair_noise2 if pair_noise2 > 0 else math.nan)
    snr = sc["snr_est_h"]
    if have_err:
        trk2, sig2 = float(Trk.sum()), float(S_true.sum())
        err2 = noise2 + trk2 + common2
        snr = sig2 / err2 if err2 > 0 else math.nan
        sc.update(tracking_rms_nm=math.sqrt(trk2), signal_rms_nm=math.sqrt(sig2), err_est_nm=math.sqrt(err2),
                  err_est_nolines_nm=math.sqrt(noise2 + trk2),
                  err_est_jump_nm=math.sqrt(noise2 + trk2 + max(v_jump, 0.0)), snr_est=snr,
                  lambda_nm=_limit_wavelength(Trk + N, S_true, 0.5, n, px),
                  bits_per_um=_bits_per_um(S_true, Trk + N, n, px),
                  error_rms_nm=math.sqrt(0.5 * (float(np.var(ET)) + float(np.var(ER)))))
        dE = ET - ER
        dE = dE - dE.mean()
        den = float((dE * dE).sum())
        # scale g of the error channel that makes T + g E direction-even: 1 if units and sign are right
        sc["error_gain_fit"] = -float(((T - R) * dE).sum()) / den if den > 0 else math.nan
    if snr == snr:
        sc["mostly_noise"] = 1.0 if snr < 1.0 else 0.0

    # ---- baselines in pixel space ------------------------------------------------------------------------
    Tl, Rl = T - mT[:, None], R - mR[:, None]
    sc["pair_diff_rms_nm"] = _rms(Tl - Rl) / math.sqrt(2)
    sc["pair_corr"] = _pearson(Tl, Rl)
    best = -math.inf
    for s in range(-_SHIFT_RANGE, _SHIFT_RANGE + 1):      # T(x) against R(x - s)
        c = _pearson(Tl[:, max(s, 0):n + min(s, 0)], Rl[:, max(-s, 0):n + min(-s, 0)])
        best = max(best, c) if c == c else best
    sc["pair_corr_shifted"] = best if math.isfinite(best) else math.nan
    M = 0.5 * (T + R)
    span = float(M.max() - M.min())
    sc["liu_mismatch"] = float(np.mean(np.abs(T - R))) / span if span > 0 else math.nan
    sc["sq_nm"] = _rms(0.5 * (Tl + Rl))
    acov = [float(np.mean(Tl[:, :n - lag_] * Tl[:, lag_:])) for lag_ in range(4)]
    sc["acf_nugget_rms_nm"] = _sqrt_pos(acov[0] - (3 * acov[1] - 3 * acov[2] + acov[3]))
    if ny >= 3:
        sc["immerkaer_slow_nm"] = _rms(T[2:] - 2 * T[1:-1] + T[:-2]) / math.sqrt(6)
    top = max(1, int(round(0.1 * nk)))
    sc["psd_floor_rms_nm"] = math.sqrt(float(P_T[-top:].mean()) * nk)
    return sc, sp


def analyse(height_trace, height_retrace, error_trace=None, error_retrace=None, *, pixel_size_nm: float,
            edge_px: int = 8) -> dict[str, float]:
    """Quality candidates of one scan as a flat dict of floats (see the module docstring for each key).

    Images are (ny, nx) in nm, stored by position. Without both error channels the error-based entries
    (tracking_rms_nm, signal_rms_nm, err_est_nm, err_est_nolines_nm, err_est_jump_nm, snr_est, lambda_nm,
    bits_per_um, error_rms_nm, error_gain_fit) are NaN and mostly_noise uses snr_est_h. An entry that
    cannot be computed is NaN; non-finite input gives all NaN. Shape errors raise ValueError.
    """
    return _core(height_trace, height_retrace, error_trace, error_retrace, pixel_size_nm, edge_px)[0]


def spectra(height_trace, height_retrace, error_trace=None, error_retrace=None, *, pixel_size_nm: float,
            edge_px: int = 8) -> dict[str, np.ndarray]:
    """The spectral estimators per fast-axis frequency (bins k > 0 of the cropped line, n // 2 values):
    k_cyc_per_nm, wavelength_nm, P_T, P_R, S_rep, N, Trk, S_true, Trk_h, S_true_h, eps, eps_pair, eps_h,
    coherence (|C_TR| / sqrt(P_T P_R), not debiased), phase (arg C_TR, rad). Powers are one-sided, nm^2
    per bin (their sum is a variance). Trk, S_true, eps are NaN without error channels."""
    return _core(height_trace, height_retrace, error_trace, error_retrace, pixel_size_nm, edge_px)[1]


def truth(height_trace, height_retrace, ideal, surface=None, *, pixel_size_nm: float,
          edge_px: int = 8) -> dict[str, float]:
    """True error of a simulated scan against `ideal` (noise-free contact image, nm, same grid) and, if
    given, against `surface` (before tip dilation). Same crop as `analyse`. All error values are quadratic
    means over the two passes X = trace, retrace of rms(X - reference):
        true_err_<ref>_plane_nm   least-squares plane removed from the difference (main target)
        true_err_<ref>_lines_nm   every line's mean removed (what is left after ordinary line levelling)
        true_err_<ref>_raw_nm     only the global mean removed
    with <ref> = ideal, surface (NaN without `surface`). Also true_signal_rms_nm (rms of `ideal` after
    plane removal), true_snr = true_signal^2 / true_err_ideal_plane^2 and true_lambda_nm: the wavelength
    rule of `analyse` on eps_true(k) = <|X^ - I^|^2> / <|I^|^2>, threshold 0.5 (difference after plane
    removal; line means removed, Hann window)."""
    px = float(pixel_size_nm)
    T, R, I, S = _images((height_trace, height_retrace, ideal, surface), int(edge_px), px)
    n = T.shape[1]
    out = {f"true_err_{ref}_{kind}_nm": math.nan for ref in ("ideal", "surface") for kind in ("plane", "lines", "raw")}
    out.update(true_signal_rms_nm=math.nan, true_snr=math.nan, true_lambda_nm=math.nan)
    if not all(np.isfinite(a).all() for a in (T, R, I)):
        return out
    win = _hann(n)
    for ref, name in ((I, "ideal"), (S, "surface")):
        if ref is None or not np.isfinite(ref).all():
            continue
        acc = {"plane": 0.0, "lines": 0.0, "raw": 0.0}
        err_spec = 0.0
        for X in (T, R):
            d = X - ref
            dp = d - _plane(d)[0]
            acc["plane"] += float(np.mean(dp ** 2)) / 2
            acc["lines"] += float(np.mean((d - d.mean(axis=1, keepdims=True)) ** 2)) / 2
            acc["raw"] += float(np.var(d)) / 2
            if name == "ideal":
                err_spec = err_spec + _power(_line_fft(dp, win)) / 2
        for kind, v in acc.items():
            out[f"true_err_{name}_{kind}_nm"] = math.sqrt(v)
        if name == "ideal":
            flat = I - _plane(I)[0]
            out["true_signal_rms_nm"] = _rms(flat)
            if acc["plane"] > 0:
                out["true_snr"] = out["true_signal_rms_nm"] ** 2 / acc["plane"]
            out["true_lambda_nm"] = _limit_wavelength(err_spec, _power(_line_fft(flat, win)), 0.5, n, px)
    return out


# ----------------------------------------------------------------------------------------------------------
# self-check
# ----------------------------------------------------------------------------------------------------------
def _rough_field(shape, sq_nm: float, corr_px: float, seed: int) -> np.ndarray:
    """Isotropic, periodic Gaussian rough field: white noise filtered in Fourier space so that the
    autocovariance is sq^2 exp(-r^2 / corr^2) (corr = 1/e correlation length), std exactly sq_nm."""
    rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence(seed)))
    ky = 2 * np.pi * np.fft.fftfreq(shape[0])[:, None]
    kx = 2 * np.pi * np.fft.rfftfreq(shape[1])[None, :]
    f = np.fft.rfft2(rng.standard_normal(shape)) * np.exp(-(kx ** 2 + ky ** 2) * corr_px ** 2 / 8)
    h = np.fft.irfft2(f, s=shape)
    return (h - h.mean()) * (sq_nm / h.std())


def _lagged(h: np.ndarray, delta_px: float, direction: int) -> np.ndarray:
    """h through a causal first-order lag of length delta_px along +x (direction +1) or -x (-1), applied
    in Fourier space as 1 / (1 + i k delta): the exponential filter exp(-x / delta) / delta of a periodic
    row, so there is no start-up transient."""
    k = 2 * np.pi * np.fft.rfftfreq(h.shape[1])
    return np.fft.irfft(np.fft.rfft(h, axis=1) / (1 + direction * 1j * k * delta_px), h.shape[1], axis=1)


def _self_check() -> int:
    import time

    from scipy.ndimage import gaussian_filter1d

    t_all = time.perf_counter()
    fails: list[str] = []

    def report(tag: str, ok: bool, text: str) -> None:
        print(f"{'ok  ' if ok else 'FAIL'} ({tag}) {text}", flush=True)
        if not ok:
            fails.append(tag)

    def within(value: float, target: float, tol: float) -> bool:
        return abs(value / target - 1) < tol

    px, sq, sigma = 2.0, 0.2, 0.07
    shape = (500, 500)
    h = _rough_field(shape, sq, 3.5, seed=1)
    rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence(2)))
    nT, nR = sigma * rng.standard_normal(shape), sigma * rng.standard_normal(shape)
    zero = np.zeros(shape)

    # (0) interface and speed -------------------------------------------------------------------------------
    t = time.perf_counter()
    a1 = analyse(h + nT, h + nR, zero, zero, pixel_size_nm=px)
    t_an = time.perf_counter() - t
    a1h = analyse(h + nT, h + nR, pixel_size_nm=px)
    s1 = spectra(h + nT, h + nR, zero, zero, pixel_size_nm=px)
    err_keys = ("tracking_rms_nm", "signal_rms_nm", "err_est_nm", "err_est_nolines_nm", "err_est_jump_nm", "snr_est",
                "lambda_nm", "bits_per_um", "error_rms_nm", "error_gain_fit", "raw_ratio")
    same_h = all(a1[key] == a1h[key] for key in a1 if key not in err_keys)
    bad = analyse(np.full(shape, np.nan), h, pixel_size_nm=px)
    ok = (set(CANDIDATES) <= set(a1) and set(a1) == set(CANDIDATES) | set(_INFO_KEYS) and set(s1) == set(_SPECTRA_KEYS)
          and all(isinstance(v, float) for v in a1.values()) and all(v.shape == (242,) for v in s1.values())
          and all(math.isnan(a1h[key]) for key in err_keys) and same_h and t_an < 1.0
          and all(math.isnan(v) for v in bad.values()) and set(CANDIDATES.values()) <= {1, -1})
    report("0", ok, f"analyse: {len(a1)} float keys ({len(CANDIDATES)} candidates), spectra: {len(s1)} arrays of "
                    f"{s1['P_T'].size} bins; height-only mode: the {len(err_keys)} error-based keys are NaN, all "
                    f"others identical to the run with error channels; NaN input gives all NaN; analyse on "
                    f"500 x 500 takes {1e3 * t_an:.0f} ms")

    # (1) white noise on both passes -------------------------------------------------------------------------
    hc = h[:, 8:-8]
    true_vs = float(np.var((hc - _plane(hc)[0]).mean(axis=1)))
    ok = (within(a1["noise_rms_nm"], sigma, 0.05) and within(a1["signal_rms_nm"], sq, 0.05)
          and a1["tracking_rms_nm"] < 0.1 * sigma and abs(a1["pair_shift_px"]) < 0.05
          and a1["line_common_rms_nm"] < 0.3 * sigma and a1["mostly_noise"] == 0.0)
    report("1", ok, f"h (Sq {sq} nm, 3.5 px) + white noise {sigma} nm per pass, E = 0: noise_rms "
                    f"{a1['noise_rms_nm']:.4f} nm (tol 5 %), signal_rms {a1['signal_rms_nm']:.4f} nm (tol 5 % of Sq), "
                    f"tracking_rms {a1['tracking_rms_nm']:.4f} nm, pair_shift {a1['pair_shift_px']:+.4f} px, "
                    f"line_common {a1['line_common_rms_nm']:.4f} nm (raw {a1['line_common_raw_rms_nm']:.4f}; true std "
                    f"of the surface's line means {math.sqrt(true_vs):.4f}), err_est {a1['err_est_nm']:.4f} nm, "
                    f"snr_est {a1['snr_est']:.2f}, lambda {a1['lambda_nm']:.1f} nm, lambda_pair "
                    f"{a1['lambda_pair_nm']:.1f} nm")

    # (2) first-order lag, no noise --------------------------------------------------------------------------
    delta = 2.0
    T2, R2 = _lagged(h, delta, +1), _lagged(h, delta, -1)
    a2 = analyse(T2, R2, h - T2, h - R2, pixel_size_nm=px)
    t2 = truth(T2, R2, h, pixel_size_nm=px)
    trk_true = math.sqrt(0.5 * (_rms((h - T2)[:, 8:-8]) ** 2 + _rms((h - R2)[:, 8:-8]) ** 2))
    ok = (within(a2["tracking_rms_nm"], trk_true, 0.05) and within(a2["lag_px"], delta, 0.10)
          and a2["pair_shift_px"] > 0 and a2["noise_rms_nm"] < 0.1 * trk_true
          and within(a2["err_est_nm"], t2["true_err_ideal_plane_nm"], 0.10)
          and within(a2["tracking_h_rms_nm"], trk_true, 0.25) and within(a2["signal_rms_nm"], sq, 0.05)
          and within(a2["error_gain_fit"], 1.0, 0.01))
    report("2", ok, f"lag {delta} px (T causal in +x, R in -x), E = h - height, no noise: tracking_rms "
                    f"{a2['tracking_rms_nm']:.4f} nm vs rms(h - T) {trk_true:.4f} (tol 5 %); lag_px {a2['lag_px']:.3f} "
                    f"(tol 10 %; half the linear-phase shift: {a2['lag_lin_px']:.3f}), pair_shift "
                    f"{a2['pair_shift_px']:+.3f} px; noise_rms {a2['noise_rms_nm']:.4f} nm; err_est "
                    f"{a2['err_est_nm']:.4f} vs true {t2['true_err_ideal_plane_nm']:.4f} nm (tol 10 %); height-only "
                    f"tracking_h_rms {a2['tracking_h_rms_nm']:.4f} nm (tol 25 %), err_est_h {a2['err_est_h_nm']:.4f} nm; "
                    f"signal_rms {a2['signal_rms_nm']:.4f}, signal_h_rms {a2['signal_h_rms_nm']:.4f} nm; lambda "
                    f"{a2['lambda_nm']:.1f} nm (true {t2['true_lambda_nm']:.1f}, 2 pi delta = "
                    f"{2 * math.pi * delta * px:.1f}); error_gain_fit {a2['error_gain_fit']:.3f}")

    # (3) white line offsets common to both passes -----------------------------------------------------------
    off = 0.3 * rng.standard_normal((shape[0], 1))
    a3 = analyse(h + nT + off, h + nR + off, zero, zero, pixel_size_nm=px)
    t3 = truth(h + nT + off, h + nR + off, h, pixel_size_nm=px)
    ok = (within(a3["line_jump_rms_nm"], 0.3, 0.10) and within(a3["line_common_rms_nm"], 0.3, 0.10)
          and within(a3["noise_rms_nm"], a1["noise_rms_nm"], 0.05)
          and within(a3["err_est_nm"], t3["true_err_ideal_plane_nm"], 0.10)
          and within(t3["true_err_ideal_lines_nm"], sigma, 0.05))
    report("3", ok, f"case 1 + line offsets (std 0.3 nm, drawn {float(off.std()):.4f}) on both passes: line_jump "
                    f"{a3['line_jump_rms_nm']:.4f}, line_common {a3['line_common_rms_nm']:.4f} nm (tol 10 %); noise_rms "
                    f"{a3['noise_rms_nm']:.4f} nm (case 1: {a1['noise_rms_nm']:.4f}); err_est {a3['err_est_nm']:.4f} vs "
                    f"true {t3['true_err_ideal_plane_nm']:.4f} nm (tol 10 %; true after line levelling "
                    f"{t3['true_err_ideal_lines_nm']:.4f}); err_est_nolines {a3['err_est_nolines_nm']:.4f}, err_est_jump "
                    f"{a3['err_est_jump_nm']:.4f} nm; pair_diff_rms {a3['pair_diff_rms_nm']:.4f} nm (blind to the offsets)")

    # (4) smoothing must not improve a ratio metric ----------------------------------------------------------
    a4 = analyse(gaussian_filter1d(h + nT, 1.5, axis=1), gaussian_filter1d(h + nR, 1.5, axis=1), zero, zero,
                 pixel_size_nm=px)
    ok = (within(a4["lambda_pair_nm"], a1["lambda_pair_nm"], 0.15) and a4["pair_noise_rms_nm"] < 0.8 * a1["pair_noise_rms_nm"])
    report("4", ok, f"case 1 smoothed along x (Gaussian, 1.5 px): lambda_pair {a1['lambda_pair_nm']:.2f} -> "
                    f"{a4['lambda_pair_nm']:.2f} nm (tol 15 %), snr_pair {a1['snr_pair']:.2f} -> {a4['snr_pair']:.2f}, "
                    f"bits_pair_per_um {a1['bits_pair_per_um']:.1f} -> {a4['bits_pair_per_um']:.1f}; the absolute "
                    f"numbers do improve: pair_noise_rms {a1['pair_noise_rms_nm']:.4f} -> {a4['pair_noise_rms_nm']:.4f} "
                    f"nm, pair_diff_rms {a1['pair_diff_rms_nm']:.4f} -> {a4['pair_diff_rms_nm']:.4f} nm, pair_corr "
                    f"{a1['pair_corr']:.3f} -> {a4['pair_corr']:.3f}")

    # (5) noise only -----------------------------------------------------------------------------------------
    a5 = analyse(nT, nR, zero, zero, pixel_size_nm=px)
    a5h = analyse(nT, nR, pixel_size_nm=px)
    ok = (a5["mostly_noise"] == 1.0 and a5["snr_est"] < 0.2 and a5h["mostly_noise"] == 1.0 and a5h["snr_est_h"] < 0.2
          and within(a5["noise_rms_nm"], sigma, 0.05) and within(a5["lambda_nm"], 484 * px, 1e-9))
    report("5", ok, f"noise only: mostly_noise {a5['mostly_noise']:.0f}, snr_est {a5['snr_est']:.4f} (height-only "
                    f"{a5h['snr_est_h']:.4f}), noise_rms {a5['noise_rms_nm']:.4f} nm, signal_rms "
                    f"{a5['signal_rms_nm']:.4f} nm (floor left by the debiasing), lambda {a5['lambda_nm']:.0f} nm = scan "
                    f"width, lag_px {a5['lag_px']}, pair_corr {a5['pair_corr']:+.4f}")

    # (6) the feedback simulator -----------------------------------------------------------------------------
    from copilot.sim.afm_sim import LoopParams, NoiseParams, scan_image

    res = {}
    for Ki in (500.0, 8000.0):
        s = scan_image(h, pixel_size_nm=px, line_rate_hz=2.0, loop=LoopParams(Ki=Ki), noise=NoiseParams(), scan_seed=7)
        a = analyse(s["height_trace"], s["height_retrace"], s["error_trace"], s["error_retrace"], pixel_size_nm=px)
        res[Ki] = (a, truth(s["height_trace"], s["height_retrace"], h, pixel_size_nm=px))
    ok = (all(within(a["err_est_nm"], t["true_err_ideal_plane_nm"], 0.25) for a, t in res.values())
          and res[500.0][0]["err_est_nm"] > res[8000.0][0]["err_est_nm"])
    report("6", ok, "afm_sim, 500 x 500, 2 nm/px, 2 Hz, default noise; " + "; ".join(
        f"Ki {Ki:.0f}: err_est {a['err_est_nm']:.4f} vs true {t['true_err_ideal_plane_nm']:.4f} nm (tol 25 %), "
        f"height-only err_est_h {a['err_est_h_nm']:.4f}, noise {a['noise_rms_nm']:.4f}, tracking "
        f"{a['tracking_rms_nm']:.4f} (height-only {a['tracking_h_rms_nm']:.4f}), line_common "
        f"{a['line_common_rms_nm']:.4f}, line_jump {a['line_jump_rms_nm']:.4f} nm, lag {a['lag_px']:.2f} px (predicted "
        f"{2 * 500 * 2.0 / Ki:.2f}), lambda {a['lambda_nm']:.1f} nm (true {t['true_lambda_nm']:.1f}), snr_est "
        f"{a['snr_est']:.1f} (true {t['true_snr']:.1f}), pair_diff_rms {a['pair_diff_rms_nm']:.4f} nm, error_gain_fit "
        f"{a['error_gain_fit']:.3f}" for Ki, (a, t) in res.items()))

    dt_all = time.perf_counter() - t_all
    if fails:
        print(f"FAILED: {', '.join(fails)} ({dt_all:.0f} s)")
        return 1
    print(f"all checks passed ({dt_all:.0f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(_self_check())
