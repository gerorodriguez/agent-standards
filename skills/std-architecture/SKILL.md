---
name: std-architecture
description: "Trigger: architecture, hexagonal, layers, ports, adapters, new bounded context, add a use case, new endpoint, repository, ORM, database access, import SessionLocal, domain import, boundaries. Place code by layer; enforce by tool."
license: Apache-2.0
metadata:
  author: "gerorodriguez"
  version: "1.0"
---

## Activation Contract

Use when adding code to a layered repo, creating a bounded context, reviewing an import across layers, or asked to enforce boundaries.

## Hard Rules

- Dependencies point inward: domain <- application <- adapters/api. Never the reverse.
- Domain imports no framework, ORM, HTTP client or IO.
- Application talks to ports (interfaces), never to concrete adapters.
- Enforce boundaries with a tool (`assets/`), not prose.
- Never add an ignore or exception to silence a boundary violation without telling the user.
- Follow the layering the repo already has; propose a new one, do not impose it.

## Decision Gates

| Code | Layer |
|---|---|
| Entities, value objects, pure business rules | `domain` |
| Use cases that orchestrate domain and ports | `application` |
| Interfaces the use cases need (repositories, clients) | `ports` |
| Database, HTTP clients, files, parsers, exports | `adapters` |
| Routes, controllers, schemas, auth, wiring | `api` |

Repo has no such layers (for example NestJS feature modules): follow its module, controller and service pattern.

## Execution Steps

1. Find the layout: `<context>/{domain,application,ports}`, plus top-level `adapters` and `api`.
2. Put each new file in the layer the table names. New context: scaffold from `references/scaffold.md`.
3. Check enforcement exists; if not, propose one:
   - Python: `assets/importlinter-contract.toml`
   - TypeScript: `assets/eslint-boundaries.config.mjs` or `assets/dependency-cruiser.cjs`
4. Run the boundary tool and the repo's Verify commands.

## Output Contract

Return the layer chosen for each new file, the boundary tool output, and any proposed exception with its reason.

## References

- `references/scaffold.md` — dependency rule, bounded-context scaffold, test layout.
- `assets/importlinter-contract.toml` — import-linter contracts.
- `assets/eslint-boundaries.config.mjs` — eslint-plugin-boundaries policy.
- `assets/dependency-cruiser.cjs` — dependency-cruiser rules.
