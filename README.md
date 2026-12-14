# MicroHack_3

Team repo for Microscopy Hackathon 3 (15-17 Dec 2026). Project memory lives in
`knowledge_base/`; start at `knowledge_base/index.md`.

## Set up a new PC

```
git clone https://github.com/TimS57gtw/MicroHack_3.git
cd MicroHack_3
conda env create -f environment.yml
```

Create an untracked `CLAUDE.local.md` in the root naming this PC's interpreter,
e.g. `<conda root>\envs\microhack\python.exe`. Start Claude Code in the repo
root and run `/kb-resume`.

## Daily loop (both PCs)

1. `git pull`, then `/kb-resume`.
2. Work. New dependency: add to `environment.yml`, then
   `conda env update -n microhack -f environment.yml --prune` on both PCs.
3. `/kb-checkpoint`, commit, push.

## Open

Prior STM-simulation / ML-DFT work is not in the repo yet. Hackathon
submissions must be open, so decide whether it is publishable before adding it.
