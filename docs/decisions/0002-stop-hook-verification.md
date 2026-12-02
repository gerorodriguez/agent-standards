# 0002. Verification is enforced by a Stop hook

- Status: accepted
- Date: 2026-12-02

## Decision

What must hold is enforced by tooling, not prose. A Claude Code `Stop` hook (`hooks/std_verify.py`) runs auto-detected checks (lint, typecheck, tests) on the files changed in the working tree and blocks the stop when one fails. A repo can replace detection with an executable `.agent-verify`. The hook is fail-open, blocks at most 2 times per session and repo by default, and logs every run so the block rate can be measured. Our own skills are linted in CI (`make check`).

## Context

- Instructions are advisory: "there's no *guarantee* that it'll follow your instructions" for a prompt, `CLAUDE.md` or a skill; a hook is deterministic: "Claude Code applies this every time, no matter what the model decided to do." [V: Claude Code best practices]
- A Stop hook that exits 2 makes Claude keep working: "Claude receives the stderr message as the explanation for why it should continue." [V: Claude Code hooks]
- Spotify reports that its verifiers run through the Claude Code stop hook, that an LLM judge vetoes about a quarter of sessions, and that the agent course-corrects about half the time. These are their numbers [S]. We do not rely on them for any threshold.
- Red Hat treats everything in `AGENTS.md` and skills as advisory, and warns that auto-generated context files can hurt, citing ETH Zurich research. I have not verified that research [S].

## Options considered

| Option | Why not (or why not alone) |
| --- | --- |
| Prose rule "run the tests" | Advisory; the failure we want to prevent is the model skipping it. |
| Pre-commit or CI only | Runs after the agent claims it is done. Still recommended for humans; not a substitute inside the session. |
| LLM judge at stop | Costlier and harder to debug. **Proposal:** revisit once `verify.log` shows what deterministic checks miss. |
| Stop hook with deterministic checks | Chosen. |

## Consequences

| Effect | Detail |
| --- | --- |
| Good | The agent sees real failing output (last 40 lines per check, 4000 characters in total) and keeps working. |
| Good | Fail-open: any internal error, missing git or bad input allows the stop. The hook never wedges a session. |
| Good | Pre-existing failures cannot trap the agent: after 2 blocks the hook allows the stop and logs `cap`. The default of 2 is our judgment, not from a source; tune with `STD_VERIFY_MAX_BLOCKS` and the log. |
| Good | Claude Code adds its own limit: it "overrides a Stop hook after it blocks eight times in a row with no tool call from Claude in between." [V: hooks guide] |
| Cost | Only Claude Code runs it. Other agents rely on the `Verify` section of `AGENTS.md`. |
| Cost | A missing tool or missing `node_modules` is `skipped`, not a failure, so a silent pass can hide a missing toolchain. Tools and timeouts are visible in `verify.log`. |
| Cost | Fail-open means a silent stop is not proof of a pass; the `std-verify` skill requires evidence in the final message. |
| Risk | Claude Code treats exit 2 as non-blocking "when stdout is blank and stderr contains `No such file` or `can't open` in any letter case" [V: hooks, exit code output]. The hook writes only to stderr, so a failing check whose output contains that text may not block. Found while writing this ADR; not yet handled in `std_verify.py`. The documented alternative is `decision: "block"` JSON on stdout with exit 0. |

## Sources

Provenance: **V** = quoted from the page as indexed by context7 on 2026-12-02 (excerpt read, not the live page); **S** = secondhand, from the project brief, page not re-read; **N** = listed, not consulted.

| Source | Provenance | Used for |
| --- | --- | --- |
| https://code.claude.com/docs/en/best-practices | V | Deterministic versus non-deterministic instructions. |
| https://code.claude.com/docs/en/hooks | V | Stop input (`stop_hook_active` is "true when Claude Code is already continuing as a result of a stop hook"); exit 2 routes stderr to Claude; the missing-script exception above. |
| https://code.claude.com/docs/en/hooks-guide (sibling of the listed hooks page) | V (added by the author) | The eight-consecutive-blocks limit. |
| https://engineering.atspotify.com/2025/12/feedback-loops-background-coding-agents-part-3 | S | Verifiers via the stop hook; judge veto rate; course-correction rate. |
| https://developers.redhat.com/index%2ephp/articles/2026/07/27/standardize-project-context-agentsmd-and-agent-skills | S | Advisory nature of context files; ETH Zurich caution (unverified). |
| https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2 | N | Listed for follow-up; no claim here depends on it. |
