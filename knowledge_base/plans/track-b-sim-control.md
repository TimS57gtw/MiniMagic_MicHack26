# Track B: simulator, control, viewer, agent layer

Status: all packages done except B4; tonight's repeat run is prepared. Updated: 2026-12-15 23:15 (written by the planning session on PC Nick as
the starting brief; "Interfaces" and "State" by the track session). This page is the handoff of track B. The session that runs the track keeps the "State"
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
- MCP: log file plus command file, four tools; `mcp` is pinned to 1.30.0 in `environment.yml`.
- WaveMode-like option (package B1w, accepted by the user 2026-12-15): the Nanosurf data was recorded in WaveMode,
  `afm_sim` models a contact-mode loop. Plan: an optional mode in which the feedback updates once per cycle (10 kHz
  in the data) on the peak deflection of that cycle; the default mode stays unchanged and bit-identical. Tune it so
  that the simulated error-channel spectrum (measured: band-limited, peak at 150-300 Hz) and the trace/retrace
  noise match the [dataset page](../concepts/nanosurf-roughness-silicon-dataset.md). Read Nanosurf's WaveMode
  documentation first: the description of the mode here comes from general knowledge and is Not verified. What it
  cannot give: proof of the response to changed gains or speed (the data has no such series).

- WaveMode, from a research subagent's web reading (2026-12-15; its quotes were not re-read by the track session):
  Nanosurf describes the feedback as "amplitude reduction" / "amplitude truncation" of a sinusoidal off-resonance
  oscillation held at a setpoint, with no background subtraction (nanosurf.com/en/wave; Nanosurf poster BPS 2023;
  Gunstheimer et al., arXiv 2506.16226: 1 kHz-1 MHz, 10-100 nm amplitude). Not a baseline-subtracted peak force.
  Generic off-resonance tapping loops sample the maximum once per cycle, then integrator, zero-order hold and half a
  period of delay (Kangül et al., Beilstein J. Nanotechnol. 15, 134, 2024); whether WaveMode does exactly this is
  Not found. Not found either: the meaning of the mV values (amplitude 30-94 mV, setpoint 4-7.6 mV; guess: free
  wave amplitude and truncation, about 10 %), the unit of I = 21000, a datasheet for WM0.3PTD (guess from sibling
  probes: about 0.3 N/m). Suggested model for B1w: per 10 kHz cycle, truncation = clip(h - (z - A), 0, 2A) at the
  wave's lowest point; error = truncation - setpoint; integrator only; hold; half-cycle delay.

## Interfaces (contract version 1, 2026-12-15)
- `copilot/contracts.py`: `TipParams` / `Lobe` (main apex plus lobes; `from_auburn` is exact), `render_tip`,
  `tip_half_width_px`, `ScanHeader` (+ `.official(scan_info)`), `Action`, `LineRecord` (+ `.official(...)`),
  `TipEvent`, `TrackerRecord`, `QualityRecord`, `Command`, `Message`, `ScanEnd`, protocols `World` and `Estimator`,
  log format (strict JSON Lines, base64 arrays, `dumps` / `loads`). Reviewed by track A 2026-12-15 ("ok to build
  on"); its two requests are in (probability validation as in the official harness; official header; optional
  `finalize()` documented). Later changes: note the version in the file and go through a merge session.
- `copilot/sim/dilate.py` (`dilate_tips`: surface and one tip per line to the contact image), `copilot/sim/world.py`
  (`SimWorld`, the `World` on `afm_sim`), `copilot/samples/scan.py` (`scan_sample`, `sample_world`: every sample
  class returns the same dict with truth), `copilot/log/` (`LogWriter`, `LogFollower`, `read_log`),
  `copilot/viewer/scan_view.py` (`ScanView`: display-free state of a scan rebuilt from its log).
- Shared end-to-end test: `conda run -n microhack python -m copilot.e2e` from the repo root.
- `copilot/tip/` belongs to track A (Villarrubia moved there); track B adds nothing to it.

## State
Updated 2026-12-15 23:15 (session Nick-B-Sim, PC Nick; successor: Nick-B-Sim_Continue).

