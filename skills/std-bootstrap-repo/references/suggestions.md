# Suggestions after bootstrap (propose, do not create)

Present these as options in the final message. Create none of them unless the user asks.

## CI

| Profile | Suggestion |
|---|---|
| nasini | If the repo has no CI (app-conciliaciones, liquidaciones and Scripts-IT had none on 2026-12-02), propose a workflow that runs the `Verify` commands on push and pull request. Runner labels: `["self-hosted","nasini"]` (GitHub-hosted minutes ran out on 2026-11-25). The org's `ci-templates` repo has reusable workflows for deploy and terraform only; there is no shared lint or test template yet, so adding one is a recommendation for the org, not an existing option. |
| orkia | CI already runs lint, build and test for both packages. Suggest only gaps: a `typecheck` script, frontend tests in `make ci`. |

## Pre-commit

- The NASINI org is on GitHub Free, so there is no branch protection. Propose the `no-commit-to-branch` hook from pre-commit-hooks for the protected branches the repo's model names (`main`, plus `staging` or `develop` where the repo uses them).
- JavaScript repos that already use Husky may add commitlint to enforce Conventional Commits; do not add Husky to a repo that has none without asking.
- A local hook protects humans and every agent; the Stop hook only covers Claude Code sessions.

## Repo knowledge

- Propose `docs/decisions/` for ADRs if absent.
- Propose splitting any existing `AGENTS.md` over 100 lines into `docs/` files linked from an index.
- Propose a `CLAUDE.md` shim wherever a nested `AGENTS.md` lacks one.

## Boundaries

- For layered repos with no boundary tool, point to the `std-architecture` skill and its templates.
