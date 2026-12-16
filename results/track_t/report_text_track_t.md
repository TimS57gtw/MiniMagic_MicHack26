# Track T for the report: tip shape from a network (draft 2026-12-16, for Thursday 08:00)

Status: draft by track T. All numbers are simulation (the organisers' simulator on our own seed lists, or the official val set
where stated). The double-tip paragraph gets the overnight result (t9) on Thursday morning.

## Half page

**Tip shape from the scan alone.** A small transformer (`copilot/learned/`, 36 MB, CPU) reads the last 128 lines of trace and retrace
and draws the tip as a height map. It runs live in the viewer (a new map every 16 lines) and after the scan in the official
reconstruction. Where the tip change is visible, the tip-shape error (rms height difference down to the sample's relief, apexes
aligned) falls from 12 to 14 nm for the nominal tip to 1.1 to 1.8 nm for blunting, fracture and debris. Removing the network's tip
from the image brings the image error from 0.99 / 1.41 / 2.08 nm to 0.71 / 0.69 / 0.99 nm (true tip removed: 0.60 / 0.56 / 0.77 nm).
Source: `results/track_t/t3_tip_removed.json`, 182 to 195 scans per kind, medians.

**Official reconstruction (track A's table, with the final alarm model_v3).** In the official val run the network fills the radius
and the repaired image after the alarm; the constant 18 nm tip and Villarrubia's blind estimate are shown beside it. Radius RMSE
7.83 nm (constant 9.65, Villarrubia 9.96); on 240 fresh scans 7.79 (10.27, 11.99). Tip-shape error median 1.71 nm (6.95, 6.38).
Limit: on sparse scenes the network's tip shape is 1.4 nm worse than Villarrubia's. Numbers: track A; CPU time 2.4 to 3.8 s per
damaged scan.

**Double tips: an open problem, partly solved.** Trained on all simulated double tips, the network did not learn them (tip error
equal to the nominal tip). Two reasons were found. First, the training loss ignored the part of the tip below the sample's relief,
where the second apex starts. Second, with the organisers' maximum rule a separate copy of an object exists only when the shift is
larger than the object. Most simulated double tips (beads, bacteria, pores, gratings) only make objects bulge or edges double; in 4
of the organisers' 30 double-tip training scans the image is practically unchanged. Asked for the shift of the second apex on all
visible double tips, the network placed it within 5 nm in 7 to 12 % of unseen windows (t4 to t6; always guessing the most common
position gives 10 %). Trained and tested only where a separate copy exists (thin fibres, rings, spikes; checked against the same scan
simulated without the second apex), it placed it in 43 % of 1,081 real unseen windows (95 % range over 279 scans: 37 to 48 %),
mirrored in 3 %, and learned the height difference (0.38 nm error). It works at 5 nm pixels (81 %), not yet at 1 nm (6 %; binning
the image does not fix it). It has no "no double tip" answer yet: on unchanged and other damaged tips it would still propose a shift
(t8). [Overnight run t9 with that answer: result Thursday 07:00.] For the demo the classical finder is used (24 of 24 demo runs).

## Limits to state
- Simulation only; no real instrument data.
- The network's own error estimate ranks maps but is 4 to 5 times too small as a number.
- The live tip error rises after about line 330 of the demo scan (the window no longer holds lines from before the change).
- The double-tip test windows were chosen with the truth; in use nobody knows which windows hold a separate copy.

## Track T files for the public repo (proposal; nothing is published until the users say so)
Code and model (needed by the official reconstruction and the viewer):
- `copilot/learned/__init__.py`, `data.py`, `tipnet.py`, `train.py`, `infer.py`, `detector.py`, `tip_map.py`, `radius.py`
- `copilot/learned/models/t3_doubletip.pt` (36 MB, weights only)
Evidence behind the numbers above:
- `results/track_t/t2_fair_eval.py`, `t2_fair_eval_t3_doubletip.json`, `t2_radius_rmse.py`, `.json`
- `results/track_t/t3_tip_removed.py`, `t3_tip_removed_figure.py`, `t3_tip_removed.json`, `.png`, `t3_block_radius.py`, `.json`
- `results/track_t/t4_demo_scene.py`, `t4_hold_check.py`, `.json`
- double tips: `scratches/t4_position_head.py`, `t5_sign_check.py`, `t5_synth_double.py`, `t6_ac_double.py`, `t7_twin_check.py`,
  `t7_separable.py`, `t7_by_scan.py`, `t8_binned.py`, `t8_presence.py`, `t9_overnight.py` with `results/track_t/t5_*.json`, `t7_*.json`,
  `t8_*.json` (and `t9_overnight.json` after the run). These scratch scripts would move to `results/track_t/` before publishing.
- `scratches/t6_cpu_time.py`, `t6_speed_table.py` (CPU time, scan-speed table)
Not to publish: training logs and windows in `<data>/` (regenerable), the t1/t2 night models, `t2_fair_eval_sanity*`.
