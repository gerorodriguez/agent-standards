#!/bin/sh
# .agent-verify: override for the std-verify Stop hook.
# Copy to the repo root as `.agent-verify` and run `chmod +x .agent-verify`.
# The hook runs ONLY this script (cwd = repo root) and uses its exit code:
# non-zero blocks the agent from finishing, and the output is shown to it.
# STD_VERIFY_CHANGED holds the changed paths, one per line.
set -eu

changed_in() {
  # True when any changed path starts with the given directory.
  printf '%s\n' "${STD_VERIFY_CHANGED:-}" | grep -q "^$1/"
}

# Placeholder guard: delete these two lines once the commands below are real,
# so an unconfigured script never reports a false pass.
echo ".agent-verify: replace the placeholder with this repo's checks" >&2
exit 1

# Replace the commands below with this repo's real ones.
# Keep them identical to the Verify section of AGENTS.md.

# Single-package repo:
# make check

# Monorepo: run only what the change touches.
# if changed_in backend; then
#   (cd backend && uv run ruff check . && uv run ruff format --check . && uv run pytest)
# fi
# if changed_in frontend; then
#   (cd frontend && npm run lint && npm test)
# fi
