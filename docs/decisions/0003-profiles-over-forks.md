# 0003. One constitution, profiles instead of forks

- Status: accepted
- Date: 2026-12-02

## Decision

The standard has three layers, and none of them is a fork of another:

1. `core/constitution.md`: universal rules, at most 60 lines.
2. Org profiles: `profiles/nasini.md` and `profiles/orkia.md`. Facts and rules for that org: language, ticket format, branch models, PR template, verify commands.
3. Stack profiles: `profiles/stacks/python.md` and `profiles/stacks/typescript.md`.

Skills stay generic. Each skill that needs profile data carries the small operational subset it needs in its own `references/` (for example `std-commits-prs/references/profile-orkia.md`) and detects the profile from the repo: the `Standards profile:` line in `AGENTS.md`, else the git remote owner, else the repo name.

## Context

NASINI and Orkia differ on facts that matter to an agent:

| Topic | NASINI | Orkia |
| --- | --- | --- |
| Commit language | English for new commits (history mixed) | Spanish |
| Ticket | `(KEY-123)` Linear key (`NO-###` seen; `NAS` being set up) | `ORK-NN` |
| Branch model | Differs per repo and is not unified | `type/ork-NN-slug` into `main` |
| CI | Self-hosted runners, reusable workflows for deploy and terraform | `.github/workflows/ci.yml` (lint, build, test per package); `make ci` locally |

Per-org copies of every skill would drift. One merged instruction file would grow without bound; OpenAI reports that a single large file "failed in predictable ways" and keeps knowledge in repo `docs/` behind a roughly 100-line `AGENTS.md` index [S].

## Consequences

| Effect | Detail |
| --- | --- |
| Good | A third org later adds one profile file and one reference per skill. No skill is forked. |
| Good | Profiles record facts with a snapshot date and label proposals, so an agent can tell a rule from an idea. |
| Good | NASINI's branch models are recorded per repo, not unified by decree. |
| Cost | Duplication: `profiles/*.md` and `skills/*/references/profile-*.md` hold overlapping facts because skills must be self-contained when symlinked. There is no automated drift check yet. **Proposal:** add one to `scripts/lint_skills.py`. |
| Cost | Profile facts age. `docs/rollout.md` is a dated snapshot; refresh it when a repo is bootstrapped. |
| Cost | A repo that fits neither profile makes the skills ask which one to use instead of guessing. |
| Note | Everything in profiles and skills is advisory, as Red Hat also notes [S]; enforcement is the job of the hook and CI (0002). |

## Sources

Provenance: **V** = quoted from the page as indexed by context7 on 2026-12-02 (excerpt read, not the live page); **S** = secondhand, from the project brief, page not re-read; **N** = listed, not consulted. Facts about NASINI and Orkia come from repo surveys on 2026-12-02 and from reading `orkia-admin` directly; they are not web sources.

| Source | Provenance | Used for |
| --- | --- | --- |
| https://openai.com/index/harness-engineering/ | S | A single large instruction file failed; short index plus repo `docs/`. |
| https://developers.redhat.com/index%2ephp/articles/2026/07/27/standardize-project-context-agentsmd-and-agent-skills | S | Context files and skills are advisory. |
| https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices | V | "`SKILL.md` serves as an overview that points Claude to detailed materials as needed, like a table of contents in an onboarding guide." Basis for per-skill `references/`. |
| https://devblogs.microsoft.com/frontier-engineering/ai-assisted-development-agents-skills-copilot-cli/ | N | Listed for follow-up; no claim here depends on it. |
| https://learn.chatgpt.com/docs/agent-configuration/agents-md | N | Listed for follow-up; no claim here depends on it. |
