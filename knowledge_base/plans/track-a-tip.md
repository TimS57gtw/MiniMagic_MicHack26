# Track A: tip estimation and official 3.10 scoring

Status: Not started. Updated: 2026-12-15 (written by the planning session on PC Nick as the starting brief).
This page is the handoff of track A. The session that runs the track keeps the "State" section current; other
sessions do not edit this page.

## Start here
Read, in this order: [protocol](../protocol.md), [current task](../current-task.md),
[milestone plan](2026-12-15-milestone-plan.md) (rules and packages A*, P0.4, P0.5),
[ADR-0003](../decisions/0003-scan-copilot-scope-and-working-mode.md),
[Auburn tip emulator](../concepts/auburn-tip-emulator.md) (especially "Spec facts"),
the critique sections "Fit to official 3.10 scoring" and "Tip estimation" in
[critique](2026-12-15-overview-critique.md), [gotchas](../gotchas.md).

## Scope
The guaranteed system for challenge 3.10: per-line measurements, a tip-event detector outside any model,
Villarrubia per segment, the tracker, and the official numbers with the replay audit. Two signals exist in the
project; this track owns the first one, "tip event" (the tip changed).

## Owns
`copilot/features/`, `copilot/detect/`, `copilot/tracker/`, `copilot/official/` (scoring wrapper, detector class,
seed lists), and the Villarrubia module once P0.1 has moved it into the package. Does not edit the simulator,
the viewer, the quality score or the shared interfaces file (changes to interfaces go through a merge session).

## Packages, in order
1. P0.4 scoring wrapper with the replay audit; baseline reproduced (38 of 40 missed, median 358 lines, macro-F1
   0.10). Does not depend on the shared interfaces: start at once.
2. P0.5 seed lists for training, tuning and clean-scan calibration, away from the official validation seeds and
   from afMLevel data.
3. A1 per-line measurements in numba. A2 tip-event detector through the official harness. A3 scan generation.
4. A4 tracker (segments, before and after tips, redo, three stripe states). A5 per-class analysis.
Done checks and times are in the milestone plan.

## Facts that save time
- The scored interface is `step(y, row_trace, row_retrace) -> (p_deg, class_probs)`; a miss or a premature trigger
  costs `n_lines - onset`; the class is read on the last line; onsets lie in lines 103-921.
- The blind-test run never calls `finalize()` and its CSV has no tip or surface columns, so reconstruction counts
  on val only. The blind-test package ships no simulator or metrics code: the detector must not import them.
- Villarrubia's running estimate only gets sharper: restart it after each event. Its threshold must be about six
  times the noise sigma.
- Official runs: deterministic, no state carried between scans. The free mode may carry tracker state.
- The transformer (track T) is built in parallel and may later become one more measurement for the detector.

## State
Updated 2026-12-15 (session `Tim-A-tip`, PC Tim). Status: In progress. Files uncommitted (commit needs a person's
request).
- **P0.4 done.** `copilot/official/scoring.py`: `score("pkg.module:Class", split="val")` runs a detector through
  the organisers' `harness.run_scan` + `audit_causality` (replay audit, 1 cut per scan as in the official CLI) on
  the decrypted gated streams, in a process pool, and returns `metrics.score_scans` output. Self-check
  (`python -m copilot.official.scoring`, PC Tim, 37 s): the audit catches the organisers' `PeekingDetector`; the
  baseline equals `baseline_t009_scores.json` exactly (tau 0.8555, FAR 0, 38 of 40 missed, median 357.5, mean
  408.8, macro-F1 0.102, same confusion matrix). No radius/surface RMSE yet (package ships no truth archives;
  comes with regenerated truth). `tau_splits=("train", "val")` gives the spec's pooled calibration.
- **P0.5 done.** `copilot/official/datasets.py`: lists `train` (seeds 1,000,000+, 6000), `tune` (2,000,000+, 600),
  `clean_calib` (3,000,000+, 3000, clean only) as a rule in git; `label(name, i)` gives a full manifest-style
  label, `generate(label)` the scan with truth. Self-check (PC Tim): official `scan_val_020` regenerated bit for
  bit through the same path; no collision with any official seed; fast path bit-identical. Analytic surfaces
  only, so no DNA-like low-relief scenes (20 % of the official mix): open gap for clean-scan calibration.
