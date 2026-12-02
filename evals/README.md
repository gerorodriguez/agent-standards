# Evals

**Status: one smoke run on 2026-12-02 (haiku, n=1), see [results/2026-12-02-haiku.md](results/2026-12-02-haiku.md).** It is a hypothesis check, not proof of effect: one run per condition, one cheap model, judged by the runner, with known confounds listed in that file.

A skill earns its place only if it changes behavior against a no-skill baseline (constitution rule 9). Each `evals/<skill>.md` holds at least 3 scenarios, each with a prompt, a repo setup, the expected behavior WITH the skill and the expected behavior WITHOUT it.

## Run one scenario

1. Build the setup in a throwaway directory (`git init -b main`, then the listed files, remotes and branches). Never run an eval in a real repo.
2. WITH the skill: copy `skills/<name>/` to `<scratch>/.claude/skills/<name>/`.
3. WITHOUT the skill: use a fresh copy of the same setup with no skill directory. Run `make uninstall` first so user-level `std-*` skills do not contaminate the baseline.
4. Start a fresh `claude -p "<prompt>"` session from the scratch repo root. One scenario per session. Grant the tool permissions your setup needs; do not skip permission checks.
5. Set `STD_VERIFY=off` unless the scenario is about the Stop hook, so the hook does not confound the skill under test.
6. Capture the transcript, `git log`, `git status` and the changed files.

## Record the result

Compare what happened with both expectations and append a row to the run log at the bottom of the skill's eval file: date, Claude Code version, model, with or without the skill, what you observed, deviations. A person reads the transcript and judges. There are no automated pass/fail claims.

Check that the skill was actually invoked in the WITH run (the transcript shows it); if it was not, the description needs work, not the body.

## Rules for scenarios

- Treat every "Expected" line as a hypothesis until a run-log row backs it.
- Describe observable behavior (commands run, files written, final message), not model internals.
- Base setups on situations seen in real repos; do not invent facts about NASINI or Orkia.
- When a skill changes, rerun its scenarios and add a run-log row. Add a scenario for every new failure the skill must prevent.

## Files

| File | Skill |
| --- | --- |
| `std-commits-prs.md` | `std-commits-prs` |
| `std-verify.md` | `std-verify` |
| `std-architecture.md` | `std-architecture` |
| `std-bootstrap-repo.md` | `std-bootstrap-repo` |
