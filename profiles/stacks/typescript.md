# Stack profile: typescript

Conventions for TypeScript repos (Node backends and Vite/Next frontends). Items marked **Proposal** are not adopted anywhere yet.

## Tooling

| Concern | Convention |
| --- | --- |
| Lint | `eslint` with a flat config (`eslint.config.*`); expose it as the `lint` script. |
| Typecheck | **Proposal:** add a `typecheck` script (`tsc --noEmit`). Orkia has none in either package; OMS-Frontend uses `tsc -b`. |
| Tests | `vitest` or `jest` as the `test` script. Orkia backend uses Jest; Orkia frontend has no tests. |
| Boundaries | **Proposal:** `eslint-plugin-boundaries` or `dependency-cruiser`; templates in `skills/std-architecture/assets/`. |
| Commits | `commitlint` (with Husky) where present, e.g. OMS-Frontend. |

## Verify

Run the repo's scripts in this order: `lint`, `typecheck`, `test`. Use the package manager its lockfile implies (`pnpm-lock.yaml`, `yarn.lock`, else npm).

```sh
npm run lint
npm run typecheck   # once the script exists
npm test
```

`build` is a separate gate where the repo requires it (Orkia: `make ci`; app-conciliaciones frontend: `npm run build`).

The Stop hook (`hooks/std_verify.py`) runs `lint`, `typecheck`, then `test` when the scripts exist. With no `typecheck` script it runs `node_modules/.bin/tsc --noEmit` if `tsconfig.json` and `tsc` exist. It never runs `build`, and it skips the root when `node_modules` is missing.

## Rules

- **Proposal:** enable `strict` in `tsconfig.json` for new packages (Orkia frontend has it on; Orkia backend sets only `strictNullChecks` and `strictBindCallApply`).
- Keep domain code free of framework imports (`@nestjs/*`, React, ORM clients).
- Treat a failing `typecheck` like a failing test: fix the types, do not cast around them.
