# agent-standards

One shared, portable standard for agentic work at NASINI and Orkia: a constitution, org and stack profiles, four `std-*` skills plus the imported `testing-pragmatico`, and a Stop hook that enforces verification.

## What and why

- Rules that must hold are enforced by tooling (Stop hook, lint in CI), not prose.
- Skills (open `SKILL.md` format) carry the how-to; instruction files stay at 100 lines or fewer.
- One constitution plus per-org profiles. Profiles hold facts and rules, not forks.
- The reasoning is in `docs/decisions/` (ADRs 0001 to 0003).

## Install

```sh
make install                          # link skills and hook into ~/.claude, register the Stop hook
python3 scripts/install.py --check    # status table; exit 0 only if everything is in place
python3 scripts/install.py --trust nasini-organization   # let the hook verify repos owned by this org
python3 scripts/install.py --dry-run  # print the plan, change nothing
make uninstall                        # remove only what points into this repo
```

`make install` links every `skills/<name>` that holds a `SKILL.md` (the four `std-*` skills and `testing-pragmatico`) into `~/.claude/skills` (and `~/.agents/skills` if it exists), links `hooks/std_verify.py` into `~/.claude/hooks`, and appends a `Stop` group to `~/.claude/settings.json` after a timestamped backup. It never touches existing hooks, is idempotent, and refuses to replace a real directory (move it away first). Needs Python 3.12 and git; scripts use the stdlib only.

## Use

- Bootstrap a repo: `python3 scripts/bootstrap_repo.py <repo> --profile nasini|orkia --dry-run`; drop `--dry-run` to write.
- The hook blocks by printing `{"decision":"block","reason":...}` on stdout and exiting 0 (never exit 2). It allows at most 2 blocks per turn; a new turn (`stop_hook_active` false) starts a fresh count.
- Trust gate: the hook runs repo-controlled code (`.agent-verify`, package scripts, pytest) without a permission prompt, so it only verifies repos with no git remote or whose `origin` owner is trusted. Nobody is trusted by default: add owners with `install.py --trust OWNER`, the `STD_TRUSTED_OWNERS` env var or `~/.config/agent-standards/trusted-owners`. `--check` lists them and warns when none are set.
- Opt out of the hook: `STD_VERIFY=off`. Tune: `STD_VERIFY_MAX_BLOCKS` (default 2), `STD_VERIFY_CHECK_TIMEOUT` (default 240 s).
- Every hook run is logged to `verify.log` under `${XDG_STATE_HOME:-~/.local/state}/agent-standards` (or `STD_STATE_DIR`).
- Replace auto-detected checks with an executable `.agent-verify` (template in `skills/std-verify/assets/`).

## Layout

| Path | Holds |
| --- | --- |
| `AGENTS.md`, `CLAUDE.md` | Rules for working on this repo; `CLAUDE.md` is the `@AGENTS.md` shim |
| `core/constitution.md` | Universal rules, 60 lines or fewer |
| `profiles/` | `nasini.md`, `orkia.md`, `stacks/python.md`, `stacks/typescript.md` |
| `skills/` | `std-commits-prs`, `std-verify`, `std-architecture`, `std-bootstrap-repo`; plus `testing-pragmatico`, imported and kept as authored (the user owns it; the lint checks its structure only) |
| `hooks/std_verify.py` | The Stop hook; also importable (`detect_checks`) |
| `scripts/` | `install.py`, `lint_skills.py`, `bootstrap_repo.py` |
| `templates/` | AGENTS.md template, CLAUDE.md shim, PR templates per profile |
| `evals/` | Scenarios per skill, plus a smoke-run report in `results/` |
| `docs/` | ADRs in `decisions/`, per-repo backlog in `rollout.md` |
| `tests/` | `unittest` suites |

## Evolve a skill

1. Start from an observed failure, not a guess.
2. Write or extend at least 3 scenarios in `evals/<skill>.md`; run them without the skill first (`evals/README.md`).
3. Make the smallest change to `skills/std-<name>/SKILL.md`; put detail in `references/` and `assets/`. Imported skills stay as authored.
4. Run `make check` (lints the skills, runs the tests).
5. Open a PR that includes the eval observations.

## Share later

Not set up. Options: `npx skills add <owner>/agent-standards` (third-party CLI; whether it symlinks or copies by default is unverified; set `DO_NOT_TRACK=1` to turn telemetry off) or a plugin wrapper around `skills/`. After a move to the `nasini-organization` org, switch the runner in `.github/workflows/validate.yml` to `["self-hosted","nasini"]`.

## Known limitations

- One smoke run exists (2026-12-02, haiku, n=1, [results](evals/results/2026-12-02-haiku.md)); skill behavior is only weakly evidenced, and std-verify and std-architecture auto-triggered in 1 of 4 and 2 of 4 scenarios. The description fixes made afterwards have not been re-run.
- The Stop hook runs only in Claude Code and fails open. Other agents rely on `AGENTS.md`.
- Until an owner is trusted, the hook skips repos that have a git remote (`verify.log` shows `untrusted_repo`).
- Profiles are a snapshot of 2026-12-02 and will age.
- Open gaps in NASINI repos: no typing tool, no shared lint or test CI template.
