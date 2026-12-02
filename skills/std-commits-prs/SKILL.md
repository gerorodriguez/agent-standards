---
name: std-commits-prs
description: "Trigger: commit, push, branch, PR, pull request, conventional commit, ticket. Apply the NASINI or Orkia git rules to messages, branch names and PR bodies."
license: Apache-2.0
metadata:
  author: "gerorodriguez"
  version: "1.0"
---

## Activation Contract

Use when the user asks to commit, push, name a branch, or write a PR title or body. Do none of these on your own initiative.

## Hard Rules

- Never commit, push, open a PR or deploy unless the user asked.
- Never commit to `main` or a protected branch; never use `--no-verify`.
- Add no AI attribution: no `Co-Authored-By`, no "Generated with" lines.
- Write `type(scope): subject`. One concern per commit and per PR.
- Never merge a PR; the user merges.

## Decision Gates

| Signal (first match wins) | Profile |
|---|---|
| `Standards profile:` line in `AGENTS.md` | that profile |
| git remote owner `nasini-organization` | nasini |
| repo name starts with `orkia` | orkia |
| none | ask the user which profile |

## Execution Steps

1. Detect the profile with the gate; read its reference for language, ticket suffix, branch name and PR body.
2. Run `git status` and `git branch --show-current`. On `main` or a protected branch: if the user asked for a commit and the ticket is known, create `type/ticket-slug` (Orkia: lowercase `type/ork-NN-slug`) and commit there; if the ticket is missing, ask for it. Never commit on the protected branch itself.
3. Run the Verify commands from `AGENTS.md` (skill `std-verify`) before committing.
4. Stage one concern at a time; split unrelated changes into separate commits. Add the ticket suffix only to commits that belong to that ticket; an unrelated commit (a dependency bump, a reformat) gets none.
5. Write the message as the profile says. For a PR, draft the title and body from the repo's PR template first, citing tickets and command output; only then ask about push access or report a failed push.

## Output Contract

Return the detected profile, branch name, each commit message, and for a PR the title and body. List the verify commands run with their result. State plainly which git actions were not done because the user did not ask.

## References

- `references/profile-nasini.md` — NASINI language, ticket suffix, branch models, PR body.
- `references/profile-orkia.md` — Orkia language, ticket format, branches, PR template, repo rules.
