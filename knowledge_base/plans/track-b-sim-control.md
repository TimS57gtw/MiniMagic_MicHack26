# Track B: simulator, control, viewer, agent layer

Status: Simulator loop done; the rest not started. Updated: 2026-12-15 (written by the planning session on PC Nick as
the starting brief). This page is the handoff of track B. The session that runs the track keeps the "State"
section current; other sessions do not edit this page.

## Start here
Read, in this order: [protocol](../protocol.md), [current task](../current-task.md),
[milestone plan](2026-12-15-milestone-plan.md) (rules and packages P0.1, B*, C1, M1, V1),
[ADR-0003](../decisions/0003-scan-copilot-scope-and-working-mode.md),
the overview's amendment 13 (what `afm_sim` does and its limits) in
[overview](2026-12-15-scan-copilot-overview.md), the critique sections "Simulator", "Control" and "Language-model
layer" in [critique](2026-12-15-overview-critique.md),
[novelty re-check](../concepts/novelty-claims-recheck.md) (speed papers), [gotchas](../gotchas.md).

## Scope
The one simulated world and everything that acts in it: sample classes, the feedback-loop simulator, the speed
planner (and later gain tuning), the log format with the viewer, and the MCP server with the demo.

## Owns
`copilot/contracts.py` and the end-to-end test (P0.1, drafted here, reviewed by track A before anyone builds on
it), `copilot/sim/` (with `afm_sim` moved in), `copilot/samples/`, `copilot/control/`, `copilot/log/`,
`copilot/viewer/`, `copilot/mcp/`. Does not edit the detector, tracker or official scoring code.

## Packages, in order
1. P0.1 shared interfaces as code plus the tiny end-to-end test: line record, tip description, tip-to-shape
   function, event and tracker records, log file format, simulator step. Move `scripts/afm_sim.py` and
   `scripts/villarrubia.py` into the package without changing their behaviour (self-checks must still pass).
2. B1 rough-silicon surface generator (tuned to the numbers on the
   [dataset page](../concepts/nanosurf-roughness-silicon-dataset.md)) and the microstructure class, both through
   `afm_sim`. Track Q needs the silicon generator first.
   B1w WaveMode-like feedback option in the simulator (small, about 1-2 h), tuned to the Nanosurf data; done when
   the default mode is unchanged and a simulated silicon scan matches the measured error spectrum and noise level.
3. B2 log writer and viewer, first version.
4. C1 speed planner with fixed gains; M1 MCP server and demo; V1 viewer second version; B4 further sample classes.
Done checks and times are in the milestone plan.

## Facts that save time
- `afm_sim`: one serial numba loop in nm and seconds, about 1.4 s per 1024 x 1024 scan; height and error channels
  for trace and retrace; default noise levels are not calibrated; at the defaults Auburn beads at 1 Hz never lose
  contact, unlike official Auburn's fixed parachute.
- Per-pixel speed planned from the previous line is published (Nguyen 2025, rule-based, no learning). Ours plans
  from the previous line's error signal with a fixed line time; their rule and the best constant speed are the
  baselines.
- The control goal comes from track Q's metric plus the feedback error signal, not from trace/retrace agreement.
- MCP: log file plus command file, four tools; `mcp` and `anthropic` are not in the env yet; pin `mcp<2`.
- WaveMode-like option (package B1w, accepted by the user 2026-12-15): the Nanosurf data was recorded in WaveMode,
  `afm_sim` models a contact-mode loop. Plan: an optional mode in which the feedback updates once per cycle (10 kHz
  in the data) on the peak deflection of that cycle; the default mode stays unchanged and bit-identical. Tune it so
  that the simulated error-channel spectrum (measured: band-limited, peak at 150-300 Hz) and the trace/retrace
  noise match the [dataset page](../concepts/nanosurf-roughness-silicon-dataset.md). Read Nanosurf's WaveMode
  documentation first: the description of the mode here comes from general knowledge and is Not verified. What it
  cannot give: proof of the response to changed gains or speed (the data has no such series).

## State
P0.2 done (`scripts/afm_sim.py`, self-check passes on PC Nick). Next: P0.1.
