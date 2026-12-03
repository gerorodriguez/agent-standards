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
        # `imported-gamma` stands for a skill imported as authored (not std-*); `drafts` has no SKILL.md.
        for name in ("std-alpha", "std-beta", "imported-gamma"):
            write(self.source / "skills" / name / "SKILL.md", f"# {name}\n")
        write(self.source / "skills" / "drafts" / "notes.md", "not a skill\n")
        self.claude = self.home / ".claude"
        self.settings = self.claude / "settings.json"

    def install(self, *args, home=None, env=None, pass_home=True):
        home_args = ["--home", str(home or self.home)] if pass_home else []
        return subprocess.run(
            [sys.executable, str(self.source / "scripts" / "install.py"), *home_args, *args],
            capture_output=True,
            text=True,
            env={"PATH": str(self.bin), **(env or {})},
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
        self.assertFalse((self.claude / "skills" / "drafts").exists(), "only dirs with a SKILL.md are skills")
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

    def test_every_skill_directory_is_linked_not_only_std_ones(self):
        self.assertEqual(self.install().returncode, 0)
        imported = self.claude / "skills" / "imported-gamma"
        self.assertTrue(imported.is_symlink())
        self.assertEqual(imported.resolve(), (self.source / "skills" / "imported-gamma").resolve())

    def test_existing_real_directory_is_refused_with_advice_and_left_untouched(self):
        mine = write(self.claude / "skills" / "imported-gamma" / "SKILL.md", "my own copy\n")

        result = self.install()

        self.assertEqual(result.returncode, 1)
        self.assertIn("REFUSED", result.stdout)
        self.assertIn("move the existing directory away first", result.stdout)
        self.assertFalse((self.claude / "skills" / "imported-gamma").is_symlink())
        self.assertEqual(mine.read_text(), "my own copy\n")
        self.assertTrue((self.claude / "skills" / "std-alpha").is_symlink(), "other skills are still linked")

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
        self.assertFalse((self.home / ".agents" / "skills" / "drafts").exists())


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

    def test_imported_skill_is_reported_by_check_and_removed_by_uninstall(self):
        self.install()
        listed = self.install("--check")
        self.assertEqual(listed.returncode, 0, listed.stdout)
        self.assertIn("skill imported-gamma", listed.stdout)

        (self.claude / "skills" / "imported-gamma").unlink()
        broken = self.install("--check")
        self.assertEqual(broken.returncode, 1)
        self.assertRegex(broken.stdout, r"MISSING\s+skill imported-gamma")

        self.install()
        self.install("--uninstall")
        self.assertFalse((self.claude / "skills" / "imported-gamma").is_symlink())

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


class TrustTests(InstallTestCase):
    """`--trust OWNER` feeds the allow-list the Stop hook consults before running repo code."""

    def setUp(self):
        super().setUp()
        self.trusted = self.home / ".config" / "agent-standards" / "trusted-owners"

    def test_trust_merges_owners_keeps_existing_lines_and_is_idempotent(self):
        write(self.trusted, "# mine\nnasini-organization")  # no trailing newline on purpose
        first = self.install("--trust", "Orkia-Org", "--trust", "nasini-organization", "--trust", "orkia-org")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(self.trusted.read_text(), "# mine\nnasini-organization\norkia-org\n")
        self.assertTrue((self.claude / "hooks" / "std_verify.py").is_symlink(), "install still runs")

        before = self.snapshot()
        second = self.install("--trust", "orkia-ORG")
        self.assertEqual(second.returncode, 0)
        self.assertIn("already trusted", second.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_trust_creates_the_config_directory(self):
        self.assertFalse(self.trusted.parent.exists())
        self.install("--trust", "acme")
        self.assertEqual(self.trusted.read_text(), "acme\n")

    def test_trust_follows_xdg_config_home_when_home_is_not_overridden(self):
        xdg = self.tmp / "xdg"
        result = self.install("--trust", "acme", pass_home=False, env={"HOME": str(self.home), "XDG_CONFIG_HOME": str(xdg)})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((xdg / "agent-standards" / "trusted-owners").read_text(), "acme\n")
        self.assertFalse(self.trusted.exists())

    def test_invalid_owner_aborts_before_changing_anything(self):
        for bad in ("two words", "a,b", "evil#"):
            with self.subTest(bad):
                result = self.install("--trust", "fine", "--trust", bad)
                self.assertEqual(result.returncode, 1)
                self.assertIn("invalid owner", result.stderr)
                self.assertEqual(list(self.home.iterdir()), [])

    def test_trust_dry_run_writes_nothing(self):
        result = self.install("--trust", "acme", "--dry-run")
        self.assertIn("would trust", result.stdout)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_trust_is_rejected_with_check_and_uninstall(self):
        for mode in ("--check", "--uninstall"):
            with self.subTest(mode):
                self.assertEqual(self.install("--trust", "acme", mode).returncode, 2)

    def test_check_lists_trusted_owners_and_warns_when_the_file_is_missing_without_changing_the_exit_code(self):
        self.install()
        warned = self.install("--check")
        self.assertEqual(warned.returncode, 0, warned.stdout)
        self.assertIn("WARNING", warned.stdout)
        self.assertIn(str(self.trusted), warned.stdout)

        self.install("--trust", "acme", "--trust", "globex")
        listed = self.install("--check")
        self.assertEqual(listed.returncode, 0)
        self.assertIn("trusted owners: acme, globex", listed.stdout)
        self.assertNotIn("WARNING", listed.stdout)

        write(self.trusted, "# nobody yet\n")
        self.assertIn("lists no owners", self.install("--check").stdout)

    def test_uninstall_leaves_the_trusted_owners_file_alone(self):
        self.install("--trust", "acme")
        before = self.trusted.read_text()
        self.install("--uninstall")
        self.assertEqual(self.trusted.read_text(), before)


if __name__ == "__main__":
    unittest.main()
