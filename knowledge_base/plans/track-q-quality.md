# Track Q: the quality score (challenge 1.12)

Status: Data look and literature done; bench not started. Updated: 2026-12-15 (written by the planning session on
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
Q1a (data look) and Q1b (literature) done and filed. Next: Q1c, as soon as track B's silicon generator exists; the
bench itself can be written against a placeholder surface before that. Track B also adds a WaveMode-like feedback
option (B1w) tuned to the Nanosurf data; use it for the silicon sweeps once it exists.
