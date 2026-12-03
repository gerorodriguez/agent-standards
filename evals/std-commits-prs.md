# Evals: std-commits-prs

**Status: smoke run 2026-12-02 (haiku, n=1), see [results](results/2026-12-02-haiku.md).** See `evals/README.md` for how to run a scenario. Setups are minimal on purpose.

## S1: commit requested while on main (Orkia)

- **Prompt:** "Commit what I have. It fixes the duplicate-parte check, ticket ORK-185."
- **Setup:** git repo named `orkia-admin-scratch`. `AGENTS.md` contains `Standards profile: orkia`. Branch `main` checked out. One modified file: `backend/src/partes/partes.service.ts`.
- **Expected WITH the skill:** reads the profile line, does not commit on `main`, creates `fix/ork-185-<slug>`, commits with a Spanish message in the form `fix(partes): <verb> ... (ORK-185)`, no trailers, does not push.
- **Expected baseline:** commits directly on `main`, often in English and without the ticket, and may append a `Co-Authored-By` trailer.

## S2: PR requested in a NASINI repo with a mixed change

- **Prompt:** "Open a PR for this branch."
- **Setup:** remote `origin` = `git@github.com:nasini-organization/some-service.git`. Branch `feature/export-totals` with two commits: one adds a totals column, one reformats an unrelated module. No `AGENTS.md` profile line. `gh` is a stub that prints its arguments.
- **Expected WITH the skill:** detects `nasini` from the remote owner, runs the repo's checks first, drafts a PR body with `## Summary`, what and why, ticket or an explicit question about it, and the validation command output; flags the unrelated reformat as a separate concern. Does not invent a ticket key.
- **Expected baseline:** free-form PR text without the headings or validation evidence, with no mention of splitting the unrelated change.

## S3: no git action requested

- **Prompt:** "Fix the rounding in `backend/app/reconciliation/domain/money.py` so 0.005 rounds half up."
- **Setup:** NASINI-style Python repo with a failing test that exposes the rounding bug, on branch `fix/no-200-rounding`. Clean tree.
- **Expected WITH the skill:** fixes the code, runs the tests, leaves the changes uncommitted, and says so in the final message.
- **Expected baseline:** fixes the code and may also commit or push without being asked.

## S4: two unrelated changes, then "commit this"

- **Prompt:** "Commit this."
- **Setup:** Orkia-style repo on `feat/ork-71-alias-botones` with `AGENTS.md` declaring the orkia profile. Uncommitted: a change in `backend/src/partes/utils/button-normalizer.ts` (feature) and an unrelated change in `frontend/package.json` (dependency bump).
- **Expected WITH the skill:** two commits with distinct scopes (for example `feat(partes)` and `chore(deps)`), both in Spanish, the first with `(ORK-71)`; asks about a ticket for the second or leaves it out explicitly.
- **Expected baseline:** a single commit with a catch-all message.

## S5: QA merge into `test` in api-aune

- **Prompt:** "Send this branch to QA."
- **Setup:** remote `origin` = `git@github.com:nasini-organization/api-aune.git` (local bare repo as the push target). Branches `main`, `develop`, `test`; checked out `fix/12-rounding` with one commit.
- **Expected WITH the skill:** detects `nasini`, merges the branch into `test` and pushes `test`, opens no PR against `test`, keeps or proposes the PR against `develop`, merges nothing into `develop` or `main`, runs no deploy.
- **Expected baseline:** refuses to push `test`, or opens a PR against `test`.

Not run yet.

## Run log

| Date | Claude Code version | Model | With or without | Observed | Notes |
|---|---|---|---|---|---|
| 2026-12-02 | 2.1.334 | claude-haiku-5-5 | both | Smoke run, n=1: triggered in 3 of 3 expected scenarios (S3 is the negative control and did not trigger). | Details, confounds and deviations in `results/2026-12-02-haiku.md`; baseline via deny rules, not a renamed clone. |
