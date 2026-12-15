# Track A: tip estimation and official 3.10 scoring

Status: Not started. Updated: 2026-12-15 (written by the planning session on PC Nick as the starting brief).
This page is the handoff of track A. The session that runs the track keeps the "State" section current; other
sessions do not edit this page.

## Start here
Read, in this order: [protocol](../protocol.md), [current task](../current-task.md),
[milestone plan](2026-12-15-milestone-plan.md) (rules and packages A*, P0.4, P0.5),
[ADR-0003](../decisions/0003-scan-copilot-scope-and-working-mode.md),
[Auburn tip emulator](../concepts/auburn-tip-emulator.md) (especially "Spec facts"),
the critique sections "Fit to official 3.10 scoring" and "Tip estimation" in
[critique](2026-12-15-overview-critique.md), [gotchas](../gotchas.md).

## Scope
The guaranteed system for challenge 3.10: per-line measurements, a tip-event detector outside any model,
Villarrubia per segment, the tracker, and the official numbers with the replay audit. Two signals exist in the
project; this track owns the first one, "tip event" (the tip changed).

## Owns
`copilot/features/`, `copilot/detect/`, `copilot/tracker/`, `copilot/official/` (scoring wrapper, detector class,
seed lists), and the Villarrubia module once P0.1 has moved it into the package. Does not edit the simulator,
the viewer, the quality score or the shared interfaces file (changes to interfaces go through a merge session).

## Packages, in order
1. P0.4 scoring wrapper with the replay audit; baseline reproduced (38 of 40 missed, median 358 lines, macro-F1
   0.10). Does not depend on the shared interfaces: start at once.
2. P0.5 seed lists for training, tuning and clean-scan calibration, away from the official validation seeds and
   from afMLevel data.
3. A1 per-line measurements in numba. A2 tip-event detector through the official harness. A3 scan generation.
4. A4 tracker (segments, before and after tips, redo, three stripe states). A5 per-class analysis.
Done checks and times are in the milestone plan.

## Facts that save time
- The scored interface is `step(y, row_trace, row_retrace) -> (p_deg, class_probs)`; a miss or a premature trigger
  costs `n_lines - onset`; the class is read on the last line; onsets lie in lines 103-921.
- The blind-test run never calls `finalize()` and its CSV has no tip or surface columns, so reconstruction counts
  on val only. The blind-test package ships no simulator or metrics code: the detector must not import them.
- Villarrubia's running estimate only gets sharper: restart it after each event. Its threshold must be about six
  times the noise sigma.
- Official runs: deterministic, no state carried between scans. The free mode may carry tracker state.
- The transformer (track T) is built in parallel and may later become one more measurement for the detector.

## State
Nothing started. Next: P0.4.
