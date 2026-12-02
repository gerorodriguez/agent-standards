# std-verify Stop hook: behavior

The hook (`std_verify.py`, installed at `~/.claude/hooks/std_verify.py`) runs when Claude Code is about to stop. Exit 0 allows the stop; exit 2 blocks it and sends stderr back to you as the reason to keep working.

## When it runs checks

1. Finds the git root of the session `cwd`. Not a repo: allow.
2. Lists working-tree changes against HEAD (modified, added, untracked and not ignored). None: allow.
3. Skips if the changed files are identical (path, size, mtime) to the last passing run in this session.
4. Skips (result `cap`) once it has blocked the cap number of times for this session and repo. Default cap: 2.

## Which checks

- If the repo root has `.agent-verify`, only that script runs (cwd = repo root, env `STD_VERIFY_CHANGED` = newline-separated changed paths). Non-zero exit is a failure and its output is the message. Not executable: run with `sh`.
- Otherwise changed files are grouped by the nearest folder holding `pyproject.toml` or `package.json` (a changed `*.tf` marks a terraform root). Files with no such ancestor are ignored.
- Python root: `ruff check .` and `ruff format --check .` when ruff is configured (`[tool.ruff` or `ruff.toml`); `pytest -x -q` when `tests/` or `[tool.pytest` exists. Uses `uv run` when `uv.lock` exists and `uv` is on PATH, else `.venv/bin/<tool>`, else the bare tool.
- Node root: package manager from the lockfile (`pnpm-lock.yaml`, `yarn.lock`, else npm). Runs scripts `lint`, `typecheck`, `test` that exist; without a `typecheck` script it runs `node_modules/.bin/tsc --noEmit` if `tsconfig.json` and `tsc` exist. Never runs `build`. No `node_modules`: the root is skipped.
- Terraform root: `terraform fmt -check -recursive` if `terraform` is on PATH.

## Statuses

| Status | Meaning | Blocks? |
|---|---|---|
| pass | exit code accepted | no |
| fail | real failure | yes |
| skipped | tool missing or dependencies not installed | no |
| timeout | per-check limit hit (default 240 s; whole run 540 s) | no |

## Reading a block

```
std-verify: 2 check(s) failed. Fix them before finishing (block 1/2).
--- backend: ruff check . (exit 1)
<last 40 lines of output, ANSI stripped; whole message capped at 4000 chars>
```

Rerun the named command from the named root to see the full output.

## Environment

| Variable | Effect |
|---|---|
| `STD_VERIFY=off` | Hook allows every stop. For the user to set, not you. |
| `STD_VERIFY_MAX_BLOCKS` | Blocks per session and repo before it gives up (default 2). |
| `STD_VERIFY_CHECK_TIMEOUT` | Seconds per check (default 240). |
| `STD_STATE_DIR` | State and log directory; default `${XDG_STATE_HOME:-~/.local/state}/agent-standards`. |

Each run appends one JSON line to `verify.log` in that directory (timestamp, repo, session, changed count, checks, result `pass|block|skip|cap|error`). The user can count blocks there.

## Limits

- The hook is fail-open: an internal error allows the stop. Do not read a silent stop as proof that checks passed; run the Verify commands yourself.
- Claude Code itself stops honoring a Stop hook after it blocks eight times in a row without a tool call in between.
- Only Claude Code runs this hook. Other agents rely on the `Verify` section of `AGENTS.md`.
