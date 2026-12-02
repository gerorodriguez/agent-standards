# Constitution

Universal rules for every repo that adopts these standards. Tooling enforces what it can (Stop hook, lint, CI); the rest is advisory.

## 1. Agent contract
- Keep `AGENTS.md` canonical, hand-written and at most 100 lines; use it as an index, not a manual.
- Add a `CLAUDE.md` containing only `@AGENTS.md` in EVERY directory that has an `AGENTS.md`.
- Declare `Standards profile: nasini|orkia` in the root `AGENTS.md`.
- Never generate context files with `/init` or similar tools.

## 2. Verification
- List the exact verify commands in a `Verify` section of `AGENTS.md`.
- Finish only with evidence (command output), never "should work".
- Never edit, skip or disable the check that judges you (tests, lint, hooks, CI).
- Report pre-existing failures; do not fix or absorb them silently.

## 3. Git
- Write Conventional Commits: `type(scope): subject`. Name branches `type/ticket-slug`.
- Never commit to `main` or any protected branch; follow the branch model the repo declares.
- Never commit, push, open a PR or deploy unless the user asked.
- Never use `--no-verify`. Never add AI attribution trailers.
- Keep one concern per commit and per PR.

## 4. Architecture
- Point dependencies inward: domain <- application <- adapters/api.
- Keep the domain free of framework and IO imports.
- Enforce boundaries with a tool (import-linter, eslint-plugin-boundaries, dependency-cruiser), not prose.

## 5. Tests
- Test behavior first, integrate at the edges, mock no internal collaborators.
- Add one regression test per real bug.
- Write tests before the implementation when feasible. See `testing-pragmatico`.

## 6. Knowledge in the repo
- Record decisions as ADRs in `docs/decisions/`.
- Link tickets in commits and PRs.
- Copy into the repo what an agent needs: anything only in Slack or Linear is invisible to it.

## 7. Safety
- Run destructive actions (writes to shared DB data, deploys, secrets, production data) only on explicit request.
- Never print or commit secrets; commit `.env.example` only.

## 8. Language
- Write identifiers, comments and docs in English unless the profile says otherwise.
- Follow the profile for the commit-message language.

## 9. Ownership
- Give every skill and rule an owner.
- Turn a recurring review comment into a lint rule or a skill.
- Create a skill only from an observed failure; validate it with at least 3 eval scenarios against a no-skill baseline.
