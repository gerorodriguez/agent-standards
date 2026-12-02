#!/usr/bin/env python3
"""Bootstrap the agent contract in a repo (stdlib only).

Usage: bootstrap_repo.py REPO_PATH [--profile nasini|orkia|auto] [--dry-run] [--force]

Renders templates/AGENTS.md.tmpl into AGENTS.md (stack and verification commands
come from hooks/std_verify.py), writes the one-line CLAUDE.md shim, adds missing
shims next to nested AGENTS.md files and copies the PR template when absent.
Never overwrites an existing file unless --force (the PR template is never
overwritten).
"""

from __future__ import annotations

import argparse
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path
from string import Template

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "hooks"))

import std_verify  # noqa: E402

MAX_LINES = 100
SHIM = "@AGENTS.md\n"
NASINI_OWNER = "nasini-organization"
REMOTE_RE = re.compile(r"[:/]([^/:]+)/([^/]+?)(?:\.git)?/?$")


class BootstrapError(Exception):
    def __init__(self, message: str, code: int = 1) -> None:
        super().__init__(message)
        self.code = code


def _git(repo: Path, *args: str) -> str:
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), *args], capture_output=True, text=True, stdin=subprocess.DEVNULL
        )
    except OSError:
        return ""
    return proc.stdout.strip() if proc.returncode == 0 else ""


def remote_owner_and_name(repo: Path) -> tuple[str, str] | None:
    remotes = _git(repo, "remote").split()
    if not remotes:
        return None
    name = "origin" if "origin" in remotes else remotes[0]
    match = REMOTE_RE.search(_git(repo, "remote", "get-url", name))
    return (match.group(1), match.group(2)) if match else None


def project_name(repo: Path) -> str:
    """The repo name from the git remote; the directory name is only a fallback.

    A worktree or scratch checkout often sits in a directory with an unrelated name.
    """
    remote = remote_owner_and_name(repo)
    return remote[1] if remote else repo.name


def resolve_profile(repo: Path, requested: str) -> str:
    if requested != "auto":
        return requested
    remote = remote_owner_and_name(repo)
    owner, name = remote if remote else ("", repo.name)
    if owner.lower() == NASINI_OWNER:
        return "nasini"
    if name.lower().startswith("orkia"):
        return "orkia"
    raise BootstrapError(
        "cannot detect the profile (remote owner is not 'nasini-organization' and the repo name "
        "does not start with 'orkia'); pass --profile nasini|orkia",
        code=2,
    )


def detect_stack(repo: Path) -> tuple[str, str]:
    """Return (stacks text, verification commands text) from the files in the repo."""
    stacks: list[str] = []
    commands: list[str] = []
    for root, kinds in sorted(std_verify.discover_roots(repo).items()):
        rel = os.path.relpath(root, repo)
        where = "" if rel == "." else f" ({rel}/)"
        if "python" in kinds:
            stacks.append(f"Python{where}")
        if "node" in kinds:
            stacks.append(f"{'TypeScript' if (root / 'tsconfig.json').is_file() else 'JavaScript'}{where}")
        if "terraform" in kinds:
            stacks.append(f"Terraform{where}")
        for check in std_verify.detect_checks(root, require_deps=False):
            command = shlex.join(check.argv)
            line = command if rel == "." else f"cd {shlex.quote(rel)} && {command}"
            if line not in commands:
                commands.append(line)
    return (
        ", ".join(stacks) or "Not detected: fill in",
        "\n".join(commands) or "# No verification detected: fill in the exact commands",
    )


class Summary:
    def __init__(self, repo: Path, dry_run: bool) -> None:
        self.repo = repo
        self.dry_run = dry_run
        self.created: list[str] = []
        self.skipped: list[str] = []

    def write(self, path: Path, content: str, force: bool = False, overwrite_allowed: bool = True) -> None:
        rel = str(path.relative_to(self.repo))
        exists = path.exists()
        if exists and not (force and overwrite_allowed):
            self.skipped.append(f"{rel} (already exists)")
            return
        verb = "overwrite" if exists else "create"
        self.created.append(f"{rel}" + (" (overwritten)" if exists else ""))
        if not self.dry_run:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        print(f"{'would ' if self.dry_run else ''}{verb:<9} {rel}")

    def report(self) -> None:
        for item in self.skipped:
            print(f"skipped    {item}")
        label = "would create" if self.dry_run else "created"
        print(f"bootstrap: {len(self.created)} {label}, {len(self.skipped)} skipped")


def nested_agents_dirs(repo: Path) -> list[Path]:
    found = []
    for dirpath, dirnames, filenames in os.walk(repo):
        dirnames[:] = sorted(d for d in dirnames if d not in std_verify.IGNORED_DIRS)
        path = Path(dirpath)
        if path != repo and "AGENTS.md" in filenames and "CLAUDE.md" not in filenames:
            found.append(path)
    return found


def bootstrap(repo: Path, profile: str, dry_run: bool, force: bool) -> int:
    template_path = REPO / "templates" / "AGENTS.md.tmpl"
    if not template_path.is_file():
        raise BootstrapError(f"{template_path} not found")
    summary = Summary(repo, dry_run)

    agents = repo / "AGENTS.md"
    stacks, verify = detect_stack(repo)
    if not agents.exists() or force:
        rendered = Template(template_path.read_text(encoding="utf-8")).safe_substitute(
            project=project_name(repo), profile=profile, stacks=stacks, verify_commands=verify
        )
        lines = len(rendered.splitlines())
        if lines > MAX_LINES:
            raise BootstrapError(f"rendered AGENTS.md has {lines} lines (max {MAX_LINES}); nothing written")
        summary.write(agents, rendered, force=force)
    else:
        summary.skipped.append("AGENTS.md (already exists)")

    summary.write(repo / "CLAUDE.md", SHIM, force=force)
    for directory in nested_agents_dirs(repo):
        summary.write(directory / "CLAUDE.md", SHIM)

    pr_source = REPO / "templates" / f"pull_request_template.{profile}.md"
    pr_target = repo / ".github" / "pull_request_template.md"
    if pr_source.is_file():
        summary.write(pr_target, pr_source.read_text(encoding="utf-8"), overwrite_allowed=False)
    else:
        summary.skipped.append(f".github/pull_request_template.md (no template for profile {profile})")

    print(f"profile    {profile}")
    print(f"stack      {stacks}")
    summary.report()
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Bootstrap AGENTS.md, CLAUDE.md shims and the PR template.")
    parser.add_argument("repo", help="path of the repo to bootstrap")
    parser.add_argument("--profile", choices=["nasini", "orkia", "auto"], default="auto")
    parser.add_argument("--dry-run", action="store_true", help="print the plan, write nothing")
    parser.add_argument("--force", action="store_true", help="overwrite AGENTS.md and CLAUDE.md if present")
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve()
    try:
        if not repo.is_dir():
            raise BootstrapError(f"{repo} is not a directory")
        return bootstrap(repo, resolve_profile(repo, args.profile), args.dry_run, args.force)
    except BootstrapError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return exc.code


if __name__ == "__main__":
    sys.exit(main())
