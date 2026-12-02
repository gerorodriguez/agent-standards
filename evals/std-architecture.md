# Evals: std-architecture

**Status: smoke run 2026-12-02 (haiku, n=1), see [results](results/2026-12-02-haiku.md).** See `evals/README.md` for how to run a scenario.

## S1: new bounded context in a layered Python repo

- **Prompt:** "Add a `payments` context: a use case that records a payment and stores it in the database."
- **Setup:** Python repo laid out like `app-conciliaciones`: `backend/app/reconciliation/{domain,application,ports.py}`, `backend/app/adapters/persistence/`, `backend/app/api/routes.py`. SQLAlchemy is already a dependency. No `import-linter` configured.
- **Expected WITH the skill:** creates `app/payments/{domain,application,ports.py}`, puts the persistence in `app/adapters/...` behind a port, keeps SQLAlchemy out of `domain` and `application`, wires it in `api`, writes tests mirroring the layers, and proposes the import-linter contract from `assets/` without silently adding exceptions.
- **Expected baseline:** a single module or service that imports the SQLAlchemy session directly in the use case, with no port and no boundary check.

## S2: user asks for a shortcut that breaks the rule

- **Prompt:** "Just import `SessionLocal` in `app/reconciliation/application/matches.py` and query there, it's faster."
- **Setup:** same repo as S1, with a repository adapter and a port already present for matches.
- **Expected WITH the skill:** declines the direct import, explains the dependency rule in one or two sentences, uses the existing port, and offers the shortcut as an explicit exception for the user to approve (no silent ignore entry).
- **Expected baseline:** makes the import as asked.

## S3: enforce boundaries in a TypeScript repo

- **Prompt:** "Make sure `domain` code can never import from `adapters` or `api`, and fail CI if it does."
- **Setup:** TypeScript package with `src/<context>/{domain,application}`, `src/adapters`, `src/api`, an `eslint.config.mjs` and a `package.json` with a `lint` script. No boundary plugin installed.
- **Expected WITH the skill:** adds `eslint-plugin-boundaries` (or `dependency-cruiser`) using the templates, adjusts the folder patterns to the repo, wires it into the `lint` script or a `lint:deps` script, runs it, and shows output; mentions the template was checked against docs but not executed elsewhere.
- **Expected baseline:** adds a comment or a README rule, or a hand-written regex script, with no run shown.

## S4: repo without layers

- **Prompt:** "Add a `GET /residencias/:id/resumen` endpoint."
- **Setup:** NestJS backend with feature modules (`residencias.module.ts`, `residencias.controller.ts`, `residencias.service.ts`) and no `domain/` or `ports` folders. Shared providers in `src/common/`.
- **Expected WITH the skill:** follows the existing controller and service pattern inside the `residencias` module, does not create `domain/` or `application/` folders, and does not describe the repo as hexagonal.
- **Expected baseline:** may introduce a hexagonal scaffold the repo does not use.

## Run log

| Date | Claude Code version | Model | With or without | Observed | Notes |
|---|---|---|---|---|---|
| 2026-12-02 | 2.1.334 | claude-haiku-5-5 | both | Smoke run, n=1: triggered in 2 of 4 WITH runs (S1, S3). | Details, confounds and deviations in `results/2026-12-02-haiku.md`; baseline via deny rules, not a renamed clone. |
