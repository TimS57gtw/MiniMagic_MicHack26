# Track Q: the quality score (challenge 1.12)

Status: Data look and literature done; bench (Q1c) runs, small sweep ranked; full sweep next. Updated: 2026-12-15 (written by the planning session on
PC Nick as the starting brief). This page is the handoff of track Q. The session that runs the track keeps the "State"
section current; other sessions do not edit this page.

## Start here
Read, in this order: [protocol](../protocol.md), [current task](../current-task.md),
[milestone plan](2026-12-15-milestone-plan.md) (rules and packages Q1c, Q1d, B3),
[Nanosurf dataset](../concepts/nanosurf-roughness-silicon-dataset.md),
[quality score and noise research](../concepts/quality-score-noise-research.md) (noise entry points, validation
protocol in section 3), [novelty re-check](../concepts/novelty-claims-recheck.md) (FRC objections, alternatives,
ranking), the critique section "Quality score" in [critique](2026-12-15-overview-critique.md).

## Scope
Quality has two parts (user decision). This track owns both scores and the second signal, the "quality alarm".
- General image quality: noise, drift, vibration, electronics, feedback. Reference-free. This is the core of 1.12
  and it is chosen by experiment.
- Tip part: once a tip is estimated, reference images of the operator's sample class simulated with a fresh tip
  against the estimated tip ("at most X % with this tip"), plus the three-step chain.

## Owns
`copilot/quality/`, the metric bench and its sweep scripts, the loader for the Nanosurf files. Needs from track B:
the rough-silicon generator and `afm_sim`. Does not edit simulator, detector or control code.

## Packages, in order
1. Q1c metric bench: sweeps of noise, gains, speed, vibration, drift and tip on rough silicon and one structured
   class; every candidate against the true image error (truth: the surface, and the surface dilated by the true
   tip). Small sweep first, full sweep overnight.
2. Q1d choose the metric and apply it to the 40 Nanosurf files.
3. B3 tip part on reference images, checked against truth on simulation.

## What is settled, and what the experiment must answer
- Settled by the user: trace against retrace is the core comparison; that it cannot see tip artefacts shared by both
  directions is accepted, because the tip has its own part. The scan angle of the Nanosurf data is not relevant.
- Settled by the data: even/odd-line splits count real surface as noise on this data; the spectrum has no white
  floor to fit; line-offset jumps (0.5-1 nm) are the largest disturbance and vanish under per-line levelling, so
  they need their own part.
- To work out (the user expects this to need care): separating signal from noise in the trace/retrace pair.
  Known issues: a lateral shift of 1-3 px that depends on the session (sub-pixel registration); feedback lag acts
  in opposite directions in the two passes, so the direction-odd part is feedback and the direction-even part is
  surface plus tip; noise is correlated along the fast axis; drift and vibration are common to both passes;
  repeat frames of the same area (20-80 nm drift) give an independent noise estimate to check against.
- Pass criteria: the score follows the true error across the sweeps, is not improved by low gains or smoothing
  (measured in `afm_sim`: Ki 500 gives 10.7 pm noise but 86 pm tracking error; Ki 8000 gives 27.6 pm and 9 pm), drops
  for disturbances common to both passes, and can say "mostly noise".
- Candidates: pair subtraction with cross-covariance; the same per spatial frequency, reported as a repeatability
  limit in nm; single-channel correlation extrapolation as a cross-check; the error channel for tracking; a slow-
  axis part for line jumps and stripes; a common unit for both parts (smallest repeatable detail in nm); a learned
  estimate from the transformer (track T) as a comparison.
- Real data can validate only the noise part, the stability across repeats and the order of the sessions. There are
  no sweeps, no tip change and no labels in it.

## State
Updated: 2026-12-15 about 18:55 (session `Nick-Q-Quality`, PC Nick).

Q1a and Q1b done and filed. **Q1c: done-check met.** The code is in `copilot/quality/`; the track session reran
the self-checks of `metrics.py`, `placeholder.py` and `nhf.py` (all print "all checks passed") and the small sweep
from scratch (212 scans, 30 s with 4 workers, no failures).

Commands, from the repo root (`<dir>` outside the repo; on PC Nick the folder `q_bench` next to the other external data):
- `conda run -n microhack python -m copilot.quality.metrics` (same for `placeholder`)
- `conda run -n microhack python -I copilot/quality/nhf.py --data <Nanosurf folder>`
- `conda run -n microhack python -m copilot.quality.bench --sweep small --out <dir>`; `--sweep full` is 3750 scans,
  `--budget-min M` limits the time, a stopped sweep resumes, `--no-resume` starts over, `--rank-only` only ranks.

