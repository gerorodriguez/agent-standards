"""Behavior tests for scripts/bootstrap_repo.py: the real script runs as a subprocess
against temp repos. Most tests use a throwaway copy of the repo layout with tiny
templates so they do not depend on template wording."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import unittest

from helpers import REPO_ROOT, SandboxTestCase, git, init_repo, write

MINI_TEMPLATE = """# $project
Standards profile: $profile
Stack: $stacks
## Verify
$verify_commands
"""

PYPROJECT = "[project]\nname = 'x'\n\n[tool.ruff]\nline-length = 100\n"
FRONTEND = json.dumps({"scripts": {"lint": "eslint .", "test": "vitest", "build": "vite build"}})


class BootstrapTestCase(SandboxTestCase):
    def setUp(self):
        super().setUp()
        self.standards = self.tmp / "standards"
        (self.standards / "scripts").mkdir(parents=True)
        (self.standards / "hooks").mkdir()
        shutil.copy(REPO_ROOT / "scripts" / "bootstrap_repo.py", self.standards / "scripts" / "bootstrap_repo.py")
        shutil.copy(REPO_ROOT / "hooks" / "std_verify.py", self.standards / "hooks" / "std_verify.py")
        write(self.standards / "templates" / "AGENTS.md.tmpl", MINI_TEMPLATE)
        write(self.standards / "templates" / "pull_request_template.nasini.md", "## Summary (nasini)\n")
        write(self.standards / "templates" / "pull_request_template.orkia.md", "## Objetivo (orkia)\n")

    def bootstrap(self, repo, *args, root=None):
        script = (root or self.standards) / "scripts" / "bootstrap_repo.py"
        return subprocess.run(
            [sys.executable, str(script), str(repo), *args],
            capture_output=True,
            text=True,
            env={"PATH": str(self.bin), **{k: v for k, v in self.base_env().items() if k.startswith("GIT_")}},
        )

    def monorepo(self, name="myrepo"):
        repo = init_repo(
            self.tmp / name,
            {
                "backend/pyproject.toml": PYPROJECT,
                "backend/tests/test_app.py": "def test_ok():\n    pass\n",
                "frontend/package.json": FRONTEND,
                "frontend/tsconfig.json": "{}\n",
                "services/api/AGENTS.md": "# api\n",
                "services/web/AGENTS.md": "# web\n",
                "services/web/CLAUDE.md": "custom web notes\n",
            },
        )
        return repo


class RenderingTests(BootstrapTestCase):
    def test_renders_agents_md_from_detected_stack_and_writes_shims_and_pr_template(self):
        repo = self.monorepo()
        result = self.bootstrap(repo, "--profile", "nasini")

        self.assertEqual(result.returncode, 0, result.stderr)
        agents = (repo / "AGENTS.md").read_text()
        self.assertIn("# myrepo\n", agents)
        self.assertIn("Standards profile: nasini", agents)
        self.assertIn("Stack: Python (backend/), TypeScript (frontend/)", agents)
        commands = agents.split("## Verify\n", 1)[1].splitlines()
        self.assertEqual(
            commands,
            [
                "cd backend && ruff check .",
                "cd backend && ruff format --check .",
                "cd backend && pytest -x -q",
                "cd frontend && npm run lint",
                "cd frontend && npm test",
            ],
        )
        self.assertEqual((repo / "CLAUDE.md").read_text(), "@AGENTS.md\n")
        self.assertEqual((repo / "services" / "api" / "CLAUDE.md").read_text(), "@AGENTS.md\n")
        self.assertEqual((repo / "services" / "web" / "CLAUDE.md").read_text(), "custom web notes\n")
        self.assertEqual((repo / ".github" / "pull_request_template.md").read_text(), "## Summary (nasini)\n")
        self.assertIn("bootstrap: 4 created", result.stdout)

    def test_existing_files_are_never_overwritten_without_force(self):
        repo = self.monorepo()
        write(repo / "AGENTS.md", "mine\n")
        write(repo / "CLAUDE.md", "my claude notes\n")
        write(repo / ".github" / "pull_request_template.md", "my pr template\n")

        result = self.bootstrap(repo, "--profile", "orkia")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((repo / "AGENTS.md").read_text(), "mine\n")
        self.assertEqual((repo / "CLAUDE.md").read_text(), "my claude notes\n")
        self.assertEqual((repo / ".github" / "pull_request_template.md").read_text(), "my pr template\n")
        self.assertIn("skipped", result.stdout)

        forced = self.bootstrap(repo, "--profile", "orkia", "--force")
        self.assertEqual(forced.returncode, 0, forced.stderr)
        self.assertIn("Standards profile: orkia", (repo / "AGENTS.md").read_text())
        self.assertEqual((repo / "CLAUDE.md").read_text(), "@AGENTS.md\n")
        self.assertEqual((repo / ".github" / "pull_request_template.md").read_text(), "my pr template\n")

    def test_dry_run_writes_nothing(self):
        repo = self.monorepo()
        result = self.bootstrap(repo, "--profile", "nasini", "--dry-run")
        self.assertEqual(result.returncode, 0)
        self.assertIn("would create", result.stdout)
        self.assertEqual(git(repo, "status", "--porcelain").stdout, "")

    def test_project_is_named_after_the_remote_not_the_directory(self):
        # A worktree or scratch checkout often lives in a directory with an unrelated name.
        cases = [
            ("scratch-checkout", [("origin", "https://github.com/nasini-organization/real-name.git")], "real-name"),
            ("worktree-1", [("origin", "git@github.com:someone/ssh-name.git")], "ssh-name"),
            ("worktree-2", [("origin", "https://github.com/someone/no-suffix/")], "no-suffix"),
            ("worktree-3", [("aaa", "git@github.com:x/other.git"), ("origin", "git@github.com:x/the-origin.git")], "the-origin"),
            ("local-path-remote", [("origin", "/srv/git/local.git")], "local"),
            ("unparsable-remote", [("origin", "weird")], "unparsable-remote"),
            ("plain-dir-name", [], "plain-dir-name"),
        ]
        for dirname, remotes, expected in cases:
            with self.subTest(dirname):
                repo = init_repo(self.tmp / dirname)
                for name, url in remotes:
                    git(repo, "remote", "add", name, url)
                result = self.bootstrap(repo, "--profile", "nasini")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue((repo / "AGENTS.md").read_text().startswith(f"# {expected}\n"))

    def test_refuses_to_render_an_agents_md_over_100_lines(self):
        write(self.standards / "templates" / "AGENTS.md.tmpl", "line\n" * 101)
        repo = self.monorepo()
        result = self.bootstrap(repo, "--profile", "nasini")
        self.assertEqual(result.returncode, 1)
        self.assertIn("101 lines", result.stderr)
        self.assertEqual(git(repo, "status", "--porcelain").stdout, "", "nothing may be written on refusal")


class ProfileDetectionTests(BootstrapTestCase):
    def profile_of(self, name, remote):
        repo = init_repo(self.tmp / name)
        if remote:
            git(repo, "remote", "add", "origin", remote)
        result = self.bootstrap(repo, "--dry-run")
        match = re.search(r"^profile\s+(\w+)", result.stdout, re.MULTILINE)
        return result, match.group(1) if match else None

    def test_auto_picks_the_profile_from_remote_owner_then_repo_name(self):
        cases = [
            ("a", "https://github.com/nasini-organization/some-service.git", "nasini"),
            ("b", "git@github.com:nasini-organization/orkia-thing.git", "nasini"),
            ("c", "git@github.com:someone/orkia-admin.git", "orkia"),
            ("orkia-local", None, "orkia"),
        ]
        for name, remote, expected in cases:
            with self.subTest(name):
                result, profile = self.profile_of(name, remote)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(profile, expected)

    def test_auto_fails_asking_for_an_explicit_profile_when_unknown(self):
        repo = init_repo(self.tmp / "mystery")
        git(repo, "remote", "add", "origin", "https://github.com/someone/mystery.git")
        result = self.bootstrap(repo)
        self.assertEqual(result.returncode, 2)
        self.assertIn("--profile", result.stderr)
        self.assertFalse((repo / "AGENTS.md").exists())

    def test_missing_repo_path_is_an_error(self):
        result = self.bootstrap(self.tmp / "does-not-exist", "--profile", "nasini")
        self.assertEqual(result.returncode, 1)
        self.assertIn("not a directory", result.stderr)


class RealTemplateTests(BootstrapTestCase):
    def test_shipped_templates_render_within_the_budget_for_both_profiles(self):
        for profile in ("nasini", "orkia"):
            with self.subTest(profile):
                repo = self.monorepo(name=f"real-{profile}")
                result = self.bootstrap(repo, "--profile", profile, root=REPO_ROOT)
                self.assertEqual(result.returncode, 0, result.stderr)
                agents = (repo / "AGENTS.md").read_text()
                self.assertLessEqual(len(agents.splitlines()), 100)
                self.assertIn(f"Standards profile: {profile}", agents)
                self.assertIsNone(re.search(r"\$(project|profile|stacks|verify_commands)\b", agents))
                self.assertIn("cd backend && pytest -x -q", agents)
                self.assertTrue((repo / ".github" / "pull_request_template.md").is_file())


if __name__ == "__main__":
    unittest.main()
