"""Behavior tests for the std-verify Stop hook: the real hook runs as a subprocess
against temp git repos, with stub executables standing in for ruff/pytest/npm/..."""

from __future__ import annotations

import json
import subprocess
import sys
import time
import unittest

from helpers import REPO_ROOT, SandboxTestCase, git, write

HOOK = REPO_ROOT / "hooks" / "std_verify.py"

PYPROJECT = "[project]\nname = 'x'\n\n[tool.ruff]\nline-length = 100\n"


class HookTestCase(SandboxTestCase):
    def run_hook(self, cwd=None, stdin=None, session="s1", env=None, timeout=60):
        payload = json_payload(cwd or self.repo, session) if stdin is None else stdin
        return subprocess.run(
            [sys.executable, str(HOOK)],
            input=payload,
            capture_output=True,
            text=True,
            env=self.base_env(env),
            timeout=timeout,
        )

    def records(self) -> list[dict]:
        log = self.state / "verify.log"
        if not log.exists():
            return []
        return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]

    def statuses(self) -> list[str]:
        return [c["status"] for c in self.records()[-1]["checks"]]

    def python_repo(self, pyproject: str = PYPROJECT, tests: bool = True):
        files = {"pyproject.toml": pyproject, "app.py": "x = 1\n", ".gitignore": ".venv/\nnode_modules/\n"}
        if tests:
            files["tests/test_app.py"] = "def test_ok():\n    assert True\n"
        return self.make_repo(files)

    def dirty(self, rel="app.py", content="x = 2\n"):
        write(self.repo / rel, content)


def json_payload(cwd, session) -> str:
    return json.dumps({"cwd": str(cwd), "session_id": session, "hook_event_name": "Stop"})


class VerdictTests(HookTestCase):
    def test_clean_tree_allows_and_runs_nothing(self):
        self.python_repo()
        self.stub("ruff", code=1)
        result = self.run_hook()
        self.assertEqual(result.returncode, 0)
        self.assertEqual((result.stdout, result.stderr), ("", ""))
        self.assertEqual(self.invocations(), [])

    def test_passing_checks_allow_silently_and_are_not_rerun_until_files_change(self):
        self.python_repo()
        for tool in ("ruff", "pytest"):
            self.stub(tool)
        self.dirty()
        first = self.run_hook()
        self.assertEqual((first.returncode, first.stdout, first.stderr), (0, "", ""))
        self.assertEqual(
            [i.split(" @ ")[0] for i in self.invocations()],
            ["ruff check .", "ruff format --check .", "pytest -x -q"],
        )

        self.run_hook()
        self.assertEqual(len(self.invocations()), 3, "same fingerprint after a pass must not re-run checks")
        self.assertEqual(self.records()[-1]["reason"], "unchanged")

        self.dirty(content="x = 22222\n")
        self.run_hook()
        self.assertEqual(len(self.invocations()), 6)

    def test_failing_check_blocks_with_trimmed_output_and_pass_clears_it(self):
        self.python_repo()
        noisy = "\n".join(f"line {i:03d} " + "x" * 110 for i in range(200)) + "\n\x1b[31mRED-LAST\x1b[0m"
        self.stub("ruff", code=1, out=noisy)
        self.stub("pytest")
        self.dirty()
        result = self.run_hook()
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("std-verify: 2 check(s) failed. Fix them before finishing (block 1/2).", result.stderr)
        self.assertIn("--- .: ruff check . (exit 1)", result.stderr)
        self.assertIn("RED-LAST", result.stderr)
        self.assertNotIn("\x1b", result.stderr)
        self.assertNotIn("line 000", result.stderr, "only the tail of the output is fed back")
        self.assertLessEqual(len(result.stderr), 4001)

        self.stub("ruff")  # the agent fixed it
        fixed = self.run_hook()
        self.assertEqual((fixed.returncode, fixed.stderr), (0, ""))
        self.assertEqual([r["result"] for r in self.records()], ["block", "pass"])

    def test_block_cap_lets_the_third_stop_through(self):
        self.python_repo()
        self.stub("ruff", code=1, out="pre-existing failure")
        self.stub("pytest")
        self.dirty()
        outcomes = [self.run_hook() for _ in range(3)]
        self.assertEqual([r.returncode for r in outcomes], [2, 2, 0])
        self.assertIn("(block 1/2)", outcomes[0].stderr)
        self.assertIn("(block 2/2)", outcomes[1].stderr)
        self.assertEqual([r["result"] for r in self.records()], ["block", "block", "cap"])

    def test_cap_is_configurable_and_counted_per_session(self):
        self.python_repo()
        self.stub("ruff", code=1)
        self.stub("pytest")
        self.dirty()
        env = {"STD_VERIFY_MAX_BLOCKS": "1"}
        codes = [self.run_hook(session="a", env=env).returncode, self.run_hook(session="a", env=env).returncode]
        self.assertEqual(codes, [2, 0])
        self.assertEqual(self.run_hook(session="b", env=env).returncode, 2)

    def test_tools_that_are_not_configured_are_not_run(self):
        self.python_repo(pyproject="[project]\nname = 'x'\n", tests=False)
        self.stub("ruff", code=1)
        self.stub("pytest", code=1)
        self.dirty()
        self.assertEqual(self.run_hook().returncode, 0)
        self.assertEqual(self.invocations(), [])


