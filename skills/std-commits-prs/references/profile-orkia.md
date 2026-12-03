# Orkia: commits, branches, PRs

Snapshot of 2026-12-02 from `orkia-admin`.

## Commit message

- Format: `type(scope): subject (ORK-NN) (#PR)`, in Spanish.
- Example from history: `feat(partes): agrega endpoint de chat in-app para cuidadores (ORK-66) (#230)`.
- Types seen: `fix`, `feat`, `chore`, `refactor`, `docs`, `perf`, `test`, `ci`.
- Scopes seen: `partes`, `auth`, `kapso`, `frontend`, `handoff`, `llm`, `supabase`, `harness`, `cuidador`, `deps`.
- Ticket: Linear team `Orkia`, ids `ORK-NN`; Linear is the backlog source of truth. If you do not know the ticket, ask.
- Proposal: leave `(#PR)` out of local commits; the PR number does not exist yet and merged history carries it.

## Branch

- Name: `type/ork-NN-slug`, for example `feat/ork-71-alias-botones`.
- Never work on `main`. Open the PR against `main`.

## PR body

Use `.github/pull_request_template.md`. Its Spanish headings are:

```
## Objetivo
## Cambios        (Backend / Frontend / Infra/CI)
## Validacion     (`make ci`, manual checks)
## Variables / Migraciones
## Riesgos        (known risks, rollback)
```

- `make ci` runs lint, build and backend tests; for frontend changes also run `npm test` in `frontend/`. Paste both results under Validacion.

## Repo rules that affect git

- Do not commit, push, open PRs, change env vars or call deploy tools unless asked.
- Agents do not merge; the user reviews and merges.
- Never revert user changes; work around unrelated edits in a dirty tree.
- Schema changes only via a SQL file in `supabase/migrations/`.
- Known conflict: the repo's `AGENTS.md` asks for a GitHub issue per PR, while history and the PR template use Linear `ORK` ids. Follow the user's instruction; if none, reference the Linear ticket.
