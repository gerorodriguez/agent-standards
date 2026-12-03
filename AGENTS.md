# agent-standards

Standards profile: none (this repo defines the profiles).

Shared agent standard for NASINI and Orkia: constitution, profiles, `std-*` skills, a Stop hook, install and bootstrap scripts. Rules here apply to work ON this repo.

## Verify

- `make check` runs the skill lint (`scripts/lint_skills.py`) and the test suite (`python3 -m unittest discover -s tests -q`). Run it before finishing and report the output.
- Never edit, skip or loosen a lint rule or test to get a pass. A new rule or limit needs its own commit and a reason.

## Where things go

| Change | Where |
| --- | --- |
| Universal rule | `core/constitution.md` (60 lines or fewer) |
| Org or stack fact | `profiles/` (mark proposals as proposals) |
| Skill behavior | `skills/std-*/SKILL.md`; detail in its `references/` and `assets/` |
| Scenarios for a skill | `evals/<skill>.md` (at least 3) |
| Decision | new ADR in `docs/decisions/` |
| Per-repo state | `docs/rollout.md` (dated snapshot) |

## Hard rules

- Hand-write context files. Do not generate them with `/init`.
- Keep `AGENTS.md` at 60 lines or fewer here (100 is the org limit), `README.md` at 80, skill bodies under the token budget the lint enforces.
- Make skills self-contained: no paths outside the skill's own directory.
- Write each `std-*` skill `description` as one quoted line starting with `Trigger:`. Imported skills (`testing-pragmatico`) stay as authored: do not edit, translate or reformat them.
- Change a skill only through a PR that adds or updates eval scenarios. Say plainly what is unproven: only a smoke run (2026-12-02, haiku, n=1, `evals/results/2026-12-02-haiku.md`) exists.
- State only verified facts about NASINI or Orkia. Cite the source file or label it a proposal. Check tool syntax (import-linter, eslint-plugin-boundaries, dependency-cruiser) against its docs or mark the asset `UNVERIFIED TEMPLATE`.
- Keep `hooks/std_verify.py` fail-open and always exit 0: it blocks only by printing one `{"decision":"block",...}` JSON object on stdout (never exit 2, never stderr), and an internal error stays silent.
- Keep its trust gate: no checks run in a repo with an untrusted remote owner (ADR 0002).
- Test behavior through the real scripts with temp dirs and stub executables (see `tests/`). Mock no internal collaborator.
- Do not touch `~/.claude`, push or open a PR unless the user asked. `make install` changes `~/.claude`: run it only on request.

## Conventions

- Conventional Commits, one work unit per commit (code with its tests, docs with the change they explain). No AI attribution trailers.
- English only, no emojis, in code, docs, skills and commit messages.
- Branch as `type/slug`. Never commit to `main` unless the user asked.

## Docs

| Topic | Where |
| --- | --- |
| Why the design is this way | `docs/decisions/` |
| How to run evals | `evals/README.md` |
| Install, layout, sharing | `README.md` |
