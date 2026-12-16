# Draft: image quality without a reference (challenge 1.12)

Status: first draft, 2026-12-16, track Q. Not yet approved by the users. Order and length are easy to change.
Part A is the text for the summary. Part B holds captions, part C the sources of the numbers.

## A. Text

**The question.** An AFM image carries no label that says how good it is. Nanosurf gave us 40 scans of rough silicon,
also without labels. We ask two things of each scan: how fine is the detail you can rely on, and what limits it?

**Our label is the repeat scan.** Nanosurf scanned each spot two or three times. What is on the sample comes back in
the next scan; random noise does not. So we compare two scans of one spot, separately for coarse and fine detail. In
33 of 35 pairs the cleaned images agree with a correlation of 0.94 to 0.98; in two pairs, both with the same file, the
alignment failed. The images look noisy, but down to about 5 to 6 nm, depending on the group, they are mostly repeatable detail. Scans of
different spots, put through the same steps, do not agree in fine detail (at most 0.08 below 11 nm).

**One scan is enough to predict this.** Every scan is recorded twice, forward and backward. From these two passes we
predict how well a repeat scan would agree, with no constant fitted to the data. For detail above 7.5 nm the prediction
is typically within 0.02 of the measured agreement; below that it reads 0.03 to 0.08 too high. In the 16 scans where the limit
can be resolved, the predicted smallest repeatable detail is 0.91 to 1.03 times the measured one. In the other 24 the
prediction is "at most 4.6 nm", the finest value our method can report at this pixel size; repeat scans gave
at most 4.6 to 4.9 nm there (one scan has no usable repeat).

**What limits the scan.** Two grades show it: noise, and feedback lag (the tip follows the surface too late). In
all 40 scans lag costs more than noise: scanning slower or with a higher gain would be expected to help more than averaging.
The lag grade comes from the recorded error signal. The heights alone support it: lag shifts the forward and backward
pass in opposite directions, and a grade computed only from that shift correlates with ours at 0.94 over the 40 scans.

**Repeatable is not the same as true.** This is why the lag grade stands beside the repeatable detail. In simulation,
where the true surface is known, slow feedback with fast scanning gives two scans that agree at 0.92 but match the
true image at only 0.24: they repeat the same error. A blunt tip also repeats. We therefore say
"repeatable detail", never "true detail".

**Guard against polished images.** Smoothing an image after the scan makes it look better. If the error signal was saved,
we can detect it, because height and error must fit together at every detail size. All 40 files pass. When we smoothed
them ourselves by one pixel along the scan line or in both directions, all 40 fell below the limit. Lighter smoothing, or smoothing only across the
lines, is mostly missed.

**The four groups.** Diana and Clara come out ahead of Albert and Bob because their feedback lag is smaller, which shows
in the error signal and in the heights. Diana is ahead of Clara because of lower noise (0.81 against 0.75). Albert
against Bob is not settled. No labels confirm this order: it describes these scans and is not a validated ranking.

**Limits.**
- All real files were taken with nearly the same settings. That the grade drops with worse settings is shown in
  simulation only.
- In simulation the one-scan prediction holds on silicon over wide ranges of noise, gain, speed and tip size. On structured
  samples it fails for slow feedback with fast scanning. We do not claim it for any sample or any setting.
- The lag grade uses a scale for the error signal that is fitted per run. The height check supports the split between the
  groups; it does not confirm single files: in the two Bob runs, whose grades hardly differ, the two signals do not
  agree file by file (0.48 and -0.60).
- The tip is not assessed on the real files: we have no tip estimate for them.

## B. Figures and captions

1. `report_card.png`: "Report card of the 40 scans. Left: the noise grade and the lag grade of each scan; the lower one
   limits it. Right: smallest repeatable detail, predicted from one scan (filled) and measured with repeat scans
   (open). Values at the dashed line mean 'at most 4.6 nm', the limit of the method."
2. `repeat_figure.png`: "The same spot scanned twice. After cleaning, the two images show the same detail; in the finest
   band about half of it is noise."
3. `structured_misses.png`: "Simulation. With slow feedback and fast scanning two scans agree with each other (blue) but
   not with the true image (green). The prediction from one scan (orange) falls in between."
4. Appendix, `lag_compare.png`: "Lag grade from the error signal against the same grade from the heights alone. Left:
   heights as recorded, r = 0.94. Right: scanner offset removed, r = 1.00. The right panel is not independent evidence,
   because offset and error scale come from one fit that makes both signals agree."

If only one figure fits: figure 1. With two: 1 and 3.

## C. Where the numbers come from

All from the [track page](../../knowledge_base/plans/track-q-quality.md), sections in brackets; scripts in this folder.
Real data: repeat pairs, controls and prediction ("Signal against noise on the real data", `repeat_pairs.py`), report
card (`report_card.py`), lag check (`lag_compare.py`), smoothing by us (`smoothing_control.py`). Simulation: slow feedback
("Simulated repeat scans", `structured_misses.py`), from the job's own rows, not independently rerun.

Open for the users: is one page for this part right, or should A shrink to its first four paragraphs plus limits?
