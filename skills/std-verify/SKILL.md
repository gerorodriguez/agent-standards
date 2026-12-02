---
name: std-verify
description: "Trigger: verify, lint, done, finished, ready, is it working, check, make check, CI red, tests failing, std-verify blocked, .agent-verify. Run checks, fix root causes, never bypass, report evidence."
license: Apache-2.0
metadata:
  author: "gerorodriguez"
  version: "1.0"
---

## Activation Contract

Use before declaring work done, when the Stop hook prints `std-verify: N check(s) failed`, or when asked to set up or explain verification.

Use it before answering any "is it done/finished/ready/working?" question.

## Hard Rules

- Finish only with evidence: the commands you ran and their real output. Never write "should work".
- Fix the root cause. Never edit, skip, delete or weaken the check that fails (test, lint rule, config, hook).
- Never bypass: no `STD_VERIFY=off`, no `STD_VERIFY_TRUST_ALL`, no edits to the trusted-owners list, no `--no-verify`, no blanket `noqa` or `eslint-disable`.
- Report failures you did not cause as pre-existing; do not absorb them silently.
- Declare verification in the repo, not in chat.

## Decision Gates

| Situation | Action |
|---|---|
| Failure in a file you changed | Fix it, rerun the same command |
| Failure outside your diff | Report it with command and output; fix only if asked |
| Check `skipped` (tool missing) or `timeout` | Not a failure; say so and run it by hand if you can |
| Hook blocked twice (cap) | Stop is allowed; still report what fails |
| Hook silent in a repo with a remote (`untrusted_repo` in `verify.log`) | Run the Verify commands yourself; tell the user to run `install.py --trust OWNER` |
| No verification declared | Add a `Verify` section to `AGENTS.md`; add `.agent-verify` from `assets/agent-verify.sh` if the defaults do not fit |

## Execution Steps

1. Read the `Verify` section of `AGENTS.md` and run those commands.
2. On a hook block, read the reason's header (`block k/cap`) and each `--- root: check (exit N)` section; rerun that exact command.
3. Fix the cause, rerun until green, then rerun everything once.
4. Compare failures with your diff to separate yours from pre-existing ones.

## Output Contract

Final message lists each command, its exit status and the key output lines; then pre-existing failures, then skipped or timed-out checks. State what you could not run and why.

## References

- `references/hook-behavior.md` — what the Stop hook detects, when it blocks, env vars, log.
- `assets/agent-verify.sh` — `.agent-verify` override template.
