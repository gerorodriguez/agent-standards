# Rollout backlog

Snapshot of 2026-12-02. Refresh a row when you bootstrap or change a repo.

## Per-repo state

Presence of files only; quality is not assessed. `Y` = present, `-` = absent. Next steps are proposals, not commitments.

| Repo | AGENTS.md | CLAUDE.md | .claude/ | CI | Tests | pre-commit / husky | Next step (proposal) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OMS-Backend | Y | Y | Y | Y | Y | Y | Add the `Standards profile:` line. Both files exist and `CLAUDE.md` (59 lines) is the best contract in the org: make `CLAUDE.md` the shim and keep that content in `AGENTS.md`. |
| screener | - | - | - | Y | Y | - | Bootstrap (`std-bootstrap-repo`). |
| cfo-externo | - | Y | - | Y | Y | - | Move `CLAUDE.md` content into a new `AGENTS.md`; make `CLAUDE.md` the shim. |
| liquidaciones | - | - | - | none | none | - | Bootstrap; then add tests and CI before relying on the Stop hook. |
| OMS-Frontend | Y | Y | - | Y | Y | Y | `AGENTS.md` is 1419 lines: split into an index of at most 100 lines plus `docs/` files. |
| api-aune | - | Y | Y | Y | Y | - | Move `CLAUDE.md` content into `AGENTS.md`; make `CLAUDE.md` the shim. Record its `develop`/`test`/`main` branch model. |
| portfolio-manager | - | Y | - | Y | Y | - | Move `CLAUDE.md` content into `AGENTS.md`; make `CLAUDE.md` the shim. |
| Scripts-IT | - | - | - | none | none | - | Decide whether it needs the contract; if so, bootstrap. |
| trading-desk | - | Y | - | Y | Y | - | Move `CLAUDE.md` content into `AGENTS.md`; make `CLAUDE.md` the shim. |
| informate-mav | - | Y | - | Y | Y | - | Move `CLAUDE.md` content into `AGENTS.md`; make `CLAUDE.md` the shim. |
| oms-execution | Y | - | - | none | Y | - | Add the `CLAUDE.md` shim; add CI. |
| app-conciliaciones | - | - | - | none | Y (backend and frontend) | - | Bootstrap is done on a local, unpushed branch `chore/agent-standards` (worktree `app-conciliaciones-worktrees/agent-standards`, commit `abf6719`: `AGENTS.md`, `CLAUDE.md` shim, PR template). Next: review and open the PR; add CI (labels `["self-hosted","nasini"]`); add the import-linter contract. |
| orkia-admin | Y (267 lines) | Y (shim) | Y | Y | backend only | - | Cleanup item 2 and the `Standards profile: orkia` line are done on a local, unpushed branch `chore/agent-standards` (worktree `orkia-admin-worktrees/agent-standards`, commit `31705c2`). The rest of the cleanup list below is open. |

Notes:

- `app-conciliaciones` has local `.claude`, `.agents` and `.atl` directories, all gitignored; "absent" above means no tracked agent files.
- The Stop hook adds value only in repos where it can detect checks (see `skills/std-verify/references/hook-behavior.md`).

## Orkia cleanup list

Verified on 2026-12-02 against `orkia-admin` at `7b322e0` (branch `feat/ork-71-alias-botones`).

| # | Contradiction or gap | Evidence | Proposed fix |
| --- | --- | --- | --- |
| 1 | Root `AGENTS.md` is far over the target | 267 lines; target is 100 | Split into an index plus `docs/` files |
| 2 | `workflows/AGENTS.md` has no `CLAUDE.md` shim, so Claude never loads it | `workflows/` holds `AGENTS.md` only; a `CLAUDE.md` exists above it | Add `workflows/CLAUDE.md` containing `@AGENTS.md` |
| 3 | Node versions differ across workflows | Node 22 in `ci.yml`; Node 20 in `triage-errores.yml` and `fixer.yml` | Align on one version |
| 4 | `develop` is referenced but does not exist | `ci.yml` triggers on push to `develop`; `AGENTS.md` repeats it; no `develop` branch locally or on `origin` | Remove the reference or create the branch |
| 5 | Ticket workflow contradicts itself | `AGENTS.md` says create a GitHub issue first; history and the PR template use Linear `ORK-NN` | Pick Linear as the single source and update `AGENTS.md` |
| 6 | Stale production `phone_number_id` | `workflows/AGENTS.md` lists `1081688938354635`; root `AGENTS.md` says that id is obsolete and production is `1270523359469761` | Update `workflows/AGENTS.md` |
| 7 | AI `Co-Authored-By` trailers despite the owner's no-attribution rule | 2 of the last 60 commits (`7b322e0`, `938c882`) carry one | Stop adding the trailer; do not rewrite history |
| 8 | No typecheck gate | No `typecheck` script in `backend/package.json` or `frontend/package.json` | Add `typecheck` (`tsc --noEmit`) to both and to `make ci` |
| 9 | `make ci` skips frontend tests (rechecked 2026-12-03 at `dc876f4`; the earlier "no tests" gap is closed) | `Makefile` `test` runs `backend` only; `frontend` has Vitest tests and CI runs them | Add `cd frontend && npm test` to the `test` target |
| 10 | Commit naming rule is out of date (found while verifying) | `AGENTS.md` says `feat:`, `fix:`, `refactor:`, `docs:`; history uses `type(scope): subject (ORK-NN) (#PR)` with more types | Update `AGENTS.md` to the format in `profiles/orkia.md` |
