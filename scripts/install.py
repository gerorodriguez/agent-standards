#!/usr/bin/env python3
"""Install agent-standards into a Claude Code home (idempotent, stdlib only).

Links every skills/<name> directory that holds a SKILL.md (std-* skills and imported
skills alike) into <home>/.claude/skills (and into
<home>/.agents/skills when that directory exists), links the Stop hook into
<home>/.claude/hooks and registers it in <home>/.claude/settings.json without
touching anything else. `--trust OWNER` (repeatable) adds git remote owners to
<home>/.config/agent-standards/trusted-owners: the Stop hook only verifies repos
with no remote or whose remote owner is listed there (or in STD_TRUSTED_OWNERS).
When --home is not given and XDG_CONFIG_HOME is set, that directory is used.

Usage: install.py [--dry-run] [--check] [--uninstall] [--home PATH] [--no-agents-dir]
                  [--trust OWNER ...]
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import re
import shutil
import stat
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
REPO_REAL = Path(os.path.realpath(REPO))
HOOK_NAME = "std_verify.py"
HOOK_COMMAND = 'python3 "$HOME/.claude/hooks/std_verify.py"'
HOOK_GROUP = {"hooks": [{"type": "command", "command": HOOK_COMMAND, "timeout": 600}]}
OWNER_RE = re.compile(r"[A-Za-z0-9._-]+")


class InstallError(Exception):
    pass


@dataclass(frozen=True)
class Link:
    label: str
    target: Path
    source: Path


def plan_links(home: Path, include_agents: bool) -> list[Link]:
    links: list[Link] = []
    skills_dir = REPO / "skills"
    skills = sorted(p for p in skills_dir.iterdir() if (p / "SKILL.md").is_file()) if skills_dir.is_dir() else []
    dirs = [home / ".claude" / "skills"]
    if include_agents:
        dirs.append(home / ".agents" / "skills")
    for directory in dirs:
        for skill in skills:
            links.append(Link(f"skill {skill.name} in {directory.relative_to(home)}", directory / skill.name, skill))
    links.append(Link("hook link", home / ".claude" / "hooks" / HOOK_NAME, REPO / "hooks" / HOOK_NAME))
    return links


def link_state(link: Link) -> str:
    """linked | missing | conflict"""
    if link.target.is_symlink():
        same = os.path.realpath(link.target) == os.path.realpath(link.source)
        return "linked" if same else "conflict"
    return "conflict" if link.target.exists() else "missing"


def points_into_repo(path: Path) -> bool:
    if not path.is_symlink():
        return False
    resolved = Path(os.path.realpath(path))
    return resolved == REPO_REAL or REPO_REAL in resolved.parents


# --------------------------------------------------------------------------
# settings.json
# --------------------------------------------------------------------------


@dataclass
class Settings:
    path: Path
    data: dict
    indent: str
    existed: bool


def load_settings(path: Path) -> Settings:
    if not path.exists():
        return Settings(path, {}, "  ", False)
    text = path.read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise InstallError(f"{path}: invalid JSON, refusing to touch it ({exc})") from exc
    if not isinstance(data, dict):
        raise InstallError(f"{path}: top-level JSON value is not an object, refusing to touch it")
    match = re.search(r"^([ \t]+)\S", text, re.MULTILINE)
    return Settings(path, data, match.group(1) if match else "  ", True)


def _is_ours(hook) -> bool:
    return isinstance(hook, dict) and HOOK_NAME in str(hook.get("command", ""))


def _stop_groups(data: dict) -> list:
    hooks = data.get("hooks")
    stop = hooks.get("Stop") if isinstance(hooks, dict) else None
    return stop if isinstance(stop, list) else []


def is_registered(data: dict) -> bool:
    return any(
        isinstance(group, dict)
        and isinstance(group.get("hooks"), list)
        and any(_is_ours(h) for h in group["hooks"])
        for group in _stop_groups(data)
    )


def with_hook(data: dict) -> dict:
    """Return a copy of `data` with our Stop group appended (existing groups untouched)."""
    new = copy.deepcopy(data)
    hooks = new.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise InstallError("settings.json: `hooks` is not an object, refusing to modify it")
    stop = hooks.setdefault("Stop", [])
    if not isinstance(stop, list):
        raise InstallError("settings.json: `hooks.Stop` is not a list, refusing to modify it")
    stop.append(copy.deepcopy(HOOK_GROUP))
    return new


def without_hook(data: dict) -> tuple[dict, bool]:
    """Return (copy without our hook entries, changed). Other hooks are never touched."""
    new = copy.deepcopy(data)
    stop = _stop_groups(new)
    kept_groups, changed = [], False
    for group in stop:
        inner = group.get("hooks") if isinstance(group, dict) else None
        if not isinstance(inner, list) or not any(_is_ours(h) for h in inner):
            kept_groups.append(group)
            continue
        changed = True
        rest = [h for h in inner if not _is_ours(h)]
        if rest:
            group["hooks"] = rest
            kept_groups.append(group)
    if changed:
        if kept_groups:
            new["hooks"]["Stop"] = kept_groups
        else:
            del new["hooks"]["Stop"]
            if not new["hooks"]:
                del new["hooks"]
    return new, changed


def _backup(path: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    candidate = path.with_name(f"{path.name}.bak-std-{stamp}")
    n = 0
    while candidate.exists():
        n += 1
        candidate = path.with_name(f"{path.name}.bak-std-{stamp}-{n}")
    shutil.copy2(path, candidate)
    return candidate


def save_settings(settings: Settings, new_data: dict) -> str | None:
    """Atomically write `new_data`; returns the backup path (if one was made)."""
    # Follow a symlinked settings.json (dotfile setups) instead of replacing the link.
    real = Path(os.path.realpath(settings.path))
    real.parent.mkdir(parents=True, exist_ok=True)
    backup = _backup(real) if settings.existed else None
    text = json.dumps(new_data, indent=settings.indent, ensure_ascii=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=real.parent, prefix=".settings-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        if json.loads(Path(tmp_name).read_text(encoding="utf-8")) != new_data:
            raise InstallError("settings.json: re-parse mismatch, nothing written")
        if settings.existed:
            os.chmod(tmp_name, stat.S_IMODE(real.stat().st_mode))
        os.replace(tmp_name, real)
    except BaseException:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise
    return str(backup) if backup else None


# --------------------------------------------------------------------------
# trusted-owners
# --------------------------------------------------------------------------


def read_owners(path: Path) -> list[str] | None:
    """Owners listed in the file (lowercased, comments and blanks ignored); None if it is missing."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    owners = (line.split("#", 1)[0].strip().lower() for line in text.splitlines())
    return [owner for owner in owners if owner]


