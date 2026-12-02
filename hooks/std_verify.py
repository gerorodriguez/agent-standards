#!/usr/bin/env python3
"""std-verify: Claude Code Stop hook that runs auto-detected verification.

Claude Code contract: JSON on stdin (session_id, cwd, stop_hook_active, ...).
The hook ALWAYS exits 0. Silence allows the stop. To block, it prints exactly
one JSON object, {"decision":"block","reason":"..."}, on stdout; Claude Code
feeds the reason back to the agent. Exit 2 is deliberately not used: Claude Code
treats it as a non-blocking error when stdout is blank and stderr contains "No
such file" or "can't open", which a failing check's output can easily contain.
The hook never writes to stderr, and never to stdout except for that one object.

FAIL-OPEN: any internal problem exits 0 silently (the exception goes to the log).

TRUST GATE: the hook runs repo-controlled code (.agent-verify, package scripts,
pytest) without a Claude permission prompt, so it only runs in trusted repos:
no git remote, or the owner of `origin` (else the first remote) is trusted via
STD_TRUSTED_OWNERS, <config dir>/trusted-owners or STD_VERIFY_TRUST_ALL=1.

Also importable: detect_checks() and discover_roots() are shared with
scripts/bootstrap_repo.py.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
import traceback
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_MAX_BLOCKS = 2
DEFAULT_CHECK_TIMEOUT = 240.0
TOTAL_BUDGET = 540.0
TAIL_LINES = 40
MESSAGE_LIMIT = 4000
STATE_TTL_SECONDS = 7 * 24 * 3600
OVERRIDE_SCRIPT = ".agent-verify"
MARKERS = {"pyproject.toml": "python", "package.json": "node"}
IGNORED_DIRS = {
    ".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build",
    ".tox", ".next", ".mypy_cache", ".pytest_cache", ".ruff_cache",
}

ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")
# "No module named" counts only for `python -m <tool>`; a ModuleNotFoundError
# raised inside the project's own code is a real failure, not a missing tool.
MISSING_TOOL_RE = re.compile(r"Failed to spawn|(?<!Error: )No module named|command not found")


@dataclass(frozen=True)
class Check:
    kind: str  # python | node | terraform | override
    name: str
    argv: tuple[str, ...]
    root: str
    skip_reason: str = ""
    ok_codes: tuple[int, ...] = (0,)

    @property
    def command(self) -> str:
        return shlex.join(self.argv)


@dataclass
class Result:
    check: Check
    status: str  # pass | fail | skipped | timeout
    code: int | None
    output: str
    seconds: float


# --------------------------------------------------------------------------
# Detection (pure: reads the filesystem, runs nothing)
# --------------------------------------------------------------------------


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _python_checks(root: Path) -> list[Check]:
    pyproject = _read(root / "pyproject.toml")
    ruff_configured = (
        "[tool.ruff" in pyproject
        or (root / "ruff.toml").is_file()
        or (root / ".ruff.toml").is_file()
    )
    pytest_configured = (root / "tests").is_dir() or "[tool.pytest" in pyproject
    use_uv = (root / "uv.lock").is_file() and shutil.which("uv") is not None

    def runner(tool: str) -> tuple[str, ...]:
        if use_uv:
            return ("uv", "run", tool)
        if (root / ".venv" / "bin" / tool).is_file():
            return (f".venv/bin/{tool}",)
        return (tool,)

    checks: list[Check] = []
    if ruff_configured:
        checks.append(Check("python", "ruff check .", (*runner("ruff"), "check", "."), str(root)))
        checks.append(
            Check("python", "ruff format --check .", (*runner("ruff"), "format", "--check", "."), str(root))
        )
    if pytest_configured:
        # pytest exits 5 when nothing is collected: not a failure.
        checks.append(
            Check("python", "pytest -x -q", (*runner("pytest"), "-x", "-q"), str(root), ok_codes=(0, 5))
        )
    return checks


def _node_checks(root: Path, require_deps: bool) -> list[Check]:
    try:
        pkg = json.loads(_read(root / "package.json"))
    except ValueError:
        pkg = {}
    scripts = pkg.get("scripts") if isinstance(pkg, dict) else None
    if not isinstance(scripts, dict):
        scripts = {}
    if (root / "pnpm-lock.yaml").is_file():
        pm = "pnpm"
    elif (root / "yarn.lock").is_file():
        pm = "yarn"
    else:
        pm = "npm"

    def script_cmd(script: str) -> tuple[str, ...]:
        return ("npm", "test") if pm == "npm" and script == "test" else (pm, "run", script)

    def has_script(script: str) -> bool:
        body = scripts.get(script)
        if not isinstance(body, str) or not body.strip():
            return False
        # `npm init` leaves a placeholder test script that always fails.
        return not (script == "test" and "no test specified" in body)

    tsc = root / "node_modules" / ".bin" / "tsc"
    checks: list[Check] = []
    for script in ("lint", "typecheck", "test"):
        if has_script(script):
            cmd = script_cmd(script)
            checks.append(Check("node", " ".join(cmd), cmd, str(root)))
        elif script == "typecheck" and (root / "tsconfig.json").is_file() and tsc.is_file():
            cmd = ("node_modules/.bin/tsc", "--noEmit")
            checks.append(Check("node", " ".join(cmd), cmd, str(root)))
    if checks and require_deps and not (root / "node_modules").is_dir():
        return [Check("node", "dependencies", (), str(root), skip_reason="dependencies not installed")]
    return checks


def _terraform_checks(root: Path, require_deps: bool) -> list[Check]:
    cmd = ("terraform", "fmt", "-check", "-recursive")
    if require_deps and shutil.which("terraform") is None:
        return [Check("terraform", " ".join(cmd), cmd, str(root), skip_reason="terraform not on PATH")]
    return [Check("terraform", " ".join(cmd), cmd, str(root))]


def detect_checks(project_root, kinds=None, require_deps: bool = True) -> list[Check]:
    """Return the verification checks for ONE project root directory.

    `kinds` optionally restricts to {"python", "node", "terraform"}.
    `require_deps=False` lists the commands even when dependencies or tools are
    not installed (used by bootstrap to document the commands).
    """
    root = Path(project_root)
    checks: list[Check] = []
    if (kinds is None or "python" in kinds) and (root / "pyproject.toml").is_file():
        checks += _python_checks(root)
    if (kinds is None or "node" in kinds) and (root / "package.json").is_file():
        checks += _node_checks(root, require_deps)
    if (kinds is None or "terraform" in kinds) and any(root.glob("*.tf")):
        checks += _terraform_checks(root, require_deps)
    return checks


def find_roots(repo: Path, changed: list[str]) -> dict[Path, set[str]]:
    """Group changed files by nearest marker ancestor (up to the repo root)."""
    roots: dict[Path, set[str]] = {}
    for rel in changed:
        path = repo / rel
        d = path.parent
        while True:
            kinds = {kind for marker, kind in MARKERS.items() if (d / marker).is_file()}
            if kinds:
                roots.setdefault(d, set()).update(kinds)
                break
            if d == repo or d == d.parent:
                break
            d = d.parent
        if rel.endswith(".tf") and path.parent.is_dir():
            roots.setdefault(path.parent, set()).add("terraform")
    tf_dirs = [d for d, kinds in roots.items() if "terraform" in kinds]
    for d in tf_dirs:  # `fmt -recursive` already covers nested terraform dirs
        if any(other != d and other in d.parents for other in tf_dirs):
            roots[d].discard("terraform")
    return {d: kinds for d, kinds in roots.items() if kinds}


def discover_roots(repo, max_depth: int = 2) -> dict[Path, set[str]]:
    """Find project roots in a whole repo (used by bootstrap)."""
    repo = Path(repo)
    roots: dict[Path, set[str]] = {}
    for dirpath, dirnames, filenames in os.walk(repo):
        depth = len(Path(dirpath).relative_to(repo).parts)
        dirnames[:] = sorted(
            d for d in dirnames if d not in IGNORED_DIRS and not d.startswith(".") and depth < max_depth
        )
        kinds = {kind for marker, kind in MARKERS.items() if marker in filenames}
        if any(name.endswith(".tf") for name in filenames):
            kinds.add("terraform")
        if kinds:
            roots[Path(dirpath)] = kinds
    return roots


# --------------------------------------------------------------------------
# Git
# --------------------------------------------------------------------------


def _git(cwd: str, *args: str) -> bytes | None:
    try:
        proc = subprocess.run(
            ["git", "--no-optional-locks", "-C", cwd, *args],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return proc.stdout if proc.returncode == 0 else None


def git_root(cwd: str) -> str | None:
    out = _git(cwd, "rev-parse", "--show-toplevel")
    if not out:
        return None
    return out.decode("utf-8", "replace").strip() or None


def parse_porcelain(raw: bytes) -> list[str]:
    """Parse `git status --porcelain=v1 -z` into changed paths.

    Entries are `XY<space>path\\0`; rename/copy entries are followed by one
    extra NUL token holding the original path, which is skipped.
    """
    tokens = raw.split(b"\0")
    paths: list[str] = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        i += 1
        if len(token) < 4:
            continue
        xy = token[:2].decode("ascii", "replace")
        if xy == "!!":
            continue
        if "R" in xy or "C" in xy:
            i += 1
        paths.append(token[3:].decode("utf-8", "replace"))
    return paths


# --------------------------------------------------------------------------
# Trust gate
# --------------------------------------------------------------------------

_SCP_URL_RE = re.compile(r"^(?:[\w.-]+@)?[\w.-]+:(?!//)([^/\s]+)/[^/\s]+?(?:\.git)?/?$")
_SCHEME_URL_RE = re.compile(r"^(?:https?|ssh|git)://(?:[^@/\s]+@)?[^/\s:]+(?::\d+)?/([^/\s]+)/[^/\s]+?(?:\.git)?/?$")


def parse_owner(url: str) -> str | None:
    """Owner of a git remote URL (git@host:owner/repo, https://host/owner/repo, ssh://...), lowercased."""
    url = url.strip()
    match = _SCHEME_URL_RE.match(url) or _SCP_URL_RE.match(url)
    return match.group(1).lower() if match else None


def config_dir() -> Path:
    explicit = os.environ.get("STD_CONFIG_DIR")
    if explicit:
        return Path(explicit)
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return Path(base) / "agent-standards"


def trusted_owners() -> set[str]:
    """Union of STD_TRUSTED_OWNERS (comma-separated) and <config dir>/trusted-owners (one per line)."""
    owners = {o.strip().lower() for o in os.environ.get("STD_TRUSTED_OWNERS", "").split(",") if o.strip()}
    try:
        text = (config_dir() / "trusted-owners").read_text(encoding="utf-8")
    except OSError:
        text = ""
    for line in text.splitlines():
        owner = line.split("#", 1)[0].strip().lower()
        if owner:
            owners.add(owner)
    return owners


def check_trust(repo: str) -> tuple[bool, str | None]:
    """Return (trusted, owner). No remotes means trusted; otherwise the origin owner must be trusted."""
    if os.environ.get("STD_VERIFY_TRUST_ALL", "").strip() == "1":
        return True, None
    remotes_raw = _git(repo, "remote")
    if remotes_raw is None:
        raise RuntimeError("git remote failed")
    remotes = remotes_raw.decode("utf-8", "replace").split()
    if not remotes:
        return True, None
    name = "origin" if "origin" in remotes else remotes[0]
    url = _git(repo, "remote", "get-url", name)
    owner = parse_owner(url.decode("utf-8", "replace")) if url else None
    if owner is None:
        return False, None
    return owner in trusted_owners(), owner


def changed_files(repo: str) -> list[str] | None:
    out = _git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    return None if out is None else parse_porcelain(out)


def fingerprint(repo: str, paths: list[str]) -> str:
    digest = hashlib.sha1(usedforsecurity=False)
    for rel in sorted(set(paths)):
        try:
            st = os.lstat(os.path.join(repo, rel))
            record = f"{rel}\0{st.st_size}\0{st.st_mtime_ns}\n"
        except OSError:
            record = f"{rel}\0deleted\n"
        digest.update(record.encode("utf-8", "replace"))
    return digest.hexdigest()


# --------------------------------------------------------------------------
# Execution
# --------------------------------------------------------------------------


def _kill_group(proc: subprocess.Popen) -> None:
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except OSError:
        try:
            proc.kill()
        except OSError:
            pass


def run_command(argv, cwd: str, env: dict, timeout: float) -> tuple[str, int | None, str]:
    """Run one command. Returns (state, exit_code, output); state is ran|timeout|missing."""
    try:
        proc = subprocess.Popen(
            list(argv),
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    except OSError as exc:
        return "missing", 127, str(exc)
    try:
        out, _ = proc.communicate(timeout=timeout)
        state = "ran"
    except subprocess.TimeoutExpired:
        _kill_group(proc)
        try:
            out, _ = proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            out = b""
        state = "timeout"
    return state, proc.returncode, out.decode("utf-8", "replace")


def run_check(check: Check, env: dict, timeout: float) -> Result:
    if check.skip_reason:
        return Result(check, "skipped", None, check.skip_reason, 0.0)
    started = time.monotonic()
    state, code, output = run_command(check.argv, check.root, env, timeout)
    seconds = time.monotonic() - started
    if state == "timeout":
        return Result(check, "timeout", None, output, seconds)
    if state == "missing":
        return Result(check, "skipped", code, output, seconds)
    if code in check.ok_codes:
        return Result(check, "pass", code, output, seconds)
    # The override script owns its own exit code; only detected checks get tool-missing leniency.
    if check.kind != "override" and (code == 127 or MISSING_TOOL_RE.search(output)):
        return Result(check, "skipped", code, output, seconds)
    return Result(check, "fail", code, output, seconds)


def run_checks(checks: list[Check], env: dict, check_timeout: float) -> list[Result]:
    deadline = time.monotonic() + TOTAL_BUDGET
    results: list[Result] = []
    for check in checks:
        remaining = deadline - time.monotonic()
        if remaining < 1 and not check.skip_reason:
            results.append(Result(check, "timeout", None, "total time budget exhausted", 0.0))
            continue
        results.append(run_check(check, env, min(check_timeout, max(remaining, 1.0))))
    return results


# --------------------------------------------------------------------------
# Message
# --------------------------------------------------------------------------


def _clean(text: str) -> str:
    text = ANSI_RE.sub("", text).replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in text.split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines[-TAIL_LINES:])


def build_message(failed: list[Result], repo: str, block_no: int, cap: int) -> str:
    header = f"std-verify: {len(failed)} check(s) failed. Fix them before finishing (block {block_no}/{cap})."
    per_section = (MESSAGE_LIMIT - len(header) - 1) // len(failed) - 1
    sections = []
    for result in failed:
        rel = os.path.relpath(result.check.root, repo)
        head = f"--- {rel}: {result.check.name} (exit {result.code})"
        body = _clean(result.output)
        room = per_section - len(head) - 1
        if len(body) > room:
            body = "..." + body[-(room - 3):] if room > 3 else ""
        sections.append(head + ("\n" + body if body else ""))
    return (header + "\n" + "\n".join(sections))[:MESSAGE_LIMIT]


# --------------------------------------------------------------------------
# State and log
# --------------------------------------------------------------------------


def state_dir() -> Path:
    explicit = os.environ.get("STD_STATE_DIR")
    if explicit:
        return Path(explicit)
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"), ".local", "state")
    return Path(base) / "agent-standards"


def _state_file(directory: Path, session: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", session)[:100] or "nosession"
    return directory / f"{safe}.json"


def _load_state(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save_state(path: Path, data: dict) -> None:
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp, path)


def _cleanup_state(directory: Path) -> None:
    cutoff = time.time() - STATE_TTL_SECONDS
    try:
        for entry in os.scandir(directory):
            if entry.name.endswith(".json") and entry.is_file() and entry.stat().st_mtime < cutoff:
                os.unlink(entry.path)
    except OSError:
        pass


def _env_number(name: str, default: float, cast=float) -> float:
    try:
        return cast(os.environ[name])
    except (KeyError, ValueError):
        return default


def record(ctx: dict, result: str, **extra) -> None:
    """Append one JSON line to verify.log. Never raises."""
    try:
        directory = state_dir()
        directory.mkdir(parents=True, exist_ok=True)
        line = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "repo": ctx.get("repo"),
            "session": ctx.get("session"),
            "changed_count": ctx.get("changed_count", 0),
            "checks": ctx.get("checks", []),
            "stop_hook_active": ctx.get("stop_hook_active"),
            "result": result,
            **extra,
        }
        with open(directory / "verify.log", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(line, separators=(",", ":")) + "\n")
    except Exception:
        pass


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------


def _read_payload() -> dict:
    raw = sys.stdin.read()
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("stdin JSON is not an object")
    return data


def run(ctx: dict) -> int:
    if os.environ.get("STD_VERIFY", "").strip().lower() == "off":
        return 0
    try:
        payload = _read_payload()
    except (ValueError, OSError) as exc:
        record(ctx, "error", error=f"invalid stdin: {exc}")
        return 0
    session = payload.get("session_id")
    ctx["session"] = session if isinstance(session, str) and session else "nosession"
    active = payload.get("stop_hook_active")
    ctx["stop_hook_active"] = active if isinstance(active, bool) else None
    cwd = payload.get("cwd")
    cwd = cwd if isinstance(cwd, str) and cwd else os.getcwd()

    directory = state_dir()
    directory.mkdir(parents=True, exist_ok=True)
    _cleanup_state(directory)

    repo = git_root(cwd)
    if repo is None:
        record(ctx, "skip", reason="not_a_repo")
        return 0
    ctx["repo"] = repo
    changed = changed_files(repo)
    if changed is None:
        raise RuntimeError("git status failed")
    ctx["changed_count"] = len(changed)
    if not changed:
        record(ctx, "skip", reason="clean")
        return 0

    trusted, owner = check_trust(repo)
    if not trusted:
        record(ctx, "skip", reason="untrusted_repo", owner=owner)
        return 0

    fp = fingerprint(repo, changed)
    state_path = _state_file(directory, ctx["session"])
    state = _load_state(state_path)
    entry = state.get(repo) if isinstance(state.get(repo), dict) else {}
    blocks = entry.get("blocks", 0) if isinstance(entry.get("blocks"), int) else 0
    if ctx["stop_hook_active"] is False and blocks:
        # Not continuing from a stop hook: a new turn is a new attempt.
        blocks = 0
        state[repo] = {**entry, "blocks": 0}
        _save_state(state_path, state)
    if fp == entry.get("last_pass_fingerprint"):
        record(ctx, "skip", reason="unchanged")
        return 0
    cap = int(_env_number("STD_VERIFY_MAX_BLOCKS", DEFAULT_MAX_BLOCKS, int))
    if blocks >= cap:
        record(ctx, "cap")
        return 0

    env = dict(os.environ)
    override = Path(repo) / OVERRIDE_SCRIPT
    if override.is_file():
        shell = shutil.which("sh") or "/bin/sh"
        argv = (str(override),) if os.access(override, os.X_OK) else (shell, str(override))
        checks = [Check("override", OVERRIDE_SCRIPT, argv, repo)]
        env["STD_VERIFY_CHANGED"] = "\n".join(changed)
    else:
        checks = []
        for root in sorted(find_roots(Path(repo), changed).items()):
            checks += detect_checks(root[0], kinds=root[1])
    if not checks:
        record(ctx, "skip", reason="no_checks")
        return 0

    timeout = _env_number("STD_VERIFY_CHECK_TIMEOUT", DEFAULT_CHECK_TIMEOUT)
    results = run_checks(checks, env, timeout)
    ctx["checks"] = [
        {"name": r.check.name, "root": os.path.relpath(r.check.root, repo), "status": r.status,
         "seconds": round(r.seconds, 2)}
        for r in results
    ]
    failed = [r for r in results if r.status == "fail"]
    if failed:
        blocks += 1
        state[repo] = {"last_pass_fingerprint": entry.get("last_pass_fingerprint"), "blocks": blocks}
        _save_state(state_path, state)
        record(ctx, "block")
        reason = build_message(failed, repo, blocks, cap)
        sys.stdout.write(json.dumps({"decision": "block", "reason": reason}) + "\n")
        sys.stdout.flush()
        return 0
    state[repo] = {"last_pass_fingerprint": fp, "blocks": 0}
    _save_state(state_path, state)
    record(ctx, "pass")
    return 0


def main() -> int:
    ctx: dict = {"repo": None, "session": "nosession", "changed_count": 0, "checks": [], "stop_hook_active": None}
    try:
        return run(ctx)
    except Exception:
        record(ctx, "error", error=traceback.format_exc(limit=10)[-3000:])
        return 0


if __name__ == "__main__":
    sys.exit(main())
