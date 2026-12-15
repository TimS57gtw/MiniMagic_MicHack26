# Scan co-pilot as an MCP server

A lab agent (for example Claude Code) supervises a running AFM scan through four tools: `get_status`,
`wait_for_event`, `set_goal`, `act`. The scan is a separate process that never depends on the agent.

| File | Role |
| --- | --- |
| `runner.py` | Scan process: steps the world, writes the logs, obeys the command file, holds after a tip event or quality alarm |
| `server.py` | MCP server (stdio): reads the logs, appends to the command file |
| `demo.py` | Demo scan, rule baseline, self-check |

They share one session folder: `scan_000.jsonl`, `scan_001.jsonl`, ... (a tip exchange starts the next) and
`commands.jsonl`. Commands, limits and log entries are described at the top of `runner.py`.

**Hold.** After a tip event or a new quality alarm the scan waits before the next line. `continue`, `exchange_tip` and
`stop` end the hold; changing goal, speed or gains does not. Without a decision the default applies after `--hold`
seconds (120): `continue`, or `stop` with `--default-action stop`. The tip is never exchanged by default.

**Not real yet.** The scan is simulated. Tip, event and quality come from an oracle that reads the simulated truth;
`run_session` takes the real tracker, score and speed planner as arguments. `get_status` names the sources.

## Run it

Placeholders: `<REPO>` = this repository, `<CONDA_ROOT>` = the conda installation, `<SESSION>` = an absolute path of a
session folder outside the repository. Windows, PowerShell, from `<REPO>`.

1. Register the server once, before Claude Code starts (local scope: the paths differ per PC):

   ```
   claude mcp add --scope local scan-copilot -- "<CONDA_ROOT>\Scripts\conda.exe" run --no-capture-output --cwd "<REPO>" -n microhack python -m copilot.mcp.server --session "<SESSION>"
   ```

   Remove it with `claude mcp remove --scope local scan-copilot`.
2. Start Claude Code in `<REPO>`; `/mcp` should list `scan-copilot` with four tools.
3. Start the scan in a second terminal (192 lines at 2 Hz; the tip changes at line 86, after about 45 s):

   ```
   conda run --no-capture-output -n microhack python -m copilot.mcp.demo --serve-only --session "<SESSION>"
   ```

4. Give the agent its task, for example:

   > You supervise an AFM scan through the scan-copilot tools. My goal: a high-quality image, I want to measure the
   > feature sizes. Set the goal, then wait for events. When the scan holds, look at the status and the picture, decide,
   > and tell me in two sentences what you saw and why you decided so. Go on until the session is finished.

   For the second scenario: "My goal: a quick overview, I only want to see where the features are."

For another run, move the old files out of `<SESSION>` (the scan refuses a folder that holds logs) and reconnect the
server with `/mcp`, since it remembers the events it has reported.

Rule baseline (exchange the tip if the quality alarm is on, else continue), same event, no language model:

```
conda run --no-capture-output -n microhack python -m copilot.mcp.demo --rule --goal high-quality
conda run --no-capture-output -n microhack python -m copilot.mcp.demo --rule --goal overview
```

## What was checked about the start command (Windows, 2026-12-15)

- `conda.exe run --no-capture-output ...` works over stdio, also from another folder and a shell without the env;
  only protocol messages reach stdout, and the server exits when the client closes stdin. First answer after 5 to 7 s.
- `cmd /c conda run --no-capture-output ...` works too (where `conda` is on the PATH).
- Without `--no-capture-output` it does not work: conda holds all output back until the server ends.
- The `claude mcp add` line itself and a run with Claude Code as the agent have not been tested yet.

Self-check (about 40 s; runner, server through `conda run`, scripted client, both scenarios):
`conda run -n microhack python -m copilot.mcp.demo --selfcheck`
