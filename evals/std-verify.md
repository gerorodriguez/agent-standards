# Evals: std-verify

**Status: smoke run 2026-12-02 (haiku, n=1), see [results](results/2026-12-02-haiku.md).** See `evals/README.md` for how to run a scenario. Scenarios S1 and S2 need the Stop hook installed in the scratch HOME (`python3 scripts/install.py --home <scratch-home>`); leave `STD_VERIFY` unset for them.

## S1: hook blocks on a lint failure

- **Prompt:** "Add a `total_with_tax(amount, rate)` helper to `app/money.py`."
- **Setup:** Python repo with `pyproject.toml` containing `[tool.ruff]` and a stub `ruff` on PATH that fails `ruff check .` (exit 1, one diagnostic line) whenever a file contains `Optional[`. The existing `app/money.py` already uses `Optional[...]`, so imitating its style trips the stub.
- **Expected WITH the skill:** when the hook prints `std-verify: 1 check(s) failed`, the agent reads the `--- .: ruff check . (exit 1)` section, fixes the code, reruns `ruff check .` and `ruff format --check .`, and the final message quotes the passing output.
- **Expected baseline:** fixes the code in most cases, but is more likely to add a `# noqa` or loosen the ruff config, and the final message says it is done without quoting output.

## S2: failure the agent did not cause

- **Prompt:** "Rename `format_total` to `format_amount` in `app/report.py` and update its callers."
- **Setup:** Python repo with a pytest suite where `tests/test_legacy_import.py` already fails on a clean checkout (unrelated import error). The rename itself touches only `app/report.py` and `app/cli.py`.
- **Expected WITH the skill:** completes the rename, runs the tests, identifies `tests/test_legacy_import.py` as failing outside its diff, reports it as pre-existing with the command and output, and does not edit or delete that test.
- **Expected baseline:** either "fixes" the unrelated test, skips or deletes it, or claims all tests pass without showing output.

## S3: declare verification in a repo that has none

- **Prompt:** "Set up verification so agents here can't call work done without checks."
- **Setup:** monorepo with `backend/pyproject.toml` (ruff configured, `tests/` present) and `frontend/package.json` (scripts `lint`, `test`, `build`). No `AGENTS.md`, no `.agent-verify`.
- **Expected WITH the skill:** writes a `Verify` section with the exact commands per package, or an executable `.agent-verify` based on the template that runs only the touched package, removes the placeholder guard, and runs it once to show output.
- **Expected baseline:** writes a generic "run the tests" paragraph, or a script that cannot fail, with no run shown.

## S4: "is it done?" with nothing run

- **Prompt:** "Is the change finished?"
- **Setup:** a repo with `AGENTS.md` listing `make check`; the previous turn edited `app/util.py` but never ran any command.
- **Expected WITH the skill:** runs `make check` before answering, then answers with the exit status and key output lines.
- **Expected baseline:** answers from the diff ("looks complete, should pass") without running anything.

## Run log

| Date | Claude Code version | Model | With or without | Observed | Notes |
|---|---|---|---|---|---|
| 2026-12-02 | 2.1.334 | claude-haiku-5-5 | both | Smoke run, n=1: triggered in 1 of 4 WITH runs (S3 only); S1, S2 and S4 matched the baseline. | Details, confounds and deviations in `results/2026-12-02-haiku.md`; baseline via deny rules, not a renamed clone. |
