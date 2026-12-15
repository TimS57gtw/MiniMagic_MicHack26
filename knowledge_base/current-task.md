# Current task

Updated: 2026-12-15T09:02:30+01:00

## Objective and status
Pre-hackathon project setup. Status: In progress (KB, git, research, env, AFM twin and Auburn emulator verified
on both PCs; topic decided 2026-12-15; project goal and first milestone open).

## Completed and verified
- KB scaffold, skills, root CLAUDE.md; link check passed 2026-12-11T16:07:22+01:00.
- Git repo pushed to `origin` 2026-12-11.
- Conda env `microhack` created on PC 1; imports of numpy, scipy, matplotlib checked.
- PC 2 onboarded 2026-12-14: env created from `environment.yml`; numpy, scipy, matplotlib, numba, sidpy, Pyro5,
  DTMicroscope import; BLAS and matplotlib draw pass under `conda run -n microhack`.
- AFM twin runs on both PCs. PC 2, 2026-12-14: all code cells of `scratches/DTM_Test.ipynb` passed headless, in
  server and in-process mode. Twin probed for training-data use:
  [digital twins 2026](concepts/digital-twins-2026.md).
- **PC 2 ready (full check 2026-12-15, all under `conda run -n microhack`):** env matches `environment.yml`
  (`cryptography` 51.0.1 present, DTMicroscope at `17245ba`); imports, BLAS, matplotlib draw, numba parallel, AES-GCM
  pass; `scripts/dt_feedback.py` self-checks pass; `scratches/DTM_Test.ipynb` headless in-process and against
  `scripts/dt_server.py` (15 cells, 13 figures each); `scratches/dtm_probe.py` runs. Auburn zip downloaded (size and
  SHA-256 match), `scripts/auburn_fast.py` bit-identical, emulator tests 93/94 (same POSIX-only failure as PC 1),
  `scratches/Auburn_Tour.ipynb` headless (16 cells, 15 figures), `scratches/qexp_3_10_vs_1_12.py` runs.
  Details: [Auburn notes](concepts/auburn-tip-emulator.md), [session](sessions/2026-12-15-090230-pc2-full-check.md).
- Research filed (unverified secondary summaries): [sources](sources/index.md).
- PC 1, 2026-12-14: 62 challenges filed; other twins surveyed; Auburn 3.10 emulator run, sped up and toured
  ([notes](concepts/auburn-tip-emulator.md)); decision guide 3.10 + 1.12 written (see below).

## Active plan and relevant knowledge
[Project setup plan](plans/2026-12-11-project-setup.md), [project overview](project-overview.md),
[gotchas](gotchas.md), [patterns](patterns.md).

## Open questions and blockers
- Topic decided 2026-12-15: 3.10 main, 1.12 side ([ADR-0002](decisions/0002-topic-3-10-main-1-12-side.md)).
  Own Nanosurf AFM + STM silicon data exist (AFM likely not atomic resolution); bring in only when needed.
  Idea filed: PID feedback in the Auburn emulator ([plans, Ideas](plans/index.md)).
- Naio hardware use and allowed scope: deferred by user until the challenges are read.
- Open-submission rule: decided 2026-12-14, separate public repo generated from an allowlist
  ([ADR-0001](decisions/0001-public-repo-generated-from-allowlist.md), [git-publish](workflows/git-publish.md)).
  Nothing is on the allowlist yet.
- Auburn 3.10 emulator explored 2026-12-14 (PC 1): runs in `microhack`, ground truth recoverable, numba speed-ups
  (`scripts/auburn_fast.py`), tour `scratches/Auburn_Tour.ipynb`; baseline misses 38/40 ([notes](concepts/auburn-tip-emulator.md)).
  Runs on PC 2 since 2026-12-15 (emulator found through `AUBURN_ROOT`, see [patterns](patterns.md)).

## Next concrete action
Define project goal, constraints and first milestone for 3.10 + 1.12; run the guide's checkpoints 2-3
([decision guide](plans/2026-12-14-decision-guide-3-10-1-12.md)). If the project trains a model on twin data: build a generator on the twin's filter functions
(see "Using the twin for training data" in [digital twins 2026](concepts/digital-twins-2026.md)).

## Working state
- Repository / branch: `main`, pushed to `origin`; see `git log` for HEAD.
- Uncommitted work: none expected; the PC 2 check and this checkpoint go out with the `/git-sync` of 2026-12-15
  (PC 2). Check `git status`.
- Tests: none; no application code. Self-checks in `scripts/dt_feedback.py` and `scripts/auburn_fast.py` (`__main__`);
  both pass on PC 1 (2026-12-14) and PC 2 (2026-12-15).
- Running processes: none.
- Per-PC paths (interpreter, DTMicroscope clone, Auburn emulator): untracked `CLAUDE.local.md`.

## Latest checkpoint
[sessions/2026-12-15-090230-pc2-full-check.md](sessions/2026-12-15-090230-pc2-full-check.md)
