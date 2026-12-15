# Current task

Updated: 2026-12-15T08:37:08+01:00

## Objective and status
Pre-hackathon project setup. Status: In progress (KB, git, research, env and AFM twin on both PCs done; project
topic open).

## Completed and verified
- KB scaffold, skills, root CLAUDE.md; link check passed 2026-12-11T16:07:22+01:00.
- Git repo pushed to `origin` 2026-12-11.
- Conda env `microhack` created on PC 1; imports of numpy, scipy, matplotlib checked.
- PC 2 onboarded 2026-12-14: env created from `environment.yml`; numpy, scipy, matplotlib, numba, sidpy, Pyro5,
  DTMicroscope import; BLAS and matplotlib draw pass under `conda run -n microhack`.
- AFM twin runs on both PCs. PC 2, 2026-12-14: all code cells of `scratches/DTM_Test.ipynb` passed headless, in
  server and in-process mode. Twin probed for training-data use:
  [digital twins 2026](concepts/digital-twins-2026.md). `scripts/dt_feedback.py` not run on PC 2.
- Research filed (unverified secondary summaries): [sources](sources/index.md).
- PC 1, 2026-12-14: 62 challenges filed; other twins surveyed; Auburn 3.10 emulator run, sped up and toured
  ([notes](concepts/auburn-tip-emulator.md)); decision guide 3.10 + 1.12 written (see below).

## Active plan and relevant knowledge
[Project setup plan](plans/2026-12-11-project-setup.md), [project overview](project-overview.md),
[gotchas](gotchas.md), [patterns](patterns.md).

## Open questions and blockers
- Project topic: 62 challenges filed 2026-12-14 ([challenges](sources/2026-12-14-hackathon-challenges.md)).
  Shortlist under consideration: 1.12, 1.20, 1.23, 2.10, 3.1, 3.8, 3.10. No choice made.
- Naio hardware use and allowed scope: deferred by user until the challenges are read.
- Open-submission rule: decided 2026-12-14, separate public repo generated from an allowlist
  ([ADR-0001](decisions/0001-public-repo-generated-from-allowlist.md), [git-publish](workflows/git-publish.md)).
  Nothing is on the allowlist yet.
- Auburn 3.10 emulator explored 2026-12-14 (PC 1): runs in `microhack`, ground truth recoverable, numba speed-ups
  (`scripts/auburn_fast.py`), tour `scratches/Auburn_Tour.ipynb`; baseline misses 38/40 ([notes](concepts/auburn-tip-emulator.md)).
  **PC 2 needs:** `conda env update -n microhack -f environment.yml --prune` (adds `cryptography`) and the zip
  extracted to `../HackathonNSF_ext/auburn/src` (or `AUBURN_ROOT`).

## Next concrete action
Decide the topic with the [decision guide 3.10 + 1.12](plans/2026-12-14-decision-guide-3-10-1-12.md) (Tuesday checkpoints;
recommends 3.10 main, 1.12 side if real silicon data). Then define project goal, constraints and first
milestone. If the project trains a model on twin data: build a generator on the twin's filter functions
(see "Using the twin for training data" in [digital twins 2026](concepts/digital-twins-2026.md)).

## Working state
- Repository / branch: `main`, pushed to `origin`; see `git log` for HEAD.
- Uncommitted work: all PC 1 work of 2026-12-14 (KB pages, `scripts/auburn_fast.py`, `scratches/Auburn_Tour.ipynb`,
  `scratches/qexp_3_10_vs_1_12.py`, `environment.yml`) until `/git-sync`; check `git status`.
- Tests: none; no application code. Self-checks in `scripts/dt_feedback.py` and `scripts/auburn_fast.py` (`__main__`).
- Running processes: none.
- Per-PC paths (interpreter, DTMicroscope clone): untracked `CLAUDE.local.md`.

## Latest checkpoint
[sessions/2026-12-15-083708-challenges-auburn-decision-guide.md](sessions/2026-12-15-083708-challenges-auburn-decision-guide.md)
