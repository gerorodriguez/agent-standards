# NASINI: commits, branches, PRs

Snapshot of 2026-12-02. Repos differ; follow the model of the repo you are in.

## Commit message

- Format: `type(scope): subject (KEY-123)`, with standard Conventional Commits types (`feat`, `fix`, `chore`, `refactor`, `docs`, `perf`, `test`, `ci`).
- Language: English for new commits. History is mixed; do not rewrite it.
- Ticket: the Linear key in parentheses at the end. `NO-###` is seen in the OMS repos; the team key `NAS` is being set up. If you do not know the ticket, ask; do not invent one.
- Where Husky + commitlint exist (OMS-Frontend), the hook rejects bad messages; read its config before committing.

## Branch

- Name: `type/ticket-slug`, for example `fix/no-123-empty-upload`.
- The branch model varies per repo:

| Repo | Model |
|---|---|
| app-conciliaciones | feature -> `main`, merge commits |
| OMS-Backend | feature -> `staging`; release PR `staging` -> `main`; hotfix PRs to `main` and `staging` |
| api-aune | feature -> PR to `develop`; QA by merging the feature into `test`; release PR `develop` -> `main` (see below) |

- Open the PR against the branch the repo's model names. If the repo is not listed, read its README or ask.
- The org is on GitHub Free: no branch protection. Never push to `main`, `staging`, `develop` or `test` yourself; the one exception is the api-aune QA merge below.

### api-aune (from its `CLAUDE.md`, read 2026-12-03)

- Branch `feature/<issue>-<slug>` or `fix/<issue>-<slug>` from `develop`; open the PR against `develop` right away and keep it open.
- QA: merge the feature branch into `test` directly (`git checkout test && git merge <branch> && git push`). `test` never gets a PR. Do this only when the user asks for the QA merge or deploy to `test`.
- Merge the open PR into `develop` after QA (the user merges). Release is a PR from `develop` into `main`.
- Hotfix: `hotfix/<issue>-<slug>` from `main`, PR into `main`, then back-merge into `develop` and `test`.
- Merging deploys nothing: deploys are a manual `workflow_dispatch`. Run one only when asked.

## PR body

Use `.github/pull_request_template.md` if present; otherwise this shape:

```
## Summary
<what changes and why, one or two sentences; cite KEY-123>

## What changes
## Why
## Validation
<exact commands run and their result>

## Risks and rollback
```

- Cite tickets and evidence (command output), not assurances.
- Keep one concern per PR; split unrelated work.