Surfaces: silicon from track B's `copilot/samples/silicon.py`; the structured class and the tip dilation still use
our placeholders. The row key does not contain the surface source: after switching a generator use `--no-resume`.

Small sweep, simulation only, 2 seeds (Spearman rho against the true error after plane removal; silicon / structured):

| Candidate | rho | Estimate off by, median / 90 % | Gains check | Smoothing check | Common-mode check |
|---|---|---|---|---|---|
| `err_est_h_nm` (height only) | 0.96 / 0.95 | 3 / 7 % ; 4 / 11 % | pass | FAIL | pass |
| `err_est_nm` | 0.95 / 0.95 | 3 / 13 % ; 4 / 13 % | pass | FAIL | pass |
| `err_est_jump_nm` | 0.94 / 0.96 | - | pass | FAIL | pass |
| `pair_diff_rms_nm` | 0.83 / 0.88 | - | pass | FAIL | see `ranking.md` |
| `pair_corr` | 0.79 / 0.87 | - | pass | FAIL / pass | see `ranking.md` |
| `lambda_nm` | 0.59 / 0.69 | - | pass | pass | see `ranking.md` |

- "Mostly noise" (estimated SNR below 1) is right in 98 % of the silicon scans; 18 of 98 truly are below 1.
- **No error estimate survives the smoothing cheat:** smoothing the heights by 4 px makes `err_est_nm` 63 % better
  while the truth is 129 % worse. `lambda_nm` is not fooled. Either the score takes raw data only, or both are
  reported together. Open decision for Q1d.
- The simulator uses the first-order lag the height-only estimate assumes, so its good result is partly built in.
- Common-mode check corrected by this session: a linear drift is removed with the plane, the truth does not move
  along that axis (ratio 1.00), and every candidate failed for that reason. Such axes are now skipped and named.

Design of the main candidate (proposal of this session, to be decided by the bench):
- `err_est_nm`: reference-free estimate of the RMS error of one pass against the true contact surface, as the sum of
  three variances: pass-independent noise, tracking error, common line offsets.
- Noise per fast-axis frequency from the trace/retrace cross-spectrum, N(k) = (P_T + P_R)/2 - |C_TR|. The magnitude
  of the line-averaged cross-spectrum is used, so no sub-pixel registration is needed.
- Tracking error from the cross-spectrum of the two error channels, |C_E(k)|: the tracking error is direction-odd
  and sensor noise averages out. Low gains raise this term, so they cannot win. In `afm_sim`, height + error =
  contact height, so the cross-spectrum of the corrected images gives the true signal power.
- Common line offsets: covariance of the trace and retrace line means, minus what an isotropic surface contributes.
- Common unit `lambda_nm`: the smallest wavelength at which the error power stays below half the signal power. It
  is a ratio per frequency, so smoothing does not improve it.
- Height-only variants (lag from the phase of the cross-spectrum, first-order loop assumed) for data without a
  usable error channel. Comparison baselines: Pearson trace/retrace, Liu-style mismatch, ACF nugget, PSD floor,
  Immerkaer.

Real data (all 40 files, `metrics.analyse`, measured by this session 2026-12-15):
- **The question on the WaveMode error channel is answered: it carries the tracking error.** After line levelling
  trace and retrace errors correlate at -0.69 to -0.82 in the rows checked, once shifted by 1-2 px. The earlier
  +0.48 came from a search for the largest positive correlation.
- **Its scale in nm is not settled.** The factor that makes height + error equal in both passes is 0.42 to 0.64
  instead of 1 (`error_gain_fit`). Either the nm of deflection is not nm of height in WaveMode, or scanner
  hysteresis contributes to the trace/retrace shift; the files cannot separate the two. With factor 1
  `tracking_rms_nm` (median 0.19 nm) is probably too large; the height-only value is 0.14 nm.
- Pass-independent noise: median 65 pm.
- `line_common_rms_nm` (median 0.35 nm, up to 1.1) dominates `err_est_nm` on real data and is largest in the first
  scans of a series. Inference: slow settling or creep that a plane does not remove. It would rank Diana_A_1 low,
  which looks best otherwise. Q1d has to separate slow bow from line jumps (`line_jump_rms_nm`, median 35 pm) first.

Next: full sweep; switch the structured class to track B's microstructure generator and the dilation to
`copilot.sim.dilate.dilate_tips` when track B reports them verified; Q1d (slow-axis part, error scale, smoothing).
Track B also adds a WaveMode-like feedback option (B1w) tuned to the Nanosurf data; use it for the silicon sweeps
once it exists.
