# Draft: noticing tip damage during the scan (challenge 3.10)

Status: first draft, 2026-12-16, track A. Wording and layout are the users' decision. For the 2-page report; the figure also for
the results slide of the video.

## Short form

**Noticing tip damage during the scan (Auburn, 3.10).** A damaged tip draws a wrong image. Our alarm reads the scan line by
line: it compares the image's sharpness with earlier lines, and a model trained on simulated scans turns this into
one alarm score. On the 50 official validation scans, with the alarm level set the organisers' way (no false alarm), it finds 30
of 40 tip changes; their baseline finds 2. The median delay is 51 scan lines instead of 358. With our own single level,
set on simulated undamaged scans for 5 false alarms in 100, it misses 5 changes and comes too early in 4, with 2 false alarms on 10
undamaged scans. After the alarm, a neural network estimates the new tip, and we remove its effect from the image:
radius error 7.8 nm (baseline 12.1), image error 2.7 nm (3.6).

*Limits:*
- *All results are from simulated scans; nothing was tested on a real instrument.*
- *On mostly empty samples about half of the damage stays unseen.*
- *Ten undamaged scans cannot prove 5 in 100. On 3000 new simulated ones the rate was 4.7; both false alarms here are bacteria scenes
  made with an outside program.*
- *The final model first failed one of our 14 conditions; a larger check, fixed beforehand, cleared it.*
- *The network beats a constant radius clearly on 102 new scans, not yet on the 20 official ones.*

**Figure, `official_figure.png`:** "Our alarm against the organisers' baseline on the 50 official validation scans. Top: level set the
organisers' way. Bottom: tip radius and repaired image after the alarm. Black lines: 95 % range."

## For the video slide (about 40 s)
Show the figure. To say: "We tested on the organisers' 50 validation scans. Their baseline notices 2 of 40 tip changes, ours 30,
typically after 51 lines instead of 358, and without a false alarm on the ten good scans. On nearly empty samples we still miss about
half." If it has to be faster, the top row alone carries the message.

## Where the numbers come from
Harness of the organisers with causality audit; per-scan results in `official_table.json`, figure and ranges by `official_figure.py`
(`--score` runs the harness again). Own single level: [track page](../../knowledge_base/plans/track-a-tip.md), "State". 3000 undamaged scans:
`d15_organisers_clean.py`. 102 scans for the radius: `d16_tip_table.py`. Sparse scans: `d12_combined.py`. All scans behind these numbers
were kept out of the fitting of the alarm; the official level is set on the validation scans themselves, as the organisers do.
