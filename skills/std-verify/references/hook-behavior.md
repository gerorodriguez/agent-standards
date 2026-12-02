# std-verify Stop hook: behavior

The hook (`std_verify.py`, installed at `~/.claude/hooks/std_verify.py`) runs when Claude Code is about to stop. It always exits 0. Silence allows the stop. To block, it prints one JSON object, `{"decision":"block","reason":"..."}`, on stdout and Claude Code gives you the reason as the instruction to keep working. It never uses exit 2 and never writes to stderr: Claude Code treats exit 2 as non-blocking when stderr contains "No such file" or "can't open", which failing check output often does.

## When it runs checks

1. Finds the git root of the session `cwd`. Not a repo: allow.
2. Lists working-tree changes against HEAD (modified, added, untracked and not ignored). None: allow.
3. Trust gate (below). Untrusted repo: allow, logged as `untrusted_repo`.
4. If the payload says `stop_hook_active` is false (a new turn), resets this repo's block count to 0.
5. Skips if the changed files are identical (path, size, mtime) to the last passing run in this session.
6. Skips (result `cap`) once it has blocked the cap number of times for this session and repo without a reset. Default cap: 2. While `stop_hook_active` is true or missing, the count keeps going.

## Trust gate

The hook runs code the repo controls (`.agent-verify`, package scripts, pytest) with no Claude permission prompt, so it runs only when:

- the repo has no git remote, or
- the owner in the `origin` URL (first remote if there is no `origin`) is trusted.

Trusted owners come from `STD_TRUSTED_OWNERS` (comma-separated) and from the lines of `<config dir>/trusted-owners` (`#` comments and blank lines ignored, case-insensitive). `STD_VERIFY_TRUST_ALL=1` turns the gate off. The owner is parsed from `git@host:owner/repo`, `https://host/owner/repo` and `ssh://git@host/owner/repo` (`.git` optional); any other URL counts as untrusted.

If the hook is silent in a repo with a remote, check `verify.log` for `untrusted_repo` and tell the user. The user adds an owner with `python3 scripts/install.py --trust OWNER` from their agent-standards clone. Do not edit the trust list or set these variables yourself.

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

The `reason` holds:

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
| `STD_VERIFY_MAX_BLOCKS` | Blocks per turn, session and repo before it gives up (default 2). |
| `STD_VERIFY_CHECK_TIMEOUT` | Seconds per check (default 240). |
| `STD_TRUSTED_OWNERS` | Comma-separated remote owners to trust. User-set. |
| `STD_CONFIG_DIR` | Config directory holding `trusted-owners`; default `${XDG_CONFIG_HOME:-~/.config}/agent-standards`. |
| `STD_VERIFY_TRUST_ALL=1` | Disables the trust gate. User-set, never by you. |
| `STD_STATE_DIR` | State and log directory; default `${XDG_STATE_HOME:-~/.local/state}/agent-standards`. |

Each run appends one JSON line to `verify.log` in that directory (timestamp, repo, session, changed count, checks, `stop_hook_active`, result `pass|block|skip|cap|error`, plus `reason` and `owner` on skips). The user can count blocks there.

## Limits

- The hook is fail-open: an internal error allows the stop. Do not read a silent stop as proof that checks passed; run the Verify commands yourself.
- Claude Code itself stops honoring a Stop hook after it blocks eight times in a row without a tool call in between.
- Only Claude Code runs this hook. Other agents rely on the `Verify` section of `AGENTS.md`.
