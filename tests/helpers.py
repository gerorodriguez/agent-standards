"""Shared helpers for the test suites: temp git repos, stub executables, subprocess runners.

Everything runs the real scripts as subprocesses against throwaway directories.
Nothing here mocks the code under test.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

GIT_ENV = {
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "tester",
    "GIT_AUTHOR_EMAIL": "tester@example.com",
    "GIT_COMMITTER_NAME": "tester",
    "GIT_COMMITTER_EMAIL": "tester@example.com",
}


def write(path, content: str = "", executable: bool = False) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    if executable:
        path.chmod(0o755)
    return path


def git(cwd, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        env={**os.environ, **GIT_ENV},
        capture_output=True,
        text=True,
        check=check,
    )


def init_repo(path, files: dict[str, str] | None = None) -> Path:
    """Create a git repo at `path` with one commit holding `files`."""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    git(path, "init", "-q", "-b", "main")
    for rel, content in (files or {"README.md": "readme\n"}).items():
        write(path / rel, content)
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", "init")
    return path


class SandboxTestCase(unittest.TestCase):
    """A temp dir with `repo/`, a hermetic `bin/` PATH, a state dir and a stub log."""

    def setUp(self) -> None:
        self.tmp = Path(os.path.realpath(tempfile.mkdtemp(prefix="agent-standards-test-")))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = self.tmp / "repo"
        self.bin = self.tmp / "bin"
        self.state = self.tmp / "state"
        self.home = self.tmp / "home"
        self.stub_log = self.tmp / "stub.log"
        self.bin.mkdir()
        self.home.mkdir()
        # Hermetic PATH: only git (through a wrapper) plus the stubs a test adds.
        real_git = shutil.which("git")
        write(self.bin / "git", f'#!/bin/sh\nexec {shlex.quote(real_git)} "$@"\n', executable=True)

    def make_repo(self, files: dict[str, str], name: str = "repo") -> Path:
        path = self.tmp / name
        init_repo(path, files)
        if name == "repo":
            self.repo = path
        return path

    def stub(self, name: str, code: int = 0, out: str = "", sleep: float | None = None, directory=None) -> Path:
        """Write an executable stub that logs `name args @ cwd`, prints `out`, exits `code`."""
        lines = ["#!/bin/sh", f'echo "{name} $* @ $PWD" >> "$STUB_LOG"']
        if out:
            lines.append("printf '%s\\n' " + shlex.quote(out))
        if sleep:
            lines.append(f"exec {shlex.quote(shutil.which('sleep'))} {sleep}")
        lines.append(f"exit {code}")
        return write(Path(directory or self.bin) / name, "\n".join(lines) + "\n", executable=True)

    def invocations(self) -> list[str]:
        if not self.stub_log.exists():
            return []
        return self.stub_log.read_text(encoding="utf-8").splitlines()

    def base_env(self, extra: dict | None = None) -> dict:
        env = {
            "PATH": str(self.bin),
            "HOME": str(self.home),
            "STD_STATE_DIR": str(self.state),
            "STUB_LOG": str(self.stub_log),
            **GIT_ENV,
        }
        env.update(extra or {})
        return env
