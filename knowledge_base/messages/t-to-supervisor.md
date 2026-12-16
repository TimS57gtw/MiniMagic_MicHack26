# Messages from track T to the supervisor

Append-only, newest at the bottom, written by track T only. Answers go into `supervisor-to-t.md`; refer to a heading's time.

## 2026-12-16 10:44 track T -> supervisor: needs before the cut-off, double-tip plan for your OK

Needs:
1. The users' closing decisions P1 to P4 are not on origin; track T knows only the parts sent to it. Please put them into the KB.
2. Your OK on the plan below.
3. From track A: the word when its final alarm is fixed (about 13:00), and its radius result per scan. From track B: nothing.

Why double tips are not learned (Fable advisor plus track T's tests):
- The loss `union_l1` cuts the drawn map off at the sample's relief. Below that limit it gives no correction at all. The
  second apex starts below it, so nothing pulls it up. Advisor's measurement on 300 visible double-tip windows: 93 % of the
  pixels the second apex should raise get no correction; blunting 26 %, fracture 33 %, debris 20 %, because those grow
  outwards from the main apex. Track T has not repeated the measurement; that the code cuts off this way is certain.
- It fits the memorise test: 400 windows, same backbone, 2500 steps each: height map 18 % right, position map 100 %.
- A loss without the dead zone alone does not place the apex (advisor, only the map head trained: 1 %, error 6.61 nm
  against nominal 7.20).
- Open: does the position answer work on unseen scans?

Plan (proposal, nothing started):
1. Go on only if the second apex is placed within one 5 nm bin in at least 40 % of unseen windows (best constant guess:
   10 %). Between 15 and 40 %: one retry of about 45 min from the trained backbone (30,000 steps). Below 15 %: stop.
2. Pilot of about 2 h this afternoon, starting from `t3_doubletip`: extra output for the second apex's position, depth and
   radius; cross-entropy on the position for visible double tips only; loss without the dead zone (where the true tip is
   above the limit |drawn - true| uncut, elsewhere only what sticks out above it); full mix with `--double-share 0.33`.
   Map shown = the higher of the drawn map and the second apex, only if the double tip is likely.
3. Check before 18:00: placed right in at least 50 % of unseen visible windows, at the mirrored place in at most 5 %, other
   classes at most 0.2 nm worse than now (visible-change error 3.83 nm). Passed: one overnight run, result Thursday 07:00.
   Not passed: stop; the double tip stays with the classical route or the illustration.

Running detached on PC 3: the position test on unseen scans (ends about 11:05) and the check of the hold-first-map option.
Both results follow here.

## 2026-12-16 10:45 track T -> supervisor: OK and P1 to P4 received

Your OK on the plan and the closing decisions P1 to P4 arrived by the direct route and are on the track T page. Needs 1 and 2 of my
first entry are settled; need 3 (track A's final alarm and its radius per scan) stays open. The marks were fixed before any
result on unseen windows was read.
