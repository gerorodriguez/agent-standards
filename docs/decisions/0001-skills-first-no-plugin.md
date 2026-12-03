# 0001. Skills first, no plugin

- Status: accepted
- Date: 2026-12-02

## Decision

Skills (the open `SKILL.md` format) are the portable unit of this standard. They are installed by symlink: `make install` links each skill directory under `skills/` (`std-*` and imported skills) into `~/.claude/skills` and, when it exists, `~/.agents/skills`. There is no plugin for now; a plugin wrapper may come later. Instruction files stay short and hand-written: `AGENTS.md` is canonical (at most 100 lines) and `CLAUDE.md` is a one-line `@AGENTS.md` shim.

## Context

NASINI (Python + TypeScript, many repos, different workflows) and Orkia (NestJS + Next.js + Kapso workflows) need one portable standard for agentic work. Three carriers were possible: a plugin, skills, or bigger instruction files.

- Instruction files load into every session and cost context even when unrelated to the task [V: Claude Code costs page].
- Skills load on demand and keep details out of the base context [V].
- OpenAI reports that one big instruction file "failed in predictable ways" [S].
- Claude Code reads `AGENTS.md` directly (v2.1.277 or later) only when no `CLAUDE.md` exists; once a `CLAUDE.md` exists it reads that, so the shim keeps one source of truth [V: Claude Code memory page].

## Consequences

| Effect | Detail |
| --- | --- |
| Good | Skills load only when their trigger matches; the same directory works in `~/.claude/skills` and `~/.agents/skills`. |
| Good | `AGENTS.md` stays an index (about 100 lines [S: OpenAI]; Claude Code's own guidance is under 200 lines per `CLAUDE.md` [V]). Our limit is stricter by choice. |
| Good | Skill size is bounded by `scripts/lint_skills.py` (body warns above 700 and fails above 1000 estimated tokens), well inside Anthropic's "under 500 lines" [V]. |
| Cost | Install is per machine (`make install`); there is no update channel until a plugin or a third-party installer is adopted. |
| Cost | Skills must be self-contained, because the symlink hides the repo around them: each skill carries the operational subset of the profile it needs in its own `references/`. |
| Cost | Our `description` style (`Trigger: ...`, one quoted line) follows the author's skill-creator convention, not the third-person examples on Anthropic's page [V]. Both rely on trigger words for discovery. |
| Cost | Skills are advisory. What must hold is enforced elsewhere: see 0002. |

Later sharing options, neither adopted: `npx skills add <owner>/agent-standards` (third-party CLI; whether it symlinks or copies by default is unverified; set `DO_NOT_TRACK=1` to turn telemetry off [S: project brief]) or a Claude Code plugin wrapper.

Reversal: moving to a plugin later only wraps the same `skills/` directories; nothing here blocks it.

## Sources

Provenance: **V** = quoted from the page as indexed by context7 on 2026-12-02 (I read the excerpt, not the live page); **S** = secondhand, taken from the project brief, page not re-read; **N** = listed for follow-up, not consulted.

| Source | Provenance | Used for |
| --- | --- | --- |
| https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices | V | "Keep the `SKILL.md` body under 500 lines for optimal performance." "Create evaluations BEFORE writing extensive documentation." "Build three scenarios that test these gaps." |
| https://code.claude.com/docs/en/memory | V (added by the author) | "An `AGENTS.md`, and no `CLAUDE.md` or `CLAUDE.local.md` in your working directory or above it" -> Claude reads `AGENTS.md`; with both, "Your `CLAUDE.md` files only"; a `CLAUDE.md` that imports it -> "with `AGENTS.md` included through the import". "target under 200 lines per CLAUDE.md file". |
| https://code.claude.com/docs/en/costs | V (added by the author) | "Skills load on-demand only when invoked, so moving specialized instructions into skills keeps your base context smaller." |
| https://code.claude.com/docs/en/best-practices | V | Instruction types; used in 0002. |
| https://openai.com/index/harness-engineering/ | S | One roughly 100-line `AGENTS.md` as an index; one big file "failed in predictable ways"; knowledge lives in repo `docs/`. |
| https://developers.redhat.com/index%2ephp/articles/2026/07/27/standardize-project-context-agentsmd-and-agent-skills | S | Pairing `AGENTS.md` with skills; everything in them is advisory. |
| https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills | N | Background on the skills design; no claim here depends on it. |
| https://learn.chatgpt.com/docs/agent-configuration/agents-md | N | `AGENTS.md` format in another agent; no claim here depends on it. |
| https://devblogs.microsoft.com/frontier-engineering/ai-assisted-development-agents-skills-copilot-cli/ | N | Another team's use of agents and skills; no claim here depends on it. |