- `copilot/__init__.py` and `copilot/official/__init__.py` are empty files created here (P0.1 on PC Nick may
  create the same `copilot/__init__.py`: keep it empty or merge by hand).
- P0.4 and P0.5 committed on PC Tim as `601e6ce` (not pushed; `Hack_Supervisor` merges).
- Contracts review (P0.1, `copilot/contracts.py` v1 from `Nick-B-Sim`, 2026-12-15): ok to build on. Asked for
  `ScanHeader.official(scan_info)` with a `nominal_tip` field and `sample_source` / `sample_category` dropped, an
  optional `finalize()` named in the `Estimator` docstring, and p_event / class_probs validation equal to the
  harness. Not verified whether adopted: check the file after the merge.
- Villarrubia moves to `copilot/tip/villarrubia.py` with track B's merge; do not create `copilot/tip/` before.
- Working mode (supervisor, 2026-12-15): this session orchestrates; packages go to subagents, the session reruns
  each self-check before reporting a number, commits own files by path, reports to `Hack_Supervisor`.
- **A1 running** (subagent, `copilot/features/lines.py`): causal per-line measurements `LineMeasurer.step` /
  `measure_scan`: noise sigma, trace/retrace residual, relief, line-to-line up/down change, top count, two-sided
  and one-sided drops at lags 1..32 px (sharpest top and steepest edge the tip allowed), and a ghost measurement
  (gradient cross-correlation at 5-40 nm lags, short against long time constant). Deferred to A2: the residual
  after removing the previous tip estimate (needs Villarrubia per segment). Plots go to `results/track_a/`.
- **Crash with the direct interpreter fixed** (2026-12-15): `F:\Anaconda\envs\microhack\python.exe -m
  copilot.official.scoring` died with `BrokenProcessPool`; cause is the known OPEN gotcha (BLAS call without env
  activation, here `polyfit` in the baseline's `finalize`). Reproduced in a 5-line script (exit 127); with the
  env's `Library\bin` first on `PATH` plus `os.add_dll_directory` before the numpy import it passes.
  `scoring.py` now does this at import (workers too); both self-checks rerun with the direct interpreter: pass.
  Other modules started directly still need it (import `copilot.official.scoring` first, or use `conda run`).
- **P0.5 gap, image-based scenes (decision with the user, nothing built):**
  - Where the official ones come from: afMLevel AFM images (`DNA_supercoiling` in train, `kinetoplast_DNA` in
    val; an upstream Hugging Face set, CC BY 4.0) and SimuScan PNGs (`data/raw/simuscan_v2_5nm_px/<class>/images/`
    with an assumed relief of 2 nm, per `source_details` in the manifests). The zip ships neither; counts:
    train 18 of 150, val 9 of 50 (3 afMLevel, 6 SimuScan).
  - To close it exactly: download both upstream sets and run them through `simulate_scan` as surfaces. Risk
    (critique, "Simulator"): the hidden test probably draws from the same upstream images, so training on them
    is a leak. Not recommended (my view).
  - Size of the gap: smaller than "no low relief". The analytic `linear_fibers` and `circular_fibers` kinds are
    already DNA-like (radius 3-7 nm, height 1-3 nm) and are 2 of 6 kinds in every list. Missing is the texture of
    real images (their own noise, background roughness, features already dilated by a real tip).
  - Bias: yes, the tune list is easier than the official validation mix for about 18 % of the scans; numbers on
    `tune` are optimistic there and a tau from `clean_calib` alone may be too low for image-based clean scans.
  - Cheap mitigations: (a) report every number also on the official train split (150 scans, 18 image-based),
    which no list of ours touches; (b) the final tau comes from the 40 official clean scans as the spec says,
    `clean_calib` only shapes the detector; (c) if wanted, a synthetic low-relief class from track B's
    rough-surface generator added as a seventh kind (new list entries only, old ones unchanged).
- Plan for A3: store measurements and labels per generated scan, not the scans (12 MB each); scans regenerate
  from the seed lists.
- Next: rerun A1's self-check, commit, then A2 and A3.
