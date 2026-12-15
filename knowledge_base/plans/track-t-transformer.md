# Track T: transformer tip estimator

Status: Not started; blocked on PyTorch verification and the PC 3 setup. Updated: 2026-12-15 (written by the
planning session on PC Nick as the starting brief). This page is the handoff of track T. The session that runs the
track keeps the "State" section current; other sessions do not edit this page.

## Start here
Read, in this order: [protocol](../protocol.md), [current task](../current-task.md),
[milestone plan](2026-12-15-milestone-plan.md) (rules, packages P0.3, T1-T3, overnight mode),
the overview sections "Tip estimation" and amendments 4 and 9 in [overview](2026-12-15-scan-copilot-overview.md),
the critique section "Tip estimation" in [critique](2026-12-15-overview-critique.md),
[gotchas](../gotchas.md) (PyTorch and OpenMP), [Auburn tip emulator](../concepts/auburn-tip-emulator.md).

## Scope
A learned tip estimator, built in parallel to the guaranteed classical system, mostly unattended and overnight on
PC 3. It is not on the never-dropped list. Decision on Wednesday 18:00 how it enters the results: main estimator,
one more measurement for the detector, or outlook.

## Owns
`copilot/learned/` (data pipeline, model, training and evaluation scripts) and its trained models (on the data
drive or the shared network drive, not in git). Uses track A's seed lists and the shared tip description.

## Packages, in order
1. P0.3 verify PyTorch with numpy and numba in one process (`scratches/torch_check.py`), then add it to
   `environment.yml`; set up PC 3 (environment, repository, Auburn package, `AUBURN_ROOT`).
2. T1 data pipeline and first training run. T2 repeatability on CPU and first accuracy number. T3 comparison with
   Villarrubia and ColabBTR on the tuning scans.

## Design decided so far
- Tip as the maximum of K lobes (offset, recess, two curvature radii, angle; main apex with cone angle and plateau
  radius). Loss on the rendered kernel, only down to the depth the scene can reach. A sine description is an
  optional comparison.
- Input: a thin stripe of the newest lines (trace and retrace) with earlier lines as context; about 130 lines of
  context at 1 nm/px; the network answers for the newest stripe. Outputs: lobe parameters, confidence, "stripe is
  valid". Convolution stem plus transformer encoder.
- Tracker and alarm stay outside the network (track A). Stretch: the network receives the current guess and outputs
  an update. A learned quality estimate for track Q is a second stretch.
- Lobes pointing at rows not yet scanned cannot be seen earlier: a latency floor of up to 40 lines.
- For the official harness: CPU inference with deterministic settings, fixed shapes, no state between scans; test
  with the replay audit before any number is reported.

## State
Nothing started. PyTorch on PC Nick: the pip wheel collides with the env's OpenMP; the conda-forge CUDA build was
installed by the user and is untested. Both people look after PC 3.
