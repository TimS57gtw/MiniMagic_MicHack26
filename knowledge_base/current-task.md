# Current task

Updated: 2026-12-14T11:21:51+01:00

## Objective and status
Pre-hackathon project setup. Status: In progress (KB, git, research, env on both PCs done; project topic open).

## Completed and verified
- KB scaffold, skills, root CLAUDE.md; link check passed 2026-12-11T16:07:22+01:00.
- Git repo pushed to `origin` 2026-12-11.
- Conda env `microhack` created on PC 1; imports of numpy, scipy, matplotlib checked.
- PC 2 onboarded 2026-12-14: env created from `environment.yml`; numpy, scipy, matplotlib, numba, sidpy, Pyro5,
  DTMicroscope import; BLAS and matplotlib draw pass under `conda run -n microhack`. DTMicroscope server not run there.
- Research filed (unverified secondary summaries): [sources](sources/index.md).

## Active plan and relevant knowledge
[Project setup plan](plans/2026-12-11-project-setup.md), [project overview](project-overview.md), [gotchas](gotchas.md).

## Open questions and blockers
- Naio hardware use and allowed scope: deferred by user until challenges are out.
- Project topic: challenges released 2026-12-14.
- Private repo vs open-submission rule. See [gotchas](gotchas.md).

## Next concrete action
Challenges are released 2026-12-14: read them with the user, then define project goal, constraints and first
milestone. Digital twins: [how-to](concepts/digital-twins-2026.md); DTMicroscope deps in `environment.yml`

## Working state
- Repository / branch: `main`, pushed to `origin`; see `git log` for HEAD.
- Uncommitted work: none as of the PC 2 onboarding sync 2026-12-14; check `git status`.
- Tests: none; no application code.
- Running processes: none.

## Latest checkpoint
[sessions/2026-12-14-085303-env-push-handoff.md](sessions/2026-12-14-085303-env-push-handoff.md)
