"""Behavior tests for scripts/install.py: run it as a subprocess against a fake home,
using a throwaway copy of the repo layout as the install source."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

from helpers import REPO_ROOT, SandboxTestCase, write

OUR_GROUP = {"hooks": [{"type": "command", "command": 'python3 "$HOME/.claude/hooks/std_verify.py"', "timeout": 600}]}
OTHER_STOP_GROUP = {"hooks": [{"type": "command", "command": "~/bin/notify-me.sh"}]}


class InstallTestCase(SandboxTestCase):
    def setUp(self):
        super().setUp()
        self.source = self.tmp / "standards"
        (self.source / "scripts").mkdir(parents=True)
        (self.source / "hooks").mkdir()
        shutil.copy(REPO_ROOT / "scripts" / "install.py", self.source / "scripts" / "install.py")
        shutil.copy(REPO_ROOT / "hooks" / "std_verify.py", self.source / "hooks" / "std_verify.py")
        for name in ("std-alpha", "std-beta", "not-ours"):
            write(self.source / "skills" / name / "SKILL.md", f"# {name}\n")
        self.claude = self.home / ".claude"
        self.settings = self.claude / "settings.json"

    def install(self, *args, home=None):
        return subprocess.run(
            [sys.executable, str(self.source / "scripts" / "install.py"), "--home", str(home or self.home), *args],
            capture_output=True,
            text=True,
            env={"PATH": str(self.bin)},
        )

    def settings_json(self) -> dict:
        return json.loads(self.settings.read_text(encoding="utf-8"))

    def backups(self) -> list[Path]:
        return sorted(self.claude.glob("settings.json.bak-std-*"))

    def snapshot(self) -> dict[str, str]:
        out = {}
        for path in sorted(self.home.rglob("*")):
            rel = str(path.relative_to(self.home))
            out[rel] = f"-> {path.readlink()}" if path.is_symlink() else ("dir" if path.is_dir() else path.read_text())
        return out


class InstallTests(InstallTestCase):
    def test_install_links_skills_and_hook_and_appends_one_hook_group(self):
        original = {
            "model": "opus",
            "hooks": {
                "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "guard.sh"}]}],
                "Stop": [OTHER_STOP_GROUP],
            },
            "env": {"NOMBRE": "Gerónimo"},
        }
        write(self.settings, json.dumps(original, indent=4, ensure_ascii=False) + "\n")
        original_bytes = self.settings.read_bytes()

        result = self.install()

        self.assertEqual(result.returncode, 0, result.stderr)
        for skill in ("std-alpha", "std-beta"):
            link = self.claude / "skills" / skill
            self.assertTrue(link.is_symlink())
            self.assertEqual(link.resolve(), (self.source / "skills" / skill).resolve())
        self.assertFalse((self.claude / "skills" / "not-ours").exists())
        hook_link = self.claude / "hooks" / "std_verify.py"
        self.assertEqual(hook_link.resolve(), (self.source / "hooks" / "std_verify.py").resolve())
        self.assertFalse((self.home / ".agents").exists())

        updated = self.settings_json()
        self.assertEqual(list(updated), ["model", "hooks", "env"], "key order preserved")
        self.assertEqual(updated["env"], original["env"])
        self.assertEqual(updated["hooks"]["PreToolUse"], original["hooks"]["PreToolUse"])
        self.assertEqual(updated["hooks"]["Stop"], [OTHER_STOP_GROUP, OUR_GROUP])
        self.assertIn('\n    "model"', self.settings.read_text(encoding="utf-8"), "indent of the file is reused")
        self.assertIn("Gerónimo", self.settings.read_text(encoding="utf-8"))

        (backup,) = self.backups()
        self.assertEqual(backup.read_bytes(), original_bytes)

    def test_missing_settings_file_is_created_without_a_backup(self):
        self.assertEqual(self.install().returncode, 0)
        self.assertEqual(self.settings_json(), {"hooks": {"Stop": [OUR_GROUP]}})
        self.assertEqual(self.backups(), [])

    def test_second_run_changes_nothing(self):
        write(self.settings, '{"model": "opus"}\n')
        self.install()
        before = self.snapshot()
        second = self.install()
        self.assertEqual(second.returncode, 0)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(len(self.backups()), 1)
        self.assertEqual(self.settings_json()["hooks"]["Stop"], [OUR_GROUP])

    def test_refuses_to_clobber_existing_entries_but_still_installs_the_rest(self):
        precious = write(self.claude / "skills" / "std-alpha" / "mine.md", "do not delete\n")
        elsewhere = self.tmp / "elsewhere"
        elsewhere.mkdir()
        (self.claude / "skills" / "std-beta").symlink_to(elsewhere)

        result = self.install()

        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout.count("REFUSED"), 2)
        self.assertEqual(precious.read_text(), "do not delete\n")
        self.assertFalse((self.claude / "skills" / "std-alpha").is_symlink())
        self.assertEqual((self.claude / "skills" / "std-beta").resolve(), elsewhere.resolve())
        self.assertTrue((self.claude / "hooks" / "std_verify.py").is_symlink())
        self.assertEqual(self.settings_json()["hooks"]["Stop"], [OUR_GROUP])

    def test_invalid_settings_json_aborts_before_changing_anything(self):
        write(self.settings, "{ this is not json")
        result = self.install()
        self.assertEqual(result.returncode, 1)
        self.assertIn("invalid JSON", result.stderr)
        self.assertEqual(self.settings.read_text(), "{ this is not json")
        self.assertFalse((self.claude / "skills").exists())
        self.assertEqual(self.backups(), [])

    def test_dry_run_prints_the_plan_and_writes_nothing(self):
        result = self.install("--dry-run")
        self.assertEqual(result.returncode, 0)
        self.assertIn("would link", result.stdout)
        self.assertIn("would register", result.stdout)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_agents_dir_is_linked_only_when_present_and_not_disabled(self):
        (self.home / ".agents" / "skills").mkdir(parents=True)
        self.install("--no-agents-dir")
        self.assertEqual(list((self.home / ".agents" / "skills").iterdir()), [])
        self.install()
        self.assertTrue((self.home / ".agents" / "skills" / "std-alpha").is_symlink())
        self.assertFalse((self.home / ".agents" / "skills" / "not-ours").exists())


class UninstallAndCheckTests(InstallTestCase):
    def test_uninstall_removes_only_what_we_installed(self):
        write(self.settings, json.dumps({"hooks": {"Stop": [OTHER_STOP_GROUP]}, "model": "opus"}))
        self.install()
        mine = write(self.claude / "skills" / "my-skill" / "SKILL.md", "mine\n")
        foreign_target = self.tmp / "foreign"
        foreign_target.mkdir()
        (self.claude / "skills" / "foreign-link").symlink_to(foreign_target)

        result = self.install("--uninstall")

        self.assertEqual(result.returncode, 0)
        self.assertFalse((self.claude / "skills" / "std-alpha").is_symlink())
        self.assertFalse((self.claude / "skills" / "std-beta").is_symlink())
        self.assertFalse((self.claude / "hooks" / "std_verify.py").is_symlink())
        self.assertTrue(mine.exists())
        self.assertTrue((self.claude / "skills" / "foreign-link").is_symlink())
        self.assertEqual(self.settings_json(), {"hooks": {"Stop": [OTHER_STOP_GROUP]}, "model": "opus"})

    def test_uninstall_after_a_fresh_install_leaves_empty_settings(self):
        self.install()
        self.install("--uninstall")
        self.assertEqual(self.settings_json(), {})

    def test_check_reports_status_through_its_exit_code(self):
        self.assertEqual(self.install("--check").returncode, 1)
        self.install()
        ok = self.install("--check")
        self.assertEqual(ok.returncode, 0, ok.stdout)
        (self.claude / "skills" / "std-beta").unlink()
        broken = self.install("--check")
        self.assertEqual(broken.returncode, 1)
        self.assertIn("MISSING", broken.stdout)
        self.install()
        self.install("--uninstall")
        self.assertEqual(self.install("--check").returncode, 1)

    def test_uninstall_dry_run_changes_nothing(self):
        self.install()
        before = self.snapshot()
        result = self.install("--uninstall", "--dry-run")
        self.assertIn("would remove", result.stdout)
        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
