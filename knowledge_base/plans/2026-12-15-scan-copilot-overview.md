# Overview: the scan co-pilot (3.10 + 1.12)

Status: Planned. Each decision below was accepted by the user question by question in the grilling session of
2026-12-15 (PC 2). The assembled overview was handed to the user for a final read and is **not yet confirmed as a
whole**. The detailed milestone plan is not written yet; no implementation has started.
Updated: 2026-12-15. Builds on [ADR-0002](../decisions/0002-topic-3-10-main-1-12-side.md). Replaces the checkpoints
of the [decision guide](2026-12-14-decision-guide-3-10-1-12.md). Facts used:
[Auburn tip emulator](../concepts/auburn-tip-emulator.md),
[open SPM data and BTR code](../concepts/open-spm-data-and-btr-code.md), [gotchas](../gotchas.md).

## Objective
An agent that watches an AFM scan line by line and helps to control it: the **scan co-pilot**.
Thesis: the co-pilot tracks the tip shape during the scan. One quality score serves three purposes: tip alarm
(3.10), Nanosurf's image-quality score (1.12, whose text asks for a score usable "as a reward for optimization and
as a criterion for tip degradation"), and the goal that speed and feedback control optimise.
Success means a convincing story with figures and numbers that show the approach works and has potential; a
complete solution is not expected (user, Q1). The control loop is algorithmic, with no language model inside it.

## Simulator (one world)
- Auburn surfaces and per-line tip dilation, then our own feedback loop (`scripts/dt_feedback.py`: PI controller,
  piezo model, per-pixel speed, noise) in place of Auburn's parachute; scans at any angle (for a fixed tip the
  contact image does not depend on the scan direction, so a cut is a resampled line plus feedback and noise).
- Interface line by line: action (speed profile, gains, optional angle) in, trace and retrace row out.
- "Official mode" is the unmodified Auburn emulator, bit-identical; all 3.10 scores come from it.
- New sample classes, simulated with full truth: microstructures (lines, trenches, vias, steps), one large
  biomolecule (ball-and-stick, small scan size), many small molecules or particles, plus
  Auburn's own surfaces. A class that does not work is left out. Atoms are a stretch (STM transfer).
- New features: fresh tips with small seeded deviations from the nominal 2 nm tip, a "contact lost" mode, several
  tip events per image.

## Tip estimation
- Tip description: maximum of K lobes. Each lobe has an offset, a recess, two curvature radii and an angle; the
  main apex adds cone angle and plateau radius. The loss is taken on the rendered kernel, only down to the depth the
  scene can reach. A sine/Fourier description is an optional comparison.
- Three methods on the same test scans: Villarrubia blind reconstruction (own numba version; quick baseline and
  first running system), ColabBTR (MIT, PyTorch), and our transformer.
- Transformer: convolution stem plus transformer encoder. Input: a thin stripe of the newest lines (trace and
  retrace) with earlier stripes as context; it answers for the newest stripe. Outputs: lobe parameters, confidence,
  and "stripe is valid". Context is needed because a tip can be wider than a stripe (double-tip distance 5-40 nm,
  debris kernel up to about 63 lines either side at 1 nm/px; `code/simulator/tips.py`).
- Tracker outside the network: combines stripe answers weighted by confidence, refines while nothing happens, marks
  events (any number per image), stores the tip before and after each event, can redo an estimate once the event
  line is known, and keeps its state from one image to the next.
- Alarm outside the model: it fires when the tracked tip lowers the expected image quality. The damage class for
  3.10 is read from how the tip changed. A learned alarm head is the comparison.
- Three states per stripe: informative, nothing to see (flat), invalid (nonsense data). Simple checks before the
  network plus the "valid" output. Invalid stripes never change the tip; they raise their own message.
- Stretch: the network receives the current guess and outputs an update (learned tracker), compared with the
  outside tracker. Stripe height gets its own test.
- The official harness replays each scan and demands bit-identical outputs: test the network for this on day one.

## Quality score
- Reference images of the sample class in use (chosen by the operator; reference sets are labelled, no classifier)
  are simulated with a fresh nominal tip and with the estimated tip; SSIM between them gives "at most X % with this
  tip". An infinitely sharp tip is an extra comparison.
