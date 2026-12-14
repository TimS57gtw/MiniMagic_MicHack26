# Log

Append-only, oldest first. Entry format:
`## [ISO-TIMESTAMP] operation | title` followed by a short linked entry.

## [2026-12-11T16:07:22+01:00] checkpoint | KB bootstrap, git setup, research
Snapshot: [session](sessions/2026-12-11-160722-bootstrap-and-research.md). New: sources (4), setup plan, gotchas (2).

## [2026-12-11T16:17:33+01:00] setup | conda env and first push
Env `microhack` created from `environment.yml`; user set Naio hardware use as optional. Updated [plan](plans/2026-12-11-project-setup.md), [patterns](patterns.md), [current task](current-task.md).

## [2026-12-14T08:53:03+01:00] checkpoint | env, first push, handoff
Snapshot: [session](sessions/2026-12-14-085303-env-push-handoff.md). Added root `README.md` (new-PC setup, daily loop).

## [2026-12-14T09:57:58+01:00] ingest | Mic-hackathon 2024 paper (arXiv:2506.08423)
[Summary](sources/2026-12-14-mic-hackathon-2024-paper.md): 2024 rubric (0-5 on innovation, technical execution, difficulty, teamwork, presentation), winners, deliverables. Setup plan row 8 marked done.

## [2026-12-14T10:06:16+01:00] ingest | 2026 digital twins + DTMicroscope test run
New [concept page](concepts/digital-twins-2026.md); AFM twin run locally (throwaway venv). Judging section and 2026 timeline added to [project overview](project-overview.md); Windows server gotcha in [gotchas](gotchas.md).

## [2026-12-14T10:54:50+01:00] setup | git-sync skill, DTMicroscope tour notebook
New [git-sync workflow](workflows/git-sync.md) + `.gitattributes` union merge for log and index files. Tour notebook `scratches/DTM_Test.ipynb`. Env-activation crash recorded in [gotchas](gotchas.md).

## [2026-12-14T11:18:29+01:00] fix | DTMicroscope real_PID slowness
Pure-Python PI loop in upstream `PI_trace` (10-21 s per scan). `scripts/dt_server.py` patches in a numba version (0.5 s, identical output). See [digital twins 2026](concepts/digital-twins-2026.md).

## [2026-12-14T11:21:51+01:00] setup | PC 2 onboarding
Env `microhack` created on PC 2 from `environment.yml`; untracked `CLAUDE.local.md` written. Non-activated BLAS crash reproduced on PC 2: [gotchas](gotchas.md). [Setup plan](plans/2026-12-11-project-setup.md) rows 6 and 7 done; [current task](current-task.md) updated.

## [2026-12-14T12:36:45+01:00] update | DTMicroscope in-process mode
Tour notebook `scratches/DTM_Test.ipynb` got a `USE_SERVER` flag (default in-process). Both modes tested, identical figures; in-process about 4x faster after setup. See [digital twins 2026](concepts/digital-twins-2026.md).

## [2026-12-14T12:54:10+01:00] update | DTMicroscope feedback resampling
Found Fourier-resampling ringing in upstream `real_PI`; added `scripts/dt_feedback.py` (linear upsampling, per-pixel averaging, variable tip speed). Small effect on the sample dataset. See [digital twins 2026](concepts/digital-twins-2026.md).

## [2026-12-14T13:01:22+01:00] update | DTMicroscope Z-piezo model
Added a second-order Z-piezo model with a real-time PI controller to `scripts/dt_feedback.py`. Raising the clock alone just strengthens upstream's per-sample gains, and upstream's loop is stable only because of its surface clamp. Routh limit Ki < 2 zeta w0 reproduced. See [digital twins 2026](concepts/digital-twins-2026.md).

## [2026-12-14T13:56:29+01:00] update | DTMicroscope noise options
Added loop (detector) noise, Z-sensor noise, 1/f noise, x/y/z drift and line jumps to `scripts/dt_feedback.py`, all off by default and seedable. The twin itself has no noise. See [digital twins 2026](concepts/digital-twins-2026.md).

## [2026-12-14T13:58:28+01:00] decision | Public submission repo via allowlist
User decision: public repo generated from cleared paths, never revealing this repo. [ADR-0001](decisions/0001-public-repo-generated-from-allowlist.md), new workflow [git-publish](workflows/git-publish.md), `publish/` (allowlist, denylist, notebook stripper).

## [2026-12-14T14:27:35+01:00] update | Physical tip model, synthetic-data use, speed demo
`scripts/dt_feedback.py` imports without DTMicroscope and gains `tip_dilate` (sphere-capped cone in metres). Tour notebook 5e shows variable scan speed on the TU Braunschweig logo. See [digital twins 2026](concepts/digital-twins-2026.md).

## [2026-12-14T14:31:38+01:00] update | Variable scan speed map and retrace
`pid_scan` takes a 2D speed map and `trace="backward"`; tour notebook 5e shows a diagonal 1x -> 20x speed ramp on the logo, trace and retrace. See [digital twins 2026](concepts/digital-twins-2026.md).

## [2026-12-14T14:49:32+01:00] update | Scan speed rising in time for trace + retrace
`dt_feedback.time_ramp_speeds` builds forward/backward speed maps for a joint scan with linearly rising speed; tour notebook 5e uses it. See [digital twins 2026](concepts/digital-twins-2026.md).