class ToolAvailabilityTests(HookTestCase):
    def test_missing_tool_is_skipped_not_a_failure(self):
        self.python_repo()  # no ruff/pytest anywhere on the hermetic PATH
        self.dirty()
        result = self.run_hook()
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual(set(self.statuses()), {"skipped"})

    def test_missing_module_signals_skip_but_import_errors_in_project_code_fail(self):
        self.python_repo()
        self.stub("ruff")
        self.stub("pytest", code=1, out="/usr/bin/python3: No module named pytest")
        self.dirty()
        self.assertEqual(self.run_hook(session="a").returncode, 0)
        self.stub("pytest", code=1, out="ModuleNotFoundError: No module named 'app'")
        self.assertEqual(self.run_hook(session="b").returncode, 2)

    def test_timeout_is_not_a_failure(self):
        self.python_repo()
        self.stub("ruff", sleep=5)
        self.stub("pytest")
        self.dirty()
        started = time.monotonic()
        result = self.run_hook(env={"STD_VERIFY_CHECK_TIMEOUT": "0.3"})
        self.assertLess(time.monotonic() - started, 4)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertIn("timeout", self.statuses())

    def test_runner_prefers_uv_with_lockfile_then_project_venv(self):
        self.python_repo()
        write(self.repo / "uv.lock", "")
        self.stub("uv")
        self.dirty()
        self.run_hook()
        self.assertEqual(
            [i.split(" @ ")[0] for i in self.invocations()],
            ["uv run ruff check .", "uv run ruff format --check .", "uv run pytest -x -q"],
        )

        self.stub_log.unlink()
        (self.bin / "uv").unlink()
        (self.repo / "uv.lock").unlink()
        self.stub("ruff", directory=self.repo / ".venv" / "bin")
        self.stub("pytest", directory=self.repo / ".venv" / "bin")
        self.dirty(content="x = 3\n")
        self.run_hook(session="venv")
        self.assertEqual(
            [i.split(" @ ")[0] for i in self.invocations()],
            ["ruff check .", "ruff format --check .", "pytest -x -q"],
        )


class MonorepoTests(HookTestCase):
    FRONTEND = json.dumps({"scripts": {"lint": "eslint .", "test": "vitest", "build": "vite build"}})

    def monorepo(self):
        self.make_repo(
            {
                "backend/pyproject.toml": PYPROJECT,
                "backend/app.py": "x = 1\n",
                "frontend/package.json": self.FRONTEND,
                "frontend/src/a.ts": "export const a = 1\n",
                ".gitignore": "node_modules/\n",
            }
        )
        (self.repo / "frontend" / "node_modules").mkdir()

    def test_change_in_one_project_runs_only_that_projects_checks(self):
        self.monorepo()
        for tool in ("ruff", "pytest", "npm"):
            self.stub(tool)
        frontend = self.repo / "frontend"
        self.dirty("frontend/src/a.ts", "export const a = 2\n")
        self.assertEqual(self.run_hook().returncode, 0)
        self.assertEqual(self.invocations(), [f"npm run lint @ {frontend}", f"npm test @ {frontend}"])

        self.dirty("backend/app.py", "x = 2\n")
        self.run_hook()
        tools = {i.split(" ")[0] for i in self.invocations()}
        self.assertTrue({"ruff", "npm"} <= tools)
        self.assertFalse(any(i.startswith("npm run build") for i in self.invocations()), "build is never run")

    def test_node_root_without_dependencies_is_skipped(self):
        self.monorepo()
        (self.repo / "frontend" / "node_modules").rmdir()
        self.stub("npm", code=1)
        self.dirty("frontend/src/a.ts", "export const a = 2\n")
        result = self.run_hook()
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual(self.invocations(), [])
        self.assertEqual(self.statuses(), ["skipped"])

    def test_node_checks_run_lint_typecheck_test_in_order_with_the_lockfile_package_manager(self):
        scripts = {"build": "b", "test": "t", "typecheck": "tc", "lint": "l"}
        self.make_repo({"package.json": json.dumps({"scripts": scripts}), ".gitignore": "node_modules/\n"})
        (self.repo / "node_modules").mkdir()
        self.stub("npm")
        self.dirty("package.json", json.dumps({"scripts": scripts, "name": "n"}))
        self.run_hook()
        self.assertEqual(
            [i.split(" @ ")[0] for i in self.invocations()], ["npm run lint", "npm run typecheck", "npm test"]
        )

        pnpm = self.make_repo(
            {
                "package.json": json.dumps({"scripts": {"lint": "l", "test": "t"}}),
                "pnpm-lock.yaml": "lockfileVersion: 9\n",
                "tsconfig.json": "{}\n",
                ".gitignore": "node_modules/\n",
            },
            name="pnpm-repo",
        )
        self.stub("tsc", directory=pnpm / "node_modules" / ".bin")
        self.stub("pnpm")
        self.stub_log.unlink()
        write(pnpm / "tsconfig.json", '{"compilerOptions": {}}\n')
        self.run_hook(cwd=pnpm)
        self.assertEqual(
            [i.split(" @ ")[0] for i in self.invocations()],
            ["pnpm run lint", "tsc --noEmit", "pnpm run test"],
        )

    def test_changed_terraform_file_runs_fmt_check_in_its_directory(self):
        self.make_repo({"infra/main.tf": 'resource "x" "y" {}\n', "README.md": "r\n"})
        self.stub("terraform", code=3, out="main.tf")
        self.dirty("infra/main.tf", 'resource  "x"  "y" {}\n')
        result = self.run_hook()
        self.assertEqual(result.returncode, 2)
        self.assertEqual(self.invocations(), [f"terraform fmt -check -recursive @ {self.repo / 'infra'}"])