### Handoff: what to do next
1. **Tonight, when Hack_Supervisor sends track A's winner** (model, alarm level, sha256; expected 01:00-03:30). Nothing to
   do if the verdict is "keep the stored one". On PC Nick, from the repo root, PowerShell:
   - Check that no heavy job runs: no `false_alarms` process; track Q's `copilot.quality.repeat_bench` ended or agreed
     with Nick-Q-Quality (two sessions may carry that name: take the one on this machine).
   - `git fetch origin tag night-model-v2`, then `git checkout night-model-v2 -- copilot/detect/model_v2.npz`.
   - `Get-FileHash copilot/detect/model_v2.npz -Algorithm SHA256` must equal the sha256 received. If not: stop, report.
   - `conda run -n microhack python -m copilot.control.false_alarms_repeat --model copilot/detect/model_v2.npz --tau <alarm level> --out <external data folder>/c1b_retrained --detach`
     (needs `AUBURN_ROOT`; own process, 1000 scans, 8 workers, limit 4 h, about 1 h 45 min). It prints "running".
   - Do not commit `model_v2.npz`: the checkout stages it, so run `git restore --staged copilot/detect/model_v2.npz`. It
     arrives with the normal sync in the morning. A model from the second retraining needs new detector code: day job.
   - The same command continues a stopped run. Progress `run.log`, errors `stderr.txt`, result `table.txt` in that folder.
2. **Frozen on PC Nick while a run is active** (a restart would recompute everything): `copilot/control/speed.py`,
   `copilot/control/false_alarms.py`, `copilot/sim/afm_sim.py`, `copilot/sim/world.py`, `copilot/detect/tip_event.py`,
   `copilot/detect/estimator.py`, `copilot/detect/model_v1.npz`, `copilot/features/lines.py`. Track Q's job also needs
   `copilot/sim/`, `copilot/samples/` and `copilot/contracts.py` unchanged.
3. **Judge the repeat** against `results/track_b/c1b_false_alarms_stored_model.txt` (same scans). Rule agreed by the users:
   false alarms on our simulator clearly lower (now 26 %, target under 10 %), no more misses than the stored model
   beyond chance, delay not worse. Report to Hack_Supervisor.
4. **Wednesday** (order from the users: tip alarm, quality score, numbers with ranges and figures, demo recording in the
   evening): the mid-line tip break, lowest priority: an optional second contact row for the backward pass in
   `afm_sim.scan_line`, passed through `SimWorld` and `sample_world`, default bit-identical. B4 is the first thing cut.

### Done
- P0.1 done on PC Nick: contracts v1, move of `afm_sim` and `villarrubia` (self-checks rerun after the move, both
  print "all checks passed", `afm_sim` including the Auburn part), end-to-end test passes; `render_tip` as float32
  is bit-identical to Auburn `tip_kernel` on 74 sampled tip states.
