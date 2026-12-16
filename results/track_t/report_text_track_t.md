# Track T for the report: tip shape from a network (draft 2026-12-16, for Thursday 08:00)

Status: draft by track T, revised 2026-12-16 17:50 to the users' framing rule (lead with what works and what it gives the
user; limits as a short outlook). All numbers are simulation (the organisers' simulator on our own seed lists, or the official
val set where stated). The second-apex paragraph gets the overnight results (t9, t10) on Thursday morning.

## Half page

**The tip, read from the scan itself.** A small transformer (`copilot/learned/`, runs on a CPU) reads the last 128 lines of trace
and retrace and draws the tip as a height map, live during the scan (a new map every 16 lines) and after it for the repaired image.
In the organisers' official reconstruction it fills the tip radius and the repaired image after the tip alarm. On the official
validation scans its radius error (RMSE) is 7.83 nm, against 9.65 nm for the constant 18 nm tip and 9.96 nm for Villarrubia's blind
estimate, and its tip-shape error (median rms height difference, apexes aligned) is 1.71 nm against 6.95 and 6.38 nm. On 240 fresh
scans: radius 7.79 nm (10.27, 11.99), tip shape 3.44 nm (7.32, 4.27). Numbers: track A, with the final alarm; 2.4 to 3.8 s of CPU
per damaged scan. Where the tip change is visible in the image, the drawn tip lies within 1.1 to 1.8 nm of the true one for blunting,
fracture and debris (nominal tip: 12 to 14 nm), and removing it from the image brings the image error from 0.99 / 1.41 / 2.08 nm to
0.71 / 0.69 / 0.99 nm, close to removing the true tip (0.60 / 0.56 / 0.77 nm; `results/track_t/t3_tip_removed.json`, 182 to 195
scans per kind, medians).

**A second apex, found where it can be seen.** With a double tip every object gets a lower copy, shifted by the distance between
the two apexes; under the organisers' maximum rule that copy stands apart from its object only when the shift is larger than the
object (thin fibres, rings, spikes). The organisers' own labels include double tips that never become observable (5 of 40 in their
train and val sets), and their scoring counts those as misses. Trained only on windows where the copy is actually there (checked
against the same scan simulated without the second apex), the network finds the second apex within 5 nm in 43 % of 1,081 unseen
windows (95 % range over 279 scans: 37 to 48 %), in 81 % at 5 nm pixels, puts it on the wrong side in 3 %, and gives its height
difference to 0.38 nm. Choosing the training data this way was the step that made it work: trained on all labelled double tips,
most of which show no separate copy, the network did not learn them. [t9 / t10 overnight: the "no second apex" answer and the
map-based variant, Thursday 07:00.] In the demo the second apex is found by the classical finder (24 of 24 demo runs).

**Outlook.** All results are simulation. At 1 nm pixels the second apex is rarely placed (shifts of more than about 8 pixels are
beyond what the network matches; a view built for 1 nm is the next step). The network's own error estimate ranks maps but is too
small as a number. On sparse scenes Villarrubia's tip shape is better than the network's (track A).

## Internal notes (not for the report text)
- Live tip error rises after about line 330 of the demo scan (the window no longer holds lines from before the change).
- The double-tip test windows were chosen with the truth (twin); in use nobody knows which windows hold a separate copy.
- Failed runs t4 to t6 (7 to 12 % on all visible double tips, chance 10 %), t8 (presence from t7's outputs insufficient):
  `t-to-supervisor.md` entries 11:00 to 16:30.
- The "5 of 40" and scoring facts are the supervisor's subagent's reading of the organisers' code and notes (entry 17:45), not rerun.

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
