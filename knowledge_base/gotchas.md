# Gotchas

Updated: 2026-12-14

Each entry carries a status `ANTICIPATED`, `OPEN`, or `RESOLVED (YYYY-MM-DD)`
plus symptoms, evidence, fix, and residual risk.

## ANTICIPATED: private repo vs open-submission rule
- Symptom: hackathon FAQ says all submitted data, code, results must be open; shared repo is private.
- Evidence: [research summary](sources/2026-12-11-research-prior-hackathons.md) (Not verified by us).
- Fix: separate public submission repo generated from an allowlist, never linked to this one:
  [ADR-0001](decisions/0001-public-repo-generated-from-allowlist.md), [git-publish](workflows/git-publish.md).
- Residual risk: prior STM-simulation / ML-DFT work; decide before ingesting it.

## ANTICIPATED: `nanosurf` 2.x may not support Naio
- Symptom: 2.0.7 docs do not name Naio; 1.9 docs do.
- Evidence: [Nanosurf Python tooling](sources/2026-12-11-research-nanosurf-python.md).
- Fix: test on the instrument PC; fall back to `nanosurf<2`. Scripting Interface option must be active.
- Residual risk: scripting option may need a licence.

## RESOLVED (2026-12-14): DTMicroscope server does not start on Windows via entry point
- Symptom: `run_server_afm` / `run_server_stem` shell out to `nohup python ... &`, which doesn't exist on Windows.
- Evidence: `DTMicroscope/commands.py` at `17245ba`.
- Fix: run `python scripts/dt_server.py` (also speeds up `real_PID` about 40x); pass an absolute `data_path`.
  See [digital twins 2026](concepts/digital-twins-2026.md).
- Residual risk: only one artefact per `modification` list takes effect (returns inside loop).

## OPEN: `microhack` python crashes in numpy when the env is not activated
- Symptom: running `<conda root>\envs\microhack\python.exe` directly makes any BLAS call crash with
  Windows error `0xc06d007f` (for example `a @ a`, or matplotlib's `fig.canvas.draw()`). Imports still work.
- Evidence: PC 1, 2026-12-14. Same code passes under `conda run -n microhack`. `PATH` lists
  `F:\Mamba\Library\bin` first, so the Mamba base's MKL/OpenMP DLLs load instead of the env's (inferred).
- Fix: always run from an activated env (`conda activate microhack` or `conda run -n microhack ...`),
  including the DTMicroscope server and the Jupyter kernel.
- PC 2, 2026-12-14: reproduced. `<conda root>\envs\microhack\python.exe` run directly dies at the
  first `a @ a` (imports pass, exit 127 from Git Bash); the same script passes under `conda run -n microhack`.
  So this is not specific to PC 1's Mamba PATH.
- Also PC 2: `conda run -n microhack python -c "<multi-line code>"` fails with a conda error report. Pass a
  script file instead.
- Residual risk: cause on PC 2 not diagnosed (which DLL is missing is Not verified).
- Also hits the Auburn 3.10 emulator (2026-12-14): `numpy.polyfit` in its baseline kills a direct `python.exe` run;
  its tests pass under `conda run -n microhack`.