- B1 done, self-checks rerun by the track session: `python -m copilot.samples.silicon` and
  `python -m copilot.samples.microstructure` (through `conda run -n microhack`, as everywhere).
  - `silicon_surface(shape, pixel_size_nm, seed, sq_nm=0.2, corr_nm=7.0)`, `silicon_scan(seed)` with presets
    `SILICON_TIP/LOOP/NOISE`, `scan_statistics` (the dataset page's definitions). Three seeds land inside all 8 gated
    ranges of the Nanosurf data (Sq 0.183 nm, trace/retrace correlation 0.876, difference 91 pm, adjacent lines
    141-142 pm). The data's 6-8 nm correlation length is the fast-axis value after the loop's low-pass; the slow
    axis shows about 4 nm, so `silicon_scan` uses a true surface of 0.24 nm and 3.7 nm. Not reproduced: single line
    jumps (the simulator has none) and the error rms (0.147 nm against 0.17-0.23 nm; contact mode, not WaveMode).
  - `microstructure_surface / _params / _scan`, `edge_mask`; kinds lines, trenches, vias, steps, pillars, mixed. At
    10 Hz the mean error is 2 to 8 times larger on the edge mask than off it, which is what the speed planner uses.
- B2 first version done: `python -m copilot.viewer <log> [--out x.png|x.gif] [--follow]`, `--demo`, `--selfcheck`.
  The demo log uses an oracle estimator (it reads the truth), so its figure is a layout demo, not a result.
- P0.1's done-check holds on all three PCs (reported by Hack_Supervisor, 2026-12-15 evening).
- B1w done: `LoopParams(mode="wave", wave_hz, wave_amp_nm, wave_scale)` in `afm_sim`, presets and
  `silicon_wave_scan` in `copilot/samples/silicon_wave.py` (self-check `python -m copilot.samples.silicon_wave`).
  Default mode bit-identical to the version before (track session's own comparison: 40 varied runs, 560 arrays).
  - Error channel in wave mode: deflection at the wave's lowest point minus setpoint, nm, held per cycle;
    height + error / wave_scale = contact height plus noise.
  - Inside the real range (3 seeds): the 8 height statistics, error rms 0.178 nm, spectrum peak 174-219 Hz and the
    half-power band. Not matched: trace/retrace error correlation -0.64 (data -0.69 to -0.82), track Q's g 0.71
    (data 0.42-0.64; true value in the model 1), error density up to 8 % low at 200-600 Hz and 15 % high above
    800 Hz. `SILICON_WAVE_LOOP_SCALED` (1.9) is an empirical fit without a known cause: not an explanation.
  - Subagent findings, not rechecked: the 0.37 nm/mV error scale holds only for Albert (others about 0.29, 0.20,
    0.18), so setpoints are 1.36-1.56 nm and amplitudes 11-17 nm; Ki from the spectra 656-1374 1/s.
- M1 built, self-check rerun by the track session: `python -m copilot.mcp.demo --selfcheck` (scan runner, MCP server
  with four tools, scripted client, both goal scenarios). Start and registration: `copilot/mcp/README.md`.
  `mcp==1.30.0` is in `environment.yml`. Not real yet: tip, event and tip score come from an oracle, the client is
  scripted, and no run with Claude Code as the agent has been done (done later, see below).
- `LogFollower` now skips a broken log line and keeps it in `bad_lines`.
- PC Nick's env holds everything in `environment.yml` (2026-12-15 19:50): PyTorch 2.15.0 `cuda134_mkl` from conda-forge,
  `scratches/torch_check.py` passes (numpy, numba and the GPU in one process); `mcp` 1.30.0 and scikit-learn 1.10.0 from
  pip. No `conda env update` was needed or run.
- C1 speed planner built: `copilot/control/speed.py` (rule in its docstring), bench `copilot/control/bench.py`, figure
  and table `results/track_b/c1_speed_vs_error.png/.csv`. Self-checks: `python -m copilot.control.speed`,
  `python -m copilot.control.bench --selfcheck`; full run `python -m copilot.control.bench` (22 min).
  - Result, time saved at the error of constant speed at 8 Hz, medians per class, simulation only. Subagent's run
    (8 test seeds): planner 52-64 % on the six microstructure classes, Nguyen-type rule with our tuned threshold
    37-54 %. Track session's rerun on 4 seeds nobody had used: planner 48-66 %, tuned Nguyen rule 25-54 %.
    Both at default gains and at near-limit gains. At the 16 Hz error the planner saves 31-46 % in the rerun.
  - No gain on rough silicon (-3 to -1 %). Single samples can gain nothing: in the rerun one of 4 lines and one of 4
    trenches samples gave -1 %.
  - Caveats: planner and simulator share similar loop physics; not tried on real data; the Nguyen rule is rebuilt
    from our notes with stated assumptions (as published, 3.5 nm, it saves little on these samples). The planner was
    redesigned after looking at earlier test seeds; the reported seeds were new.
  - No 100-seed night run: 8 seeds and the rerun agree, more seeds would not change the answer.
- M1b done: `--brain real` runs the MCP demo with track A's `TipTracker`, track Q's `quality_score` and `SpeedPlanner`
  (`copilot/mcp/real.py`; self-check `python -m copilot.mcp.demo --selfcheck-real`, rerun by the track session). The
  parts get only recorded lines and a reduced header; replaying the log alone reproduces their records.
  - Demo seed 0: break at line 200, event at 220, grade 0.39 at 283; goal "high quality": exchange, second scan 0.95;
    goal "overview": continue. The scene and seed were chosen because the chain works there; say so when shown.
  - Over seeds (tip 2 to 15 nm, abrupt fracture): event found in 22 of 24 (subagent) and 12 of 12 (track session, new
    seeds 100-111), median delay 59 and 63.5 lines, one false event in each set, none with a fresh tip (36 scans). Alarm
    from the tip grade: 8 of 24 and 8 of 12, together 16 of 36. Main reason: the kind is often called double tip or
    debris, and then track Q's tip grade is withheld. Kind right in 4 of 22 and 2 of 12. Track A informed.
  - Fixed line time in the demo, not target mode: in target mode track Q's raw-data check refused a score, and at 8 Hz
    the tracker marked good lines invalid (subagent's findings).
- `ScanView.tip` no longer returns the tip from before the last event.
- M1's done-check is met on the demo scene: Claude Code (Sonnet 5.5, headless) ran both scenarios with the real parts on
  seed 0, 2026-12-15. "High quality": exchanged the tip at the event's hold (line 221), second scan 0.95. "Overview":
  continued, final quality 0.40. It decided at the tip event, before a tip grade existed. The tool descriptions suggest
  the goal levels it chose, and a simple rule would decide the same. Records: PC Nick, outside the repo, folder
  `mcp_agent_runs` next to the other external data.
- Demo after track A's tracker change (4107cb6) and a later, averaged reading of the damage kind: seeds 300-323, event in
  24 of 24, alarm from the tip grade in 19 of 24, no false event. This replaces the numbers of the bullet above.
  Random damage on the same surfaces (24 scans each): fracture 10-30 nm, grade in 9; debris, grade wrongly given at some
  point in 2; **double tip: event in only 1 of 24**, so double tips go unnoticed in this scene.
- C1b done, C1's done-check complete: `copilot/control/false_alarms.py`, stored model, alarm level 0.886. Night run of
  1000 scans (500 clean, 500 damaged) finished 2026-12-15 23:12; table: `results/track_b/c1b_false_alarms_stored_model.txt`.
  Evaluated again by the track session from the raw rows; the first 192 scans repeat the earlier run exactly.

  | Arm | False alarms on 500 clean scans [95 %] | Missed / premature of 500 damaged | Median delay |
  |---|---|---|---|
  | official output | 29 = 5.8 % [4.1, 8.2] | 61 / 8 | 21 |
  | our loop, constant speed | 130 = 26.0 % [22.3, 30.0] | 65 / 44 | 31 |
  | planner, fixed line time | 171 = 34.2 % [30.2, 38.5] | 46 / 60 | 29 |
  | planner, target mode (about 5x faster) | 139 = 27.8 % [24.1, 31.9] | 82 / 52 | 28 |

  - **The planner with fixed line time adds false alarms**: +8.2 points [+4.7, +11.6] against constant speed; the 404 clean
    scans not in the first run alone give +8.2 [+4.3, +12.0]; with the official confounders added +5.6 [+2.5, +8.7].
    This replaces the earlier "no clear increase" from 96 scans.
  - Target mode: no increase shown, +1.8 [-1.1, +4.7], but fewer events found in time (10 gained, 35 lost); with the
    confounders that loss is not there (16 gained, 15 lost).
  - The larger finding stands: the stored detector alarms far more often on our loop than on the official output. Lower
    noise is part of it (with confounders 11.0 %), 5 nm/px most of the rest. Official numbers are unaffected.
  - Do not freeze the plan from early on: it raised the false alarms (49 of 96, subagent's run).
  - `false_alarms_repeat.py`: the same test with another model; self-check passed, a 2-scan detached run worked. Seeds
    7,000,000-7,099,999 and `damage_kinds.py` 400-423 must stay out of training and tuning.
- V1 done: `python -m copilot.viewer --session <folder> [--agent agent.jsonl] [--out x.mp4] [--stills <folder>] [--follow]`
  plays a whole session (tip exchange, hold, decision, before/after). Videos and stills of the Claude Code runs:
  PC Nick, external data folder, `viewer_v1`: use `high_quality_2.mp4` and `overview_3.mp4` (`overview_2` shows a fixed
  fault). To record again: `mcp_agent_runs/agent_run.ps1 -Tag <new name> -Goal "My goal: ..."`, then the viewer command. Stills looked at by the track session. Every screen says "simulated";
  tip and quality are marked as estimates. The live window was tested offscreen only.
- Demo fix after looking at the video: repeating the last speed profile after a tip event smeared edges that had moved
  (height error 0.37-0.72 nm on those lines). The demo now holds a constant speed there (0.26-0.29 nm; 3 seeds).
- Open for track B: B4 (biomolecule, many small molecules).
- Demo: when the tip grade is withheld after damage there is no overall quality number (before, it jumped to 0.93 with a
  broken tip). Current numbers: alarm from the tip grade in 17 of 24 (seeds 300-323); other damage, 24 scans each (400-423):
  fracture grade in 10, debris wrongly graded in 1, double tip noticed in 1.
- The tip grade after real damage is often too good (track Q); `get_status` says so. On the demo seed it is not (0.39
  shown, 0.42 with the true tip).
