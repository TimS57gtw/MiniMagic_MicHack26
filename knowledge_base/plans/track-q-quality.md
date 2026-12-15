# Track Q: the quality score (challenge 1.12)

Status: Data look and literature done; bench (Q1c) in work. Updated: 2026-12-15 (written by the planning session on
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
Updated: 2026-12-15 (session `Nick-Q-Quality`, PC Nick).

Q1a (data look) and Q1b (literature) done and filed. **Q1c in work, nothing verified yet:** three subagents write
`copilot/quality/metrics.py` (candidates and truth), `bench.py` with `placeholder.py` (sweeps, resumable CSV, time
budget, ranking with pass/fail checks) and `nhf.py` (Nanosurf loader). The files are untracked until the
orchestrating session has rerun each self-check. Bench results go outside the repo (`--out`, on PC Nick the folder
`q_bench` next to the other external data).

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

Open question that may change the candidate list (Q1d): in the Nanosurf files the error channels of trace and
retrace correlate positively (about +0.48 in the exploration's per-file table), while a lagging contact-mode loop
predicts a negative correlation. The WaveMode error channel may not carry the tracking error the way `afm_sim`
does; then only the height-only variants apply to the real data. Not verified; the loader package checks the
calibration.

From track B (commit d9df558): `copilot.sim.dilate.dilate_tips` and `copilot.samples.scan.scan_sample` exist; the
silicon and microstructure generators are in work there. Next: rerun the three self-checks, run the small sweep,
commit, switch the bench from the placeholders to track B's dilation and generators, prepare the overnight sweep.
Track B also adds a WaveMode-like feedback option (B1w) tuned to the Nanosurf data; use it for the silicon sweeps
once it exists.
