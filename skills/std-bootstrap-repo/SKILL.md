---
name: std-bootstrap-repo
description: "Trigger: bootstrap repo, new repo, standardize repo, add AGENTS.md, onboard repo. Add the agent contract to a repo: AGENTS.md, CLAUDE.md shims, PR template."
license: Apache-2.0
metadata:
  author: "gerorodriguez"
  version: "1.0"
---

## Activation Contract

Use to onboard a repo to the standards: a new repo, or one without a proper `AGENTS.md`, `CLAUDE.md` shim or PR template.

## Hard Rules

- Never overwrite an existing `AGENTS.md`, `CLAUDE.md` or PR template unless the user asked (`--force`).
- Keep `AGENTS.md` at 100 lines or fewer; hand-fill it, never generate it with `/init`.
- `CLAUDE.md` holds only `@AGENTS.md`, in every directory that has an `AGENTS.md`.
- Suggest CI and pre-commit setup; do not create it.
- Do not commit, push or open a PR unless asked.

## Decision Gates

| Situation | Action |
|---|---|
| Clone at `~/proyects/agent-standards` | Run the script, dry run first |
| Clone not found | Ask for its path; if none, follow `references/manual-steps.md` |
| Profile not detectable (script exits 2) | Ask the user: nasini or orkia |
| `AGENTS.md` already exists | Keep it; add missing shims; propose edits as a diff |
| Existing `AGENTS.md` over 100 lines | Propose a split into `docs/`; do not rewrite it unasked |

## Execution Steps

1. Resolve the repo path and the clone path; note any uncommitted changes in the repo.
2. Dry run: `python3 ~/proyects/agent-standards/scripts/bootstrap_repo.py <repo> --profile nasini|orkia|auto --dry-run`. Read the plan.
3. Run it again without `--dry-run`.
4. Hand-fill the rendered `AGENTS.md`: purpose, Verify commands (run each one), Hard rules, Docs table.
5. Confirm a shim exists in every directory with an `AGENTS.md`, and that the PR template is in place.
6. Run the Verify commands (skill `std-verify`) and keep the output.
7. Present the CI and pre-commit suggestions; apply none.

## Output Contract

Return the profile and stack detected, files created and skipped, the Verify commands written with their result, the suggestions left unapplied, and what you did not do.

## References

- `references/manual-steps.md` — script flags, exit codes, by-hand fallback.
- `references/suggestions.md` — CI caller and pre-commit suggestions per profile.
