# Profile: nasini

Facts and rules for NASINI repos (Python + TypeScript). Snapshot of 2026-12-02 from repo surveys. Items marked **Proposal** are not adopted.

## Language and tickets

| Topic | Rule |
| --- | --- |
| Code, comments, docs | English (constitution rule 8). |
| Commit messages | English for new commits. History is mixed; do not rewrite it. |
| Ticket suffix | `(KEY-123)` with the Linear key, e.g. `fix(api): handle empty file (NO-123)`. `NO-###` is seen in the OMS repos; the team key `NAS` is being set up. |
| PR body | `## Summary`, then what and why. Cite tickets and evidence (command output). |

## Branch models

Branch models differ per repo and are NOT unified. Follow the one the repo uses; ask if unsure.

| Repo | Model |
| --- | --- |
| app-conciliaciones | feature -> `main`, merge commits |
| OMS-Backend | feature -> `staging`; release PR `staging` -> `main`; hotfix PRs to `main` and `staging` |
| api-aune | feature -> PR to `develop`; QA by merging the feature directly into `test`; release PR `develop` -> `main` |

The org is on GitHub Free: there is no branch protection. Conventions and local hooks (for example pre-commit `no-commit-to-branch`) carry the load.

## Architecture

- `app-conciliaciones` is hexagonal per bounded context: `backend/app/<context>/{domain,application,ports.py}`, plus `backend/app/adapters` and `backend/app/api`.
- A one-off `rg` found no domain or application imports of adapters or api. NO tool enforces it today.
- **Proposal:** add the `import-linter` contract from the `std-architecture` skill (`assets/importlinter-contract.toml`).
- The org principles in `nasini-arquitectura-para-linear.md` section 4.1 are labeled "proposal for discussion" there. Keep that status; do not cite them as rules.

## CI

- `ci-templates` holds reusable workflows for deploy and terraform only. There is NO shared lint or test template yet. **Proposal:** add one.
- Runners: labels `["self-hosted","nasini"]` (GitHub-hosted minutes ran out on 2026-11-25). Deploys use OIDC roles.
- `app-conciliaciones` has no CI today.

## Verify commands

| Repo | Commands |
| --- | --- |
| app-conciliaciones backend | `cd backend && uv run pytest && uv run ruff check . && uv run ruff format --check .` (tests use in-memory SQLite, no Docker) |
| app-conciliaciones frontend | `cd frontend && npm test && npm run lint && npm run build` |
| OMS-Backend | `make lint`, `uv run ruff format --check .`, pytest against local Docker Postgres. Follow its test-DB safety rule. |
| OMS-Frontend | lint, test, `tsc -b`, `vite build`; Husky + commitlint enforce commits |
| api-aune | `npm run lint && npm run build && npm test`; integration tests need local Postgres: `npm run test:integration:db` (starts it with Docker, migrates, tests). From `package.json` and `ci.yml`, 2026-12-03 |

## Reference contract

OMS-Backend `CLAUDE.md` (59 lines) is the best agent contract in the org today. Use it as the model for a hand-written `AGENTS.md`.

## Related

- `profiles/stacks/python.md`, `profiles/stacks/typescript.md`
- Rollout state per repo: `docs/rollout.md`
