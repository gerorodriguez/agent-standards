# 0002. Verification is enforced by a Stop hook

- Status: accepted
- Date: 2026-12-02

## Decision

What must hold is enforced by tooling, not prose. A Claude Code `Stop` hook (`hooks/std_verify.py`) runs auto-detected checks (lint, typecheck, tests) on the files changed in the working tree and blocks the stop when one fails. A repo can replace detection with an executable `.agent-verify`. The hook is fail-open and logs every run so the block rate can be measured. Our own skills are linted in CI (`make check`). Three rules shape how the hook behaves:

1. **Block with JSON on stdout, never with exit 2.** On failure the hook prints exactly one `{"decision":"block","reason":"<message>"}` object on stdout and exits 0. Every other path prints nothing, and the hook never writes to stderr. Claude Code documents this exception [V: hooks, exit code output]:

   > for Stop, when stdout is blank and stderr contains "No such file" or "can't open" (any letter case), exit 2 is treated as a NON-blocking error

   Failing tool output (a missing path, Python's `can't open file`) matches that text easily, so exit 2 could fail open without anyone noticing. Stdout is parsed as JSON only when it is exactly one JSON object with nothing around it but whitespace, so nothing else may reach stdout.
2. **The block cap is per turn.** The hook blocks at most 2 times per session and repo by default. It reads `stop_hook_active` from the payload: when it is explicitly `false` (Claude Code is not continuing because of a stop hook, so a new turn started) the count resets to 0; when it is `true` or absent the count keeps going. A failure that pre-dates the agent's work cannot trap it within a turn, and a new turn gets a fresh attempt.
3. **Trust gate.** The hook runs code the repo controls (`.agent-verify`, package scripts, pytest and its config), and a hook runs without a Claude permission prompt. In a freshly cloned repo that would execute its code on every stop. So the hook only runs when the repo has no git remote, or the owner of `origin` (the first remote when there is no `origin`) is trusted: listed in `STD_TRUSTED_OWNERS` (comma-separated), in `<config dir>/trusted-owners` (one per line, `#` comments, case-insensitive), or all repos via `STD_VERIFY_TRUST_ALL=1`. The config dir is `STD_CONFIG_DIR`, else `${XDG_CONFIG_HOME:-~/.config}/agent-standards`. An untrusted repo, or a remote URL the hook cannot parse, is skipped: result `skip`, reason `untrusted_repo`, exit 0. `install.py --trust OWNER` manages the file.

## Context

- Instructions are advisory: "there's no *guarantee* that it'll follow your instructions" for a prompt, `CLAUDE.md` or a skill; a hook is deterministic: "Claude Code applies this every time, no matter what the model decided to do." [V: Claude Code best practices]
- A Stop hook can make Claude keep working: with exit 2 "Claude receives the stderr message as the explanation for why it should continue" [V: Claude Code hooks], subject to the exception above; the JSON form carries the reason on stdout [R: hooks].
- `stop_hook_active` is "true when Claude Code is already continuing as a result of a stop hook" [V: hooks].
- Spotify reports that its verifiers run through the Claude Code stop hook, that an LLM judge vetoes about a quarter of sessions, and that the agent course-corrects about half the time. These are their numbers [S]. We do not rely on them for any threshold.
- Red Hat treats everything in `AGENTS.md` and skills as advisory, and warns that auto-generated context files can hurt, citing ETH Zurich research. I have not verified that research [S].

## Options considered

| Option | Why not (or why not alone) |
| --- | --- |
| Prose rule "run the tests" | Advisory; the failure we want to prevent is the model skipping it. |
| Pre-commit or CI only | Runs after the agent claims it is done. Still recommended for humans; not a substitute inside the session. |
| LLM judge at stop | Costlier and harder to debug. **Proposal:** revisit once `verify.log` shows what deterministic checks miss. |
| Block with exit 2 and stderr | Documented exception can silently turn the block into a non-blocking error. |
| Run in every repo | Bypasses the permission prompt for repo-controlled code. |
| Stop hook with deterministic checks, JSON block, trust gate | Chosen. |

## Consequences

| Effect | Detail |
| --- | --- |
| Good | The agent sees real failing output (last 40 lines per check, 4000 characters in total) and keeps working. Blocking no longer depends on what a failing tool prints. |
| Good | Fail-open: any internal error, missing git or bad input allows the stop, silently. The hook never wedges a session. |
| Good | Pre-existing failures cannot trap the agent: after 2 blocks in a turn the hook allows the stop and logs `cap`. The default of 2 is our judgment, not from a source; tune with `STD_VERIFY_MAX_BLOCKS` and the log. |
| Good | Claude Code adds its own limit: it "overrides a Stop hook after it blocks eight times in a row with no tool call from Claude in between." [V: hooks guide] |
| Cost | In a repo with a git remote, nothing is verified until its owner is trusted. Each skipped run is logged as `untrusted_repo`, and `install.py --check` warns when the trusted-owners file is missing. |
| Cost | The gate reads the remote URL from the repo's own git config. It stops the hook from running code in repos you did not mean to work in; it is not proof of provenance. |
| Cost | Only Claude Code runs the hook. Other agents rely on the `Verify` section of `AGENTS.md`. |
| Cost | A missing tool or missing `node_modules` is `skipped`, not a failure, so a silent pass can hide a missing toolchain. Tools and timeouts are visible in `verify.log`. |
| Cost | Fail-open means a silent stop is not proof of a pass; the `std-verify` skill requires evidence in the final message. |

## Sources

Provenance: **V** = quoted from the page as indexed by context7 on 2026-12-02 (excerpt read, not the live page); **R** = relayed as verified against the hooks docs on 2026-12-02 by the project coordinator, paraphrased here, not re-read by the author; **S** = secondhand, from the project brief, page not re-read; **N** = listed, not consulted.

| Source | Provenance | Used for |
| --- | --- | --- |
| https://code.claude.com/docs/en/best-practices | V | Deterministic versus non-deterministic instructions. |
| https://code.claude.com/docs/en/hooks | V, R | Stop input and `stop_hook_active`; exit 2 routes stderr to Claude; the exit-2 exception quoted in Decision 1 (relayed verbatim); stdout is parsed as JSON only when it is exactly one JSON object; a Stop hook blocks with `{"decision":"block","reason":"..."}` on stdout and exit 0. |
| https://code.claude.com/docs/en/hooks-guide (sibling of the listed hooks page) | V (added by the author) | The eight-consecutive-blocks limit. |
| https://engineering.atspotify.com/2025/12/feedback-loops-background-coding-agents-part-3 | S | Verifiers via the stop hook; judge veto rate; course-correction rate. |
| https://developers.redhat.com/index%2ephp/articles/2026/07/27/standardize-project-context-agentsmd-and-agent-skills | S | Advisory nature of context files; ETH Zurich caution (unverified). |
| https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2 | N | Listed for follow-up; no claim here depends on it. |
