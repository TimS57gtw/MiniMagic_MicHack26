# Patterns

Updated: 2026-12-14

## Conventions
- Shared state travels through git only: `knowledge_base/`, `.claude/skills/`,
  later `environment.yml`. See [setup plan](plans/2026-12-11-project-setup.md).
- Python: conda env `microhack`, Python 3.12, from `environment.yml` in the root (created on PC 1 2026-12-11).
  Interpreter path is per machine, kept in untracked `CLAUDE.local.md`.
- Sample data stays outside this repo: each PC keeps a clone of https://github.com/pycroscopy/DTMicroscope
  (commit `17245ba`) in an `_ext` folder on a data drive. The clone path is per machine: in `CLAUDE.local.md`,
  and in the `_candidates` list of `scratches/DTM_Test.ipynb` (PC 2 added 2026-12-14).

## Evidence
None recorded.
