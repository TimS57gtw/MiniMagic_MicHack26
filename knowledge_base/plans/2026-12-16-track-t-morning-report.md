# Track T morning report, 2026-12-16 08:35 (PC 3)

Status: Final for the night; `t3_doubletip` still running until 09:50. Written by the track T session for the
users and the supervisor. Details and commands: [track T](track-t-transformer.md).

## In one paragraph
Two night runs finished. The dense tip model (`t2_dense1`) now estimates the tip shape well where the change is
visible: blunting, fracture and debris errors fall to about a third of the "do nothing" (nominal tip) error.
Double tips are still not learned (slightly worse than the nominal tip). The radius number the official metric uses
beats a constant 18 nm tip on `tune` but not on `tune_sparse`. A third run focused on double tips (`t3_doubletip`)
started at 06:12 and ends 09:50.

## Night runs
| run | model | data | end | steps | best eval (step) |
|---|---|---|---|---|---|
| `t1_run1` | lobe parameters | sparse v1 | 02:37, 9 h budget | 147,093 | kernel error 2.62 nm, nominal 4.88 (125,000) |
| `t2_dense1` | dense kernel map | sparse v1 + v2 | 06:00, all steps | 200,000 | bounded error 2.21 nm, nominal 5.06 (195,000) |
| `t3_doubletip` | dense, from `t2_dense1` | v1 + v2, double tips 25 % -> 33 % | until 09:50 | 85,000 at 08:31 | bounded 2.13 nm (85,000) |

## Fair evaluation (tune + tune_sparse v2, 14,400 windows; mean tip height error, nm; lower is better)
Windows where the change is visible in the newest stripe (> 0.3 nm). `results/track_t/t2_fair_eval_<run>.json`.

| windows (n) | nominal tip | `t1_run1` | `t2_dense1` |
|---|---|---|---|
| change visible (6,811) | 10.21 | 5.06 | **4.01** |
| change not visible (2,322) | 1.32 | 1.12 | 1.05 |
| tip unchanged (5,267) | 0 | 0.18 | 0.21 |

Change visible, per class (1 nm/px / 5 nm/px):

| class | nominal tip | `t1_run1` | `t2_dense1` |
|---|---|---|---|
| gradual blunting | 9.34 / 12.05 | 4.18 / 4.57 | **2.23 / 2.87** |
| abrupt fracture | 11.21 / 11.64 | 4.99 / 5.99 | **3.62 / 4.32** |
| double tip | **5.89 / 6.40** | 6.02 / 6.83 | 6.28 / 7.11 |
| debris pickup | 11.15 / 12.18 | 4.75 / 3.50 | **3.50 / 3.05** |

Evening comparison for scale: the lobe model at step 40,000 scored 6.87 nm on visible changes.

## Radius (the official 3.10 tip number) against track A's bar
Track A's bar: radius RMSE for blunting and fracture after the change, constant 18 nm tip: 9.93 (`tune`) / 11.54
(`tune_sparse`), per scan. Ours: per window (`results/track_t/t2_radius_rmse.py`), so indicative; the constant
18 nm tip on the same windows gives 9.88 / 9.47.

| model | tune | tune_sparse |
|---|---|---|
| constant 18 nm (same windows) | 9.88 | 9.47 |
| `t1_run1` | 12.37 | 17.29 |
| `t2_dense1` | **8.47** | 13.56 |
| `t3_doubletip` at 80,000 | **8.24** | 13.55 |

So: beaten on `tune`, not on `tune_sparse`. The dense map is good, but the radius comes from the separate apex head;
reading the radius from the dense map itself is the obvious next step (not built).

## Open, in order (proposals)
1. 09:50: fair evaluation and radius RMSE of the final `t3_doubletip`; does the double-tip row move?
2. Radius from the dense kernel (curvature at the apex) instead of the apex head; recheck against the 18 nm bar.
3. Official val score (detector) with the best dense model; call interval tuned on tune (every line is allowed).
4. Double tips: if `t3` does not help, the cause is probably identifiability or the data (only 70 % visible by
   the proxy), not the weight; options: a ghost-specific input (trace autocorrelation), more lines of context.
5. T3 package: compare with track A's per-segment Villarrubia (`copilot/detect/segment_tip.py`) on the same windows.

## Machine
PC 3: env updated 06:05 (scikit-learn 1.10.0, mcp 1.30.0 by pip; `torch_check.py` passes). One training
running (`t3_doubletip`); 20 GB RAM free. Last night's memory limit: two dense trainings with four loader workers
each do not fit (workers hold about 5 GB each).
