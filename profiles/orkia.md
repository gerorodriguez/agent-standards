# Profile: orkia

Facts and rules for Orkia (personal SaaS). Snapshot of 2026-12-02 from `orkia-admin` at commit `7b322e0`. Items marked **Proposal** are not adopted.

## Product and stack

- Multi-tenant SaaS for elder-care residences. Staff use WhatsApp (via Kapso); a web panel covers operations.
- Backend: NestJS 11 + Fastify + TypeScript in `backend/`, tested with Jest.
- Frontend: Next.js in `frontend/`, tested with Vitest (checked 2026-12-03 at `dc876f4`).
- Kapso workflows: JS functions in `workflows/`. Data: Supabase (PostgreSQL), migrations in `supabase/migrations/`.

## Backend layering (verified in `backend/src` and `docs/backend.md`)

- Feature modules, one folder each: `alertas`, `dashboard`, `pacientes`, `partes`, `personal`, `residencias`, `usuarios`, `webhook`, `consultas`. Each has a `*.module.ts`; most add a `*.controller.ts` and `*.service.ts`. `consultas` has a module and services but no controller.
- Shared providers live in `src/common/` (`anthropic`, `auth`, `errors`, `kapso`, `llm`, `residencia`, `supabase`). `src/tools/` holds CLIs. `AppModule` wires everything.
- Request flow: global `AuthGuard` (only `@Public()` routes skip it), then `ResidenciaContextInterceptor` (resolves `X-Residencia`); services re-check access and role.
- Two Supabase clients: `SupabaseUserService` (user JWT, RLS applies) for panel requests; `SupabaseService` (service role, bypasses RLS) only for system, webhook and auth flows.
- LLM calls go through `LlmProvider`, never directly from features.
- There are NO `domain/`, `application/` or `ports` folders and no import-boundary lint rule (`backend/eslint.config.mjs` has none). Do not describe this repo as hexagonal.

## Tickets, commits, branches

| Topic | Rule |
| --- | --- |
| Backlog | Linear team `Orkia` is the source of truth. Tickets are `ORK-NN`. |
| Commit language | Spanish, e.g. `feat(partes): agrega endpoint de chat in-app para cuidadores (ORK-66) (#230)` (from history). |
| Format | `type(scope): subject (ORK-NN) (#PR)` |
| Types seen | `fix`, `feat`, `chore`, `refactor`, `docs`, `perf`, `test`, `ci` |
| Scopes seen | `partes`, `auth`, `kapso`, `frontend`, `handoff`, `llm`, `supabase`, `harness`, `cuidador`, `deps` |
| Branches | `type/ork-NN-slug` |
| PR template | Spanish headings: Objetivo, Cambios (Backend / Frontend / Infra/CI), Validacion (`make ci`), Variables / Migraciones, Riesgos (rollback) |

**Proposal:** omit `(#PR)` in local commits; the number is unknown until the PR exists and history shows it on merged commits.

## Verify

`make ci` runs lint and build for both packages, but tests for the backend only: run frontend tests separately. In CI, each package runs `npm ci` first.

- Backend: `npm run lint`, `npm run build`, `npm test`
- Frontend: `npm run lint`, `npm test`, `npm run build`
- `test:agent` and `test:llm-comparison` call real services: run them only when asked.
- There is no `typecheck` script in either package. **Proposal:** add one (`tsc --noEmit`).

## Hard rules (from the repo's own AGENTS.md)

- Do not commit, push, open PRs, change env vars or call deploy tools unless asked.
- Never work on `main`. Agents do not merge. Never revert user changes.
- Scope every Supabase operation by `residencia_id`.
- Apply schema changes only through a SQL file in `supabase/migrations/`.
- The test residencia holds real clinical data: no bulk update or delete, no seeds.
- Edit `workflow.js`, never `definition.json`.

## Known contradictions

See the Orkia cleanup list in `docs/rollout.md`.
