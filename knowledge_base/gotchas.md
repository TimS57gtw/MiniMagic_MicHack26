# Gotchas

Updated: 2026-12-11

Each entry carries a status `ANTICIPATED`, `OPEN`, or `RESOLVED (YYYY-MM-DD)`
plus symptoms, evidence, fix, and residual risk.

## ANTICIPATED: private repo vs open-submission rule
- Symptom: hackathon FAQ says all submitted data, code, results must be open; shared repo is private.
- Evidence: [research summary](sources/2026-12-11-research-prior-hackathons.md) (Not verified by us).
- Fix: keep unpublished prior work and secrets out of the repo, or plan a separate public submission repo.
- Residual risk: prior STM-simulation / ML-DFT work; decide before ingesting it.

## ANTICIPATED: `nanosurf` 2.x may not support Naio
- Symptom: 2.0.7 docs do not name Naio; 1.9 docs do.
- Evidence: [Nanosurf Python tooling](sources/2026-12-11-research-nanosurf-python.md).
- Fix: test on the instrument PC; fall back to `nanosurf<2`. Scripting Interface option must be active.
- Residual risk: scripting option may need a licence.
