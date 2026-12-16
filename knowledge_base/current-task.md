# Current task

Updated: 2026-12-15T23:15:00+01:00

**Night of 2026-12-16 (supervisor session `Hack_Supervisor`, PC Tim):** running state and decisions are in the
[night log](plans/2026-12-16-night-log.md); plan in the [night plan](plans/2026-12-15-night-plan.md). State 01:47:
retrained alarm not adopted (stored alarm stays), candidate under tag `night-model-v2`; track B's loop test runs on
PC Nick until about 04:45 (no pulls there before it ends). Morning briefing replaces this block.

## Objective and status
Hackathon project "scan co-pilot" (3.10 with 1.12 fused in). Status: In progress, milestone 0 of the
[milestone plan](plans/2026-12-15-milestone-plan.md). Scope accepted
([ADR-0003](decisions/0003-scan-copilot-scope-and-working-mode.md)); milestone plan approved by the user 2026-12-15
about 14:15; shared interfaces, simulator, samples, viewer, speed planner and agent demo exist (track B).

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

- PC 2, 2026-12-15 about 14:00-14:25: user decided on the critique (overview section "Amendments after the
  critique"). `scripts/afm_sim.py` written by a subagent: one numba feedback loop with saturation, carried state,
  global clock, noise at the right entry points, per-pixel speed, height and error channels for trace and retrace;
  self-check rerun by the coordinating session ("all checks passed", 9 s); official Auburn output still
  bit-identical. `scripts/villarrubia.py` and `scripts/auburn_pid.py` self-checks pass on PC 2. Novelty claims and
  silicon numbers re-checked against primary sources: [re-check](concepts/novelty-claims-recheck.md). Blind-test CSV
  columns confirmed from `code/evaluation/blind_submit.py` (no tip or surface columns).
- PC Tim, 2026-12-15 afternoon, track A: P0.4, P0.5, A1, A3 done; A2 tip-event detector runs through the official
  harness with the replay audit passed. Official val: 13 of 40 damaged scans missed, latency median 63 lines,
  macro-F1 0.642 (baseline 38, 358, 0.10), committed and pushed. Next for track A, agreed by the user: a graded
  information weight in place of the structure gate, then the alarm level. State and numbers:
  [track A](plans/track-a-tip.md); handoff: [session](sessions/2026-12-15-180221-pc-tim-track-a-handoff-before-clear.md).
- PC 3, 2026-12-15 afternoon, track T: PC set up, PyTorch 2.15.0 (conda-forge CUDA build) verified and in
  `environment.yml` (P0.3). T1: `copilot/learned/` built, 129,600 training windows, overnight run `t1_run1` started
  17:37 (ends about 01:00). T2 part 1: repeatable CPU inference; network as official detector passed the replay
  audit; val with an early snapshot: 26 of 40 missed, macro-F1 0.339. State: [track T](plans/track-t-transformer.md);
  handoff: [session](sessions/2026-12-15-184016-pc3-track-t-setup-t1-t2.md). Evening: fair evaluation on
  visible changes (network 6.9 nm vs nominal 10.2), dense tip model better at equal training, second overnight run
  `t2_dense1`; [session](sessions/2026-12-15-214500-pc3-track-t-fair-eval-dense.md).
- PC Tim, 2026-12-15 evening, track A: graded information weight probed, not built; three more probes (irreversible
  damage, object following, next-line surprise). Only the next-line "vanish" signal pays, as a separate
  catastrophic-event detector; removing the gate is a plain gain. Proposal awaits the user:
  [session](sessions/2026-12-15-183645-pc-tim-track-a-probes-handoff.md).
- PC Nick, 2026-12-15, track B: P0.1, B1, B1w, B2, C1, M1, V1 done. Speed planner: about half the scan time at equal error
  on structured samples, none saved on rough silicon (simulation). Stored detector on our loop: 26 % false alarms (official
  output 5.8 %), 34 % with the planner at fixed line time. Claude Code ran the demo.
  [Track B](plans/track-b-sim-control.md); handoff: [session](sessions/2026-12-15-231500-pc-nick-track-b-handover.md).

## Active plan and relevant knowledge
**[Milestone plan](plans/2026-12-15-milestone-plan.md)** (working document),
[scan co-pilot overview](plans/2026-12-15-scan-copilot-overview.md) (scope reference),
[project setup plan](plans/2026-12-11-project-setup.md), [project overview](project-overview.md),
[Auburn tip emulator](concepts/auburn-tip-emulator.md),
[gotchas](gotchas.md), [patterns](patterns.md).

## Open questions and blockers
- Work is organised in tracks with one orchestrating session each, named after the track; people move between
  tracks; both look after PC 3 (user, 2026-12-15). Track pages: [A](plans/track-a-tip.md),
  [B](plans/track-b-sim-control.md), [Q](plans/track-q-quality.md), [T](plans/track-t-transformer.md).
- Machine names since 2026-12-15: PC Tim (was "PC 1"), PC Nick (was "PC 2"), PC 3. Entries
  above this date keep the old numbers. Suggested homes: track A on PC Tim, tracks B and Q on PC Nick, track T on
  PC 3; session names like `Tim-A-Tip`, `Nick-B-Sim`, `Nick-Q-Quality`, `PC3-T-Transformer`.
- Accepted by the user 2026-12-15: a small WaveMode-like feedback option in the simulator (track B, package B1w).
- Nanosurf 1.12 data arrived 2026-12-15: 40 `.nhf` files, 861 MB, on PC 2 outside the repo (path in PC 2's
  `CLAUDE.local.md`). An Opus subagent on PC 2 is exploring it; a research subagent is checking why FRC was found
  problematic on AFM, alternatives, and how the 2025 speed paper varies the speed. Both reported and are filed:
  [dataset](concepts/nanosurf-roughness-silicon-dataset.md), [re-check, follow-up](concepts/novelty-claims-recheck.md).
- Blind-test package: the challenge text has no download link; ask the organiser.
- A shared network drive is available for models, overnight results and data copies (user, 2026-12-15).
- PyTorch: the conda-forge CUDA build is verified on PC 3 and listed in `environment.yml` (2026-12-15); on PC Nick
  it is installed and `scratches/torch_check.py` passes; PC Tim: see [gotchas](gotchas.md).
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
1. Track B (PC Nick): tonight the repeat of the false-alarm test with track A's retrained model, steps under "Handoff" on
   [track B](plans/track-b-sim-control.md); Wednesday the mid-line tip break (lowest priority), B4 only if time is left.
2. Track Q: report card of the 40 real files done; next the night job's result and the write-up text, see the handoff on
   [track Q](plans/track-q-quality.md). Night of 2026-12-15: [night plan](plans/2026-12-15-night-plan.md).
3. Track T (PC 3): read `t1_run1` and `t2_dense1`, fair evaluation of both, official val score with the better
   one ([track T](plans/track-t-transformer.md), "Open").
4. Person: question to the organiser for the blind-test package (P0.6).

## Working state
- Repository / branch: `main`, pushed to `origin`; see `git log` for HEAD.
- Uncommitted work: none expected. PC 2 pushed 2026-12-15 about 14:30: `scripts/afm_sim.py`, the milestone plan, ADR-0003, the
  re-check and dataset pages, overview amendments, index and handoff updates. Check `git status`.
- `environment.yml` lists PyTorch since 2026-12-15 (installed on PC 3 and PC Nick).
- Tests: self-checks (`__main__`) in `scripts/dt_feedback.py`, `scripts/auburn_fast.py`, `scripts/afm_loop.py`, `scripts/auburn_pid.py`, `scripts/villarrubia.py`;
  first two pass on both PCs, last three on PC 1 only (2026-12-15).
- Running processes: PC 3, `t1_run1` (until about 02:40) and `t2_dense1` (until about 05:40), detached.
- Per-PC paths (interpreter, DTMicroscope clone, Auburn emulator): untracked `CLAUDE.local.md`.

## Latest checkpoint
[sessions/2026-12-15-214500-pc3-track-t-fair-eval-dense.md](sessions/2026-12-15-214500-pc3-track-t-fair-eval-dense.md)
(track T, PC 3); track A's latest: [sessions/2026-12-15-183645-pc-tim-track-a-probes-handoff.md](sessions/2026-12-15-183645-pc-tim-track-a-probes-handoff.md);
track Q's latest: [sessions/2026-12-15-224724-pc-nick-track-q-handover.md](sessions/2026-12-15-224724-pc-nick-track-q-handover.md);
track B's latest: [sessions/2026-12-15-231500-pc-nick-track-b-handover.md](sessions/2026-12-15-231500-pc-nick-track-b-handover.md)
