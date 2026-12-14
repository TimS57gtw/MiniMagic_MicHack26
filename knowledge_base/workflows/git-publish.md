# Git publish

Use when asked to publish to the public submission repo. The hackathon requires a public repo; this
private repo holds unfinished work, private prior work and the KB. Decision:
[ADR-0001](../decisions/0001-public-repo-generated-from-allowlist.md). Follow the shared
[protocol](../protocol.md). Work from the private repo root.

**Invariant:** the public repo is *generated*. Its tree is exactly the committed (`HEAD`) content of
the paths in `publish/allowlist.txt`, plus `publish/overlay/`. Nothing in the public repo, its files,
commit messages, branch names, remotes or history may reveal that the private repo exists.
- The private repo never gets the public repo as a remote, and vice versa. They share no history
  (no subtree, no filter-repo, no cherry-pick).
- Nobody edits the public clone by hand; change the private source, then publish.

Invoking this workflow authorizes export, scan and a local commit in the public clone. Pushing is
outward-facing and hard to undo (public, may be cached or forked): it needs the user's explicit yes to
the file list and commit message shown in step 6, every time.

## Setup (once per PC, at challenge start)
1. The user creates an empty public GitHub repo (or asks you to: `gh repo create <name> --public`,
   after confirming name and visibility). Record its URL in [project overview](../project-overview.md).
2. Clone it **outside** the private repo, e.g. a sibling folder. Record the absolute path in the
   untracked `CLAUDE.local.md` as `Public repo clone: <path>`. Never record that path in the KB.
3. Check `git -C <public> remote -v` lists only the public URL, and the private repo's
   `git remote -v` lists only `origin`.

## Steps

1. **Preconditions.**
   - Read the public clone path from `CLAUDE.local.md`; if missing, run Setup.
   - Private repo: run `/git-sync` first if there are uncommitted or unpushed changes the user wants
     published. Only `HEAD` is exported, so uncommitted edits never leak.
   - Public clone: `git -C <public> status` is clean, then `git -C <public> pull --ff-only`.
   Done when both repos are clean and current.
2. **Clearance.** Show `publish/allowlist.txt`. If the user names new paths to publish, check each one
   against [gotchas](../gotchas.md) (private prior work) and add it only after the user confirms.
   Never add `knowledge_base/`, `.claude/`, `CLAUDE*.md`, `publish/`, `scratches/` or `*PRIVATE*`.
   Commit allowlist changes in the private repo with the next `/git-sync`.
   Done when the allowlist reflects what the user cleared.
3. **Export** into the public clone, replacing its tree:
   - Delete everything in `<public>` except `.git/`:
     `find <public> -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +`
   - `git archive HEAD -- <allowlisted paths> | tar -x -C <public>`
   - Copy `publish/overlay/` contents (if it exists) to `<public>` root.
   - `python publish/strip_notebooks.py <public>` (microhack env, activated).
   Done when `git -C <public> status` shows the intended changes only.
4. **Leak scan.** All must come back empty:
   - Content: `grep -rnIiE -f <(grep -v '^#' publish/denylist.txt | sed '/^\s*$/d') <public> --exclude-dir=.git`
   - File names: `git -C <public> ls-files -o -m --exclude-standard` checked against the same patterns
     (`grep -iE -f ...`).
   - Relative links in published `.md` files resolve inside `<public>`.
   - Binary or large files (`git -C <public> diff --stat`, images, `.h5`, `.pt`): list them for the user;
     data files need the user's explicit clearance (third-party data licenses).
   On a hit: do not commit. Fix the source in the private repo (or drop the path from the allowlist),
   commit it, restart at step 3. If the user explicitly clears a specific hit as intended public content
   (e.g. their own contact email in a LICENSE), note it in the report; don't edit the denylist for it.
   Done when every check is empty or explicitly cleared.
5. **Commit in the public clone.** `git -C <public> add -A`, then a commit message written for a public
   reader, describing what changed in the public code. No private commit hashes, no "sync"/"mirror"/
   "export"/"from private", no KB or session links. Attribution: `Co-Authored-By` line only, no
   `Claude-Session` link. Check the author email is the one the user wants public.
   Done when the commit exists locally and `git -C <public> show --stat HEAD` matches step 3.
6. **Confirm and push.** Show the user the changed-file list, the scan result and the commit message,
   and ask: "Push this to the public repo <URL>?" On yes: `git -C <public> push origin <branch>`.
   Never `--force`. On no: leave the local commit, report.
   Done when the push succeeded or the user declined.
7. **Record (private side only).** Append a `publish` entry to [the log](../log.md): date, public
   commit hash, paths published, cleared scan hits. Nothing goes back into the public repo.
8. **Report:** what was published, scan results and clearances, push result; remind the user that the
   other PC's public clone needs `git pull` before its next publish.