def validate_owners(owners: list[str]) -> list[str]:
    cleaned = []
    for owner in owners:
        owner = owner.strip().lower()
        if not OWNER_RE.fullmatch(owner):
            raise InstallError(f"invalid owner {owner!r}: use a git host user or organization name")
        if owner not in cleaned:
            cleaned.append(owner)
    return cleaned


def add_owners(path: Path, owners: list[str], dry_run: bool) -> None:
    existing = read_owners(path) or []
    prefix = "would " if dry_run else ""
    new = []
    for owner in owners:
        if owner in existing:
            print(f"ok          owner {owner} already trusted")
        else:
            print(f"{prefix}trust       owner {owner} in {path}")
            new.append(owner)
    if not new or dry_run:
        return
    real = Path(os.path.realpath(path))
    real.parent.mkdir(parents=True, exist_ok=True)
    text = real.read_text(encoding="utf-8") if real.exists() else ""
    if text and not text.endswith("\n"):
        text += "\n"
    fd, tmp_name = tempfile.mkstemp(dir=real.parent, prefix=".trusted-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text + "".join(f"{owner}\n" for owner in new))
        os.replace(tmp_name, real)
    except BaseException:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------


def do_install(home: Path, include_agents: bool, dry_run: bool, trust_path: Path, owners: list[str]) -> int:
    hook_source = REPO / "hooks" / HOOK_NAME
    if not hook_source.is_file():
        raise InstallError(f"{hook_source} not found")
    owners = validate_owners(owners)
    settings = load_settings(home / ".claude" / "settings.json")
    new_data = None if is_registered(settings.data) else with_hook(settings.data)  # validates shape up front

    prefix = "would " if dry_run else ""
    refused = 0
    for link in plan_links(home, include_agents):
        state = link_state(link)
        if state == "linked":
            print(f"ok          {link.label}")
        elif state == "conflict":
            refused += 1
            noun = "directory" if link.target.is_dir() and not link.target.is_symlink() else "entry"
            print(
                f"REFUSED     {link.label}: {link.target} exists and is not a symlink to this repo; "
                f"move the existing {noun} away first, then run the installer again"
            )
        else:
            print(f"{prefix}link        {link.label}")
            if not dry_run:
                link.target.parent.mkdir(parents=True, exist_ok=True)
                os.symlink(link.source, link.target)

    if new_data is None:
        print("ok          hook registered in settings.json")
    else:
        print(f"{prefix}register    hook in {settings.path}")
        if not dry_run:
            backup = save_settings(settings, new_data)
            if backup:
                print(f"backup      {backup}")
    if owners:
        add_owners(trust_path, owners, dry_run)
    return 1 if refused else 0


def do_uninstall(home: Path, include_agents: bool, dry_run: bool) -> int:
    prefix = "would " if dry_run else ""
    candidates: list[Path] = []
    skill_dirs = [home / ".claude" / "skills"] + ([home / ".agents" / "skills"] if include_agents else [])
    for directory in skill_dirs:
        if directory.is_dir():
            candidates += sorted(directory.iterdir())
    candidates.append(home / ".claude" / "hooks" / HOOK_NAME)
    for path in candidates:
        if points_into_repo(path):
            print(f"{prefix}remove      {path}")
            if not dry_run:
                path.unlink()

    settings = load_settings(home / ".claude" / "settings.json")
    new_data, changed = without_hook(settings.data)
    if changed:
        print(f"{prefix}unregister  hook from {settings.path}")
        if not dry_run:
            backup = save_settings(settings, new_data)
            if backup:
                print(f"backup      {backup}")
    return 0


def do_check(home: Path, include_agents: bool, trust_path: Path) -> int:
    all_ok = True
    for link in plan_links(home, include_agents):
        state = link_state(link)
        all_ok &= state == "linked"
        print(f"{'ok' if state == 'linked' else state.upper():<9}  {link.label}")
    try:
        registered = is_registered(load_settings(home / ".claude" / "settings.json").data)
    except InstallError as exc:
        print(f"INVALID    {exc}")
        return 1
    all_ok &= registered
    print(f"{'ok' if registered else 'MISSING':<9}  hook registered in settings.json")
    owners = read_owners(trust_path)
    advice = "the Stop hook verifies only repos without a git remote (run install.py --trust OWNER or set STD_TRUSTED_OWNERS)"
    if owners is None:
        print(f"WARNING    no trusted-owners file at {trust_path}: {advice}")
    elif not owners:
        print(f"WARNING    {trust_path} lists no owners: {advice}")
    else:
        print(f"{'ok':<9}  trusted owners: {', '.join(owners)}")
    return 0 if all_ok else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Install agent-standards skills and the Stop hook.")
    parser.add_argument("--dry-run", action="store_true", help="print the plan, change nothing")
    parser.add_argument("--check", action="store_true", help="print status, exit 0 only if everything is in place")
    parser.add_argument("--uninstall", action="store_true", help="remove only what points into this repo")
    parser.add_argument("--home", default=None, help="home directory (default: $HOME)")
    parser.add_argument("--no-agents-dir", action="store_true", help="do not link into ~/.agents/skills")
    parser.add_argument(
        "--trust", action="append", default=[], metavar="OWNER",
        help="trust repos whose git remote belongs to OWNER (repeatable; install only)",
    )
    args = parser.parse_args(argv)
    if args.trust and (args.check or args.uninstall):
        parser.error("--trust only applies when installing")

    home = Path(args.home or os.environ.get("HOME") or Path.home())
    xdg = os.environ.get("XDG_CONFIG_HOME")
    config_home = Path(xdg) if xdg and args.home is None else home / ".config"
    trust_path = config_home / "agent-standards" / "trusted-owners"
    include_agents = not args.no_agents_dir and (home / ".agents" / "skills").is_dir()
    try:
        if args.check:
            return do_check(home, include_agents, trust_path)
        if args.uninstall:
            return do_uninstall(home, include_agents, args.dry_run)
        return do_install(home, include_agents, args.dry_run, trust_path, args.trust)
    except InstallError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