class OverrideTests(HookTestCase):
    def override_repo(self, executable=True, body=None):
        body = body or '#!/bin/sh\nprintf "%s" "$STD_VERIFY_CHANGED" > "$CAPTURE"\necho "custom check output"\nexit 3\n'
        files = {"pyproject.toml": PYPROJECT, "app.py": "x = 1\n"}
        self.make_repo(files)
        write(self.repo / ".agent-verify", body, executable=executable)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "add override")

    def test_agent_verify_runs_alone_with_changed_paths_and_its_exit_code_decides(self):
        self.override_repo()
        self.stub("ruff", code=1)
        self.dirty("app.py", "x = 2\n")
        write(self.repo / "new.py", "y = 1\n")
        capture = self.tmp / "captured.txt"
        result = self.run_hook(env={"CAPTURE": str(capture)})
        self.assertEqual(result.returncode, 2)
        self.assertIn(".agent-verify (exit 3)", result.stderr)
        self.assertIn("custom check output", result.stderr)
        self.assertEqual(sorted(capture.read_text().split("\n")), ["app.py", "new.py"])
        self.assertEqual(self.invocations(), [], "detected checks must not run when an override exists")

    def test_non_executable_agent_verify_is_run_with_sh(self):
        self.override_repo(executable=False, body='printf ran > "$CAPTURE"\nexit 0\n')
        self.dirty("app.py", "x = 2\n")
        capture = self.tmp / "captured.txt"
        result = self.run_hook(env={"CAPTURE": str(capture)})
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual(capture.read_text(), "ran")

    def test_rename_reports_the_new_path_only(self):
        self.override_repo(body='#!/bin/sh\nprintf "%s" "$STD_VERIFY_CHANGED" > "$CAPTURE"\nexit 0\n')
        git(self.repo, "mv", "app.py", "renamed.py")
        capture = self.tmp / "captured.txt"
        self.run_hook(env={"CAPTURE": str(capture)})
        self.assertEqual(capture.read_text(), "renamed.py")


class FailOpenTests(HookTestCase):
    def test_opt_out_env_skips_everything(self):
        self.python_repo()
        self.stub("ruff", code=1)
        self.dirty()
        result = self.run_hook(env={"STD_VERIFY": "off"})
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
        self.assertEqual(self.invocations(), [])
        self.assertFalse((self.state / "verify.log").exists())

    def test_garbage_stdin_allows_the_stop_silently(self):
        for payload in ("", "not json", "[1, 2]", "{"):
            with self.subTest(payload=payload):
                result = self.run_hook(stdin=payload)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
        self.assertEqual({r["result"] for r in self.records()}, {"error"})

    def test_directory_that_is_not_a_repo_is_allowed(self):
        plain = self.tmp / "plain"
        plain.mkdir()
        self.stub("ruff", code=1)
        self.assertEqual(self.run_hook(cwd=plain).returncode, 0)

    def test_unusable_state_dir_never_blocks(self):
        self.python_repo()
        self.stub("ruff", code=1)
        self.dirty()
        broken = write(self.tmp / "state-is-a-file", "x")
        result = self.run_hook(env={"STD_STATE_DIR": str(broken)})
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))


if __name__ == "__main__":
    unittest.main()
