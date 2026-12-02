# Layers and bounded-context scaffold

## Dependency rule

```
domain  <-  application  <-  adapters / api
```

An arrow means "may be imported by". Domain imports nothing from the other layers. Application imports domain and its own ports. Adapters implement ports and may import domain and application types. The `api` layer wires use cases to adapters (composition root) and may import all layers.

## Where code goes

| Layer | Holds | Must not import |
|---|---|---|
| `domain` | entities, value objects, pure functions, domain errors | application, adapters, api, any framework, ORM, HTTP client, filesystem |
| `application` | use cases, orchestration, application errors | adapters, api |
| `ports` | abstract interfaces (Python `Protocol` or ABC, TypeScript `interface`) | adapters, api |
| `adapters` | persistence, external clients, parsers, exporters | api |
| `api` | routes or controllers, request and response schemas, auth, dependency wiring | nothing is forbidden; keep it thin |

## Python scaffold for a new context `payments`

```
backend/app/payments/
  __init__.py
  domain/            # models.py, rules.py, errors.py
  application/       # use cases, errors.py
  ports.py           # Protocols the use cases depend on
backend/app/adapters/payments/   # implements ports (repository, client)
backend/app/api/                 # route + schema + dependency wiring
backend/tests/payments/          # mirrors the layers
```

Steps: write domain tests first, then the domain; define the port; write the use case against a fake port; add the adapter with an integration test; wire the route.

## TypeScript scaffold (same shape)

```
src/payments/domain/         src/payments/application/
src/payments/ports.ts
src/adapters/payments/       src/api/
```

Adjust the folder patterns in the enforcement assets if the repo uses a different layout.

## Enforcement

- Python: `import-linter` (`lint-imports`), see `assets/importlinter-contract.toml`.
- TypeScript: `eslint-plugin-boundaries` or `dependency-cruiser`, see the other two assets.
- `eslint-plugin-boundaries` delegates import resolution to `import/resolver`: without a TypeScript resolver, extension-less relative imports become unknown elements and alias imports are silently treated as external, so violations pass. The asset header has the setup.
- Prove enforcement with a negative probe: add one forbidden import (domain importing an adapter), confirm the tool fails, then remove it.
- Run the tool in CI and add it to the repo's Verify commands.
- Indirect imports count in the import-linter contract by default: a domain module importing a helper that imports an adapter is a violation. That is intended.

## Exceptions

If a boundary check fails on a legitimate case, do not add an ignore. Tell the user which import breaks which rule and why, and let them decide. Record an accepted exception as an ADR.
