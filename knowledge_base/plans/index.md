# Plans

Living plans for multi-step work. Statuses: Planned, Active, Blocked, Done, Superseded.

| Plan | Status | Next action / dependency |
|---|---|---|
| [Project setup](2026-12-11-project-setup.md) | Active | Both PCs verified (PC 2 full check 2026-12-15). Open: rows 5 (twin: build or reuse), 9 and 10 (hardware, what is allowed) |
| [Decision guide 3.10 + 1.12](2026-12-14-decision-guide-3-10-1-12.md) | Superseded | Topic decided ([ADR-0002](../decisions/0002-topic-3-10-main-1-12-side.md)); checkpoints replaced by the overview's targets |
| [Scan co-pilot overview](2026-12-15-scan-copilot-overview.md) | Planned | User's final confirmation of the overview; then the detailed milestone plan for two people |
| [Overview critique](2026-12-15-overview-critique.md) | Planned | Review findings from 9 critics (2026-12-15); user picks what to adopt into the overview |

## Ideas
Not planned yet. Pick up when useful.

- **PID feedback in the Auburn emulator** (2026-12-15, user). Now part of the
  [scan co-pilot overview](2026-12-15-scan-copilot-overview.md) (section "Simulator"); the notes here stay as detail.
  Hook DTM `real_PI` (numba port:
  `scripts/dt_server.py::patch_artefacts()`) into Auburn `simulate_scan` after tip dilation, before sensor noise,
  behind a flag (off = official-identical, bit-reproducible scans). Uses: more realistic training data, false-alarm
  test (gain ringing must not read as tip damage), 1.12 test images with known truth (gain sweep). Caveats: DTM
  gain scaled to Asylum (`I/1e4`), integral only, rings only with `dz > 0`; hidden 3.10 test set has no PID, so
  measure the score with the flag on and off.
