# Current task

Updated: 2026-12-14T14:25:14+01:00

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

## Active plan and relevant knowledge
[Project setup plan](plans/2026-12-11-project-setup.md), [project overview](project-overview.md),
[gotchas](gotchas.md), [patterns](patterns.md).

## Open questions and blockers
- Project topic: challenges are on the Miro board since 2026-12-14; not yet read into the KB.
- Naio hardware use and allowed scope: deferred by user until the challenges are read.
- Open-submission rule: decided 2026-12-14, separate public repo generated from an allowlist
  ([ADR-0001](decisions/0001-public-repo-generated-from-allowlist.md), [git-publish](workflows/git-publish.md)).
  Nothing is on the allowlist yet.

## Next concrete action
Read the Miro challenges with the user and file them in the KB, then define project goal, constraints and first
milestone. If the project trains a model on twin data: build a generator on the twin's filter functions
(see "Using the twin for training data" in [digital twins 2026](concepts/digital-twins-2026.md)).

## Working state
- Repository / branch: `main`, pushed to `origin`; see `git log` for HEAD.
- Uncommitted work: none after the sync that follows this checkpoint; check `git status`.
- Tests: none; no application code. Self-checks exist in `scripts/dt_feedback.py` (`__main__`).
- Running processes: none.
- Per-PC paths (interpreter, DTMicroscope clone): untracked `CLAUDE.local.md`.

## Latest checkpoint
[sessions/2026-12-14-142514-pc2-onboarding-twin-probe.md](sessions/2026-12-14-142514-pc2-onboarding-twin-probe.md)
