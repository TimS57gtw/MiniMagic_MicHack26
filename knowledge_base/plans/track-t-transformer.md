# Track T: transformer tip estimator

Status: PC 3 set up and PyTorch verified there (2026-12-15); T1 not started. Updated: 2026-12-15 (first written by the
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
Updated 2026-12-15 about 17:15 by the track T session on PC 3.

**PC 3 set up (2026-12-15), P0.3 done on this PC:**
- Repo cloned on `main`, in sync with `origin` at `5aa3404`. Untracked `CLAUDE.local.md` holds the local paths.
- Env `microhack` created from `environment.yml` with conda 22.9 (classic solver, 19 min).
- PyTorch 2.15.0 conda-forge build `cuda134_mkl` (plus `libtorch`, cuDNN, `cuda-*` 13.4; 36 packages, 2 GB, nothing
  upgraded or removed; numpy 2.5.5 and scipy 1.18.1 unchanged) installed with a standalone micromamba (solve 10 s;
  the classic conda solver took more than 10 min for the same solve on PC Nick). GPU RTX 3080 10 GB, driver 621.14
  (CUDA up to 13.5).
- `scratches/torch_check.py` passes in both import orders under `conda run -n microhack`: numpy BLAS, numba
  `prange` (layer tbb), torch CPU matmul, CUDA available, GPU matmul and conv bit-identical on repeat. The OpenMP
  clash of the pip wheel ([gotchas](../gotchas.md)) does not occur with this build.
- Auburn zip downloaded from the challenge's Box link: 1,682,038,263 bytes, SHA-256 matches; extracted to the
  default `../HackathonNSF_ext/auburn/src`, so `AUBURN_ROOT` is not needed.
- Self-checks pass on PC 3 (all "ok" or "all checks passed"): `scripts/dt_feedback.py`, `scripts/auburn_fast.py`
  (bit-identical), `scripts/afm_loop.py`, `scripts/auburn_pid.py`, `copilot.sim.dilate`, `copilot.sim.afm_sim`,
  `copilot.tip.villarrubia`, `copilot.features.lines`, `copilot.e2e`, `copilot.official.datasets`,
  `copilot.features.build`, `copilot.official.scoring` (baseline: 38 of 40 missed, median latency 357.5 lines).
  These run with PyTorch installed in the env.

**Install gotchas seen here (proposed for the shared gotchas page at the next merge):**
- micromamba's default package cache (`AppData\Roaming\mamba\pkgs\https\conda.anaconda.org\...`) pushes a file of
  `scikit-build-core` (a PyTorch dependency) past the Windows 260-character path limit (`LongPathsEnabled` = 0):
  the first install stopped halfway (10 small noarch packages linked, no rollback). Fix: a short cache via
  `CONDA_PKGS_DIRS`, then rerun; it completed.
- `copilot` modules must be run as `python -m copilot.<module>` from the repo root; `python copilot/x.py` fails
  with `ModuleNotFoundError: copilot`.

**`environment.yml`:** lists `pytorch=*=cuda*` (conda-forge) since 2026-12-15. PC Nick and PC Tim: run
  `conda env update -n microhack -f environment.yml --prune` (or the micromamba command in the file's comment), then
  `scratches/torch_check.py` in both import orders and the self-checks.

**Open:** PC Nick and PC Tim verify their env after the update. T1 not started. Both people look after PC 3.