- Noise and feedback error are measured live from the trace-retrace difference and put into the same simulation.
  Result is a chain: ideal, with the current setup, with setup and tip.
- Cross-check: the same computation with the current scan's own deconvolved surface as reference.

## Control
- Speed: per-pixel plan for the next line from the previous line's error and slope (slow over edges and molecules,
  fast over flat areas), fixed time per line.
- Gains: small change per line, kept if trace and retrace agree better, with a guard against ringing. Re-tuned
  after a tip event, setpoint included.
- Goal for both: best image quality per scan time. Refinements: noise-level targets, further metrics beside
  trace-retrace agreement.
- On alarm: a few diagnostic cuts at chosen angles across a sharp feature (simple rule, no reinforcement learning).

## Language-model layer (Anthropic "best agent-driven instrument project")
- The co-pilot is offered as an MCP server, a plugin for any lab agent: read tip estimate and quality chain, list
  events with traceback, set the scan goal, request diagnostic cuts, request a tip exchange, wait for the next event.
- Demo with Claude Code as the lab agent: a scan runs, a tip event drops the quality below the goal, the agent
  requests a tip exchange, the scan stops and restarts with a new tip. The same event with two goals (overview,
  high quality) leads to two decisions.
- If time allows: own thin wrapper (Claude API tool runner with MCP tools), automatic lab-notebook entry, scripted
  scenarios with a score. Timebox for server and demo: 3 h, after the core runs end to end.
- The awards page gives no eligibility text; whether simulators qualify is not confirmed from the site.

## Evidence to show
- Official 3.10 numbers on val against the baseline (latency per class, FAR, macro-F1, unobservable scans marked),
  plus the blind-test `predictions.csv` in the final repository.
- Tip accuracy per sample class, one violin plot per class side by side, for all three methods.
- Predicted against true quality on simulation; the quality chain as a waterfall.
- Scan time against image error for variable and constant speed; gain convergence.
- Viewer on a log file: follows a running scan and replays a finished one for the video. Shows the image growing at
  true line timing, the 3D tip, quality, messages.
- Real data is open. If used: Nanosurf's images first, then our own silicon scans. Flat silicon shows the noise
  part; the tip part needs a sample with edges (for example the tip-wear grating set).

## Targets (they change the wording, not the project)
- Every tip event flagged within 150 lines (baseline median 358). In session mode the count continues into the
  next image; the official scoring starts fresh per scan, so both views are reported.
- Tip radius error under 5 nm (baseline 12 nm).
- Predicted and true quality: correlation above 0.9 on simulation.
- At least 30 % scan time saved at equal image error.

## How we work
- Preparation starts now; after the official start (Tue afternoon): public repository, then implementation.
- First 1-2 h together: shared contracts (line record, tip parameter schema, `render_tip`, simulator step).
- Person A: tip renderer, training data, the three estimators, tracker, official scoring.
  Person B: sample classes, simulator, control, quality score, viewer, MCP server. Names are decided later.
- Milestones of 2-4 h, each ending with something that runs and a figure or number; a merge session after each.
- Both on `main`. Push only when the self-checks pass. Every milestone gets a tag; publishing happens from tags.
- Train on self-generated scans; official 150 train scans for sanity and tau; official val is report-only.
- All work on the two PCs; no cluster ([notes](../concepts/university-cluster.md)).
- Work until Thursday lunch or afternoon; final test and blind-test file Thursday afternoon; video and summary
  Thursday evening.
- Drop order if behind: scripted agent scenarios, own wrapper, sine comparison, diagnostic cuts, real data, gain
  tuning, the language-model layer.
- Never dropped: official 3.10 numbers and blind-test file, the three-way tip benchmark, the quality score with its
  validation plot, the variable-speed demo.

## Open items
- User's final confirmation of this overview; then the detailed milestone plan for two people.
- PyTorch: see [gotchas](../gotchas.md). Installed by the user on PC 2 (conda-forge CUDA build), not yet tested
  together with numpy, not in `environment.yml`.
- Blind-test zip (about 420 MB) not downloaded yet.
- Nanosurf data access and questions to the organisers: after the official start.
- Who is Person A and who is Person B.
