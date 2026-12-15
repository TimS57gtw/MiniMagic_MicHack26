# Current task

Updated: 2026-12-15T13:13:55+01:00

## Objective and status
Hackathon project "scan co-pilot" (3.10 with 1.12 fused in). Status: Planning (setup done on both PCs; project idea
worked out in a grilling session 2026-12-15; overview written, awaiting the user's final confirmation; milestone plan
and implementation not started).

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
  ([notes](concepts/auburn-tip-emulator.md)); decision guide 3.10 + 1.12 written (now superseded).
- PC 2, 2026-12-15, grilling session: every scope decision accepted by the user question by question
  ([overview](plans/2026-12-15-scan-copilot-overview.md)); Auburn spec read in full; open data and BTR code
  surveyed ([page](concepts/open-spm-data-and-btr-code.md), second-hand).
- PC 1, 2026-12-15 about 13:05: simulator v2 started, `scripts/dt_feedback.py` kept unchanged as v1 test bench and
  backup. `scripts/afm_loop.py`: noise environment (white sensor, 1/f, vibration) added before the controller, PI
  or PID with derivative filter and anti-windup; matches v1 piezo PI to 1 pm with noise off. `scripts/auburn_pid.py`:
  PI hook on Auburn `twin._parachute` behind a flag; flag off is bit-identical. Both self-checks pass (PC 1). Known
  issues per the [critique](plans/2026-12-15-overview-critique.md) (Simulator): pure-Python speed, no saturation or
  contact loss, auburn_pid update is incremental (type-2), per-line noise timing. Research filed:
  [quality score and noise](concepts/quality-score-noise-research.md); 9-critic review of the overview filed:
  [critique](plans/2026-12-15-overview-critique.md). Prior work per topic: [prior work](concepts/prior-work.md).

## Active plan and relevant knowledge
**[Scan co-pilot overview](plans/2026-12-15-scan-copilot-overview.md)** (active),
[project setup plan](plans/2026-12-11-project-setup.md), [project overview](project-overview.md),
[Auburn tip emulator](concepts/auburn-tip-emulator.md),
[gotchas](gotchas.md), [patterns](patterns.md).

## Open questions and blockers
- Topic decided 2026-12-15: 3.10 main, 1.12 side ([ADR-0002](decisions/0002-topic-3-10-main-1-12-side.md)). The
  grilling session then fused 1.12 into the main project as its quality score; record this as a new ADR once the
  user confirms the overview.
- **PyTorch on PC 2 is unverified:** the pip wheel collides with the env's OpenMP and was removed; the user then ran
  the conda-forge install themselves. Not tested with numpy, not in `environment.yml` ([gotchas](gotchas.md)).
- Open in the overview: who takes which half of the work; real data (Nanosurf images first, then own silicon
  scans; flat silicon only shows the noise part); blind-test zip not downloaded.
- Naio hardware and new measurements: optional, only for a clear benefit (user, 2026-12-15).
- University cluster: not used, down for maintenance ([notes](concepts/university-cluster.md)).
- Open-submission rule: decided 2026-12-14, separate public repo generated from an allowlist
  ([ADR-0001](decisions/0001-public-repo-generated-from-allowlist.md), [git-publish](workflows/git-publish.md)).
  Nothing is on the allowlist yet.
- Auburn 3.10 emulator explored 2026-12-14 (PC 1): runs in `microhack`, ground truth recoverable, numba speed-ups
  (`scripts/auburn_fast.py`), tour `scratches/Auburn_Tour.ipynb`; baseline misses 38/40 ([notes](concepts/auburn-tip-emulator.md)).
  Runs on PC 2 since 2026-12-15 (emulator found through `AUBURN_ROOT`, see [patterns](patterns.md)).

## Next concrete action
1. User confirms or corrects the [overview](plans/2026-12-15-scan-copilot-overview.md), deciding which [critique](plans/2026-12-15-overview-critique.md) findings to adopt.
2. Write the detailed milestone plan from it: milestones of 2-4 h, two people in parallel, a merge session after
   each; record the confirmed scope as an ADR.
3. PC 2: verify PyTorch as described in [gotchas](gotchas.md), then add it to `environment.yml` and install on PC 1.

## Working state
- Repository / branch: `main`, pushed to `origin`; see `git log` for HEAD.
- Uncommitted work: none expected; PC 1 simulator v2, research and critique pushed 2026-12-15 about 13:10
  (PC 1). Check `git status`.
- `environment.yml` does not list PyTorch; PC 2's env may already contain it (see above), PC 1's does not.
- Tests: self-checks (`__main__`) in `scripts/dt_feedback.py`, `scripts/auburn_fast.py`, `scripts/afm_loop.py`, `scripts/auburn_pid.py`, `scripts/villarrubia.py`;
  first two pass on both PCs, last three on PC 1 only (2026-12-15).
- Running processes: none.
- Per-PC paths (interpreter, DTMicroscope clone, Auburn emulator): untracked `CLAUDE.local.md`.

## Latest checkpoint
[sessions/2026-12-15-131600-pc1-sim-research-critique-handoff.md](sessions/2026-12-15-131600-pc1-sim-research-critique-handoff.md)
