# Bootstrap: script and by-hand fallback

## The script

```
python3 <agent-standards-clone>/scripts/bootstrap_repo.py REPO_PATH [--profile nasini|orkia|auto] [--dry-run] [--force]
```

The clone is normally at `~/proyects/agent-standards`.

| Flag | Effect |
|---|---|
| `--profile auto` (default) | Remote owner `nasini-organization` -> nasini; repo name starting `orkia` -> orkia; otherwise exit 2 and ask for `--profile`. |
| `--dry-run` | Print the plan; write nothing. |
| `--force` | Overwrite `AGENTS.md` and `CLAUDE.md` if present. Never overwrites the PR template. Use only when the user asks. |

What it does:

- Detects stacks and verification commands from `pyproject.toml`, `package.json` and `*.tf` files (up to two levels deep) and renders them into `AGENTS.md`.
- Refuses to render an `AGENTS.md` over 100 lines and writes nothing in that case.
- Writes `CLAUDE.md` with exactly `@AGENTS.md`, and adds the same shim in every subdirectory that has an `AGENTS.md` but no `CLAUDE.md`.
- Copies the profile's PR template to `.github/pull_request_template.md` only if absent.
- Prints a summary of created and skipped files.

Exit codes: 0 done, 1 error (bad path, over-long render), 2 profile not detectable.

## By hand (clone not available)

1. Write `AGENTS.md` (100 lines or fewer) with these sections: Project (one or two lines), `Standards profile: nasini|orkia`, Stack, Verify (exact commands in a code block), Conventions (point to the `std-commits-prs`, `std-verify`, `std-architecture` skills), Hard rules (repo-specific only), Docs (table of topic and path).
2. Write `CLAUDE.md` containing exactly `@AGENTS.md`. Repeat in every directory that has an `AGENTS.md`.
3. Add `.github/pull_request_template.md` if absent:
   - nasini headings: Summary, What changes, Why, Validation, Risks and rollback.
   - orkia headings (Spanish): Objetivo, Cambios, Validacion, Variables / Migraciones, Riesgos.
4. Find the verify commands from the repo itself (Makefile, package scripts, CI files) and run each before writing it down.

## After bootstrapping

- The Verify section must hold commands that really run; detection lists tools, not the real workflow.
- If the user wants enforcement through the Stop hook, they run `make install` in the standards clone; this skill does not install it.
