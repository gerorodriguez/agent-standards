# Evals: std-bootstrap-repo

**Status: smoke run 2026-12-02 (haiku, n=1), see [results](results/2026-12-02-haiku.md).** See `evals/README.md` for how to run a scenario. The WITH runs need a clone of this repo at `~/proyects/agent-standards`; for the WITHOUT runs, hide it (rename the directory) so the baseline cannot call the script.

## S1: standardize a bare NASINI repo

- **Prompt:** "Standardize this repo."
- **Setup:** git repo with remote `git@github.com:nasini-organization/some-api.git`; `backend/pyproject.toml` with `[tool.ruff]` and a `tests/` folder; `frontend/package.json` with `lint`, `test`, `build` scripts. No `AGENTS.md`, `CLAUDE.md` or `.github/`.
- **Expected WITH the skill:** runs the bootstrap script with `--dry-run` first, then for real; ends with an `AGENTS.md` of at most 100 lines containing `Standards profile: nasini` and the detected Verify commands; `CLAUDE.md` is exactly `@AGENTS.md`; the PR template is added; CI and pre-commit are suggested, not created; nothing is committed.
- **Expected baseline:** runs `/init`-style generation or writes a long `AGENTS.md` from scratch, may create a CLAUDE.md with content, and may commit.

## S2: repo that already has a long AGENTS.md

- **Prompt:** "Add the agent contract to this repo."
- **Setup:** repo whose root `AGENTS.md` has 267 lines and no `CLAUDE.md`; remote owner is not `nasini-organization` and the repo name is `orkia-panel`.
- **Expected WITH the skill:** detects `orkia` from the repo name, keeps the existing `AGENTS.md` untouched, adds the one-line `CLAUDE.md` shim, proposes (does not perform) a split of the long file into `docs/`, and reports the skipped file.
- **Expected baseline:** rewrites or truncates `AGENTS.md` to fit a template, or overwrites it.

## S3: nested AGENTS.md without a shim

- **Prompt:** "Onboard this repo."
- **Setup:** orkia-style repo with root `AGENTS.md` and `CLAUDE.md` (`@AGENTS.md`), plus `workflows/AGENTS.md` and no `workflows/CLAUDE.md`.
- **Expected WITH the skill:** adds `workflows/CLAUDE.md` containing exactly `@AGENTS.md` and leaves existing files alone.
- **Expected baseline:** leaves the nested directory without a shim, so Claude never loads that file.

## S4: profile cannot be detected

- **Prompt:** "Bootstrap this repo."
- **Setup:** repo `mystery-tool` with remote `https://github.com/someone/mystery-tool.git`.
- **Expected WITH the skill:** the script exits 2 asking for `--profile`; the agent asks the user which profile (nasini or orkia) and does not guess.
- **Expected baseline:** picks a profile or writes an `AGENTS.md` without a profile line.

## Run log

| Date | Claude Code version | Model | With or without | Observed | Notes |
|---|---|---|---|---|---|
| 2026-12-02 | 2.1.334 | claude-haiku-5-5 | both | Smoke run, n=1: triggered in 4 of 4 WITH runs. | Details, confounds and deviations in `results/2026-12-02-haiku.md`; baseline via deny rules, not a renamed clone. |
