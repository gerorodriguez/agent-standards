"""Behavior tests for scripts/lint_skills.py: fixture trees, one violating each rule."""

from __future__ import annotations

import subprocess
import sys
import unittest

from helpers import REPO_ROOT, SandboxTestCase, write

LINT = REPO_ROOT / "scripts" / "lint_skills.py"

VALID = """---
name: std-demo
description: "Trigger: demo scenario. Do the demo thing when asked."
license: Apache-2.0
metadata:
  author: "tester"
  version: "1.0"
---

## Activation Contract

Use when demoing. See `references/guide.md` and `assets/tpl.txt`.

## Hard Rules

- Do the thing.

## Output Contract

Report evidence.

## References

- `references/guide.md`
"""

DESCRIPTION = 'description: "Trigger: demo scenario. Do the demo thing when asked."\n'


def swap(old: str, new: str):
    def mutate(text: str) -> str:
        assert old in text, old
        return text.replace(old, new)

    return mutate


def padded(words: int):
    return swap("- Do the thing.\n", "- " + " ".join(["word"] * words) + "\n")


# (case name, directory name, text mutation, expected message fragment)
VIOLATIONS = [
    ("no frontmatter", "std-demo", lambda t: t.split("---\n", 2)[2], "frontmatter"),
    ("no license", "std-demo", swap("license: Apache-2.0\n", ""), "`license`"),
    ("no author", "std-demo", swap('  author: "tester"\n', ""), "`metadata.author`"),
    ("no version", "std-demo", swap('  version: "1.0"\n', ""), "`metadata.version`"),
    ("name differs from dir", "std-demo", swap("name: std-demo", "name: std-other"), "must equal the directory"),
    ("name charset", "Std_Demo", swap("name: std-demo", "name: Std_Demo"), "must match"),
    (
        "description on several lines",
        "std-demo",
        swap(DESCRIPTION, "description: >\n  Trigger: demo scenario.\n"),
        "ONE physical line",
    ),
    ("description unquoted", "std-demo", swap(DESCRIPTION, "description: Trigger: demo\n"), "double-quoted"),
    ("description without Trigger", "std-demo", swap(DESCRIPTION, 'description: "Use when demoing"\n'), "Trigger:"),
    (
        "description too long",
        "std-demo",
        swap(DESCRIPTION, 'description: "Trigger: ' + "a" * 300 + '"\n'),
        "max 250",
    ),
    (
        "sections out of order",
        "std-demo",
        swap("## Activation Contract\n", "## Output Contract\n\nx\n\n## Activation Contract\n"),
        "out of order",
    ),
    ("missing required section", "std-demo", swap("## Output Contract\n\nReport evidence.\n\n", ""), "Output Contract"),
    ("Keywords section", "std-demo", swap("## References\n", "## Keywords\n\nfoo\n\n## References\n"), "Keywords"),
    ("body over budget", "std-demo", padded(800), "tokens (max 1000)"),
    ("missing referenced file", "std-demo", swap("`assets/tpl.txt`", "`assets/missing.txt`"), "assets/missing.txt"),
    ("URL in References", "std-demo", swap("- `references/guide.md`\n", "- https://example.com/doc\n"), "URL"),
]


class LintTestCase(SandboxTestCase):
    def lint(self, root=None):
        return subprocess.run(
            [sys.executable, str(LINT), "--root", str(root or self.tmp / "tree")],
            capture_output=True,
            text=True,
        )

    def tree(self, skill_text: str = VALID, dirname: str = "std-demo", name: str = "tree"):
        root = self.tmp / name
        write(root / "skills" / dirname / "SKILL.md", skill_text)
        write(root / "skills" / dirname / "references" / "guide.md", "guide\n")
        write(root / "skills" / dirname / "assets" / "tpl.txt", "tpl\n")
        return root


class SkillRuleTests(LintTestCase):
    def test_valid_skill_passes(self):
        result = self.lint(self.tree())
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("1 skill(s), 0 error(s)", result.stdout)

    def test_empty_or_missing_skills_dir_passes(self):
        (self.tmp / "tree" / "skills").mkdir(parents=True)
        self.assertEqual(self.lint().returncode, 0)
        other = self.tmp / "no-skills-at-all"
        other.mkdir()
        self.assertEqual(self.lint(other).returncode, 0)

    def test_each_rule_violation_fails_with_a_message_naming_the_file(self):
        for n, (case, dirname, mutate, fragment) in enumerate(VIOLATIONS):
            with self.subTest(case):
                root = self.tree(mutate(VALID), dirname, name=f"case-{n}")
                result = self.lint(root)
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn(f"skills/{dirname}/SKILL.md: ", result.stdout)
                self.assertIn(fragment, result.stdout)

    def test_directory_without_skill_md_fails(self):
        write(self.tmp / "tree" / "skills" / "std-empty" / "notes.txt", "x")
        result = self.lint()
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing SKILL.md", result.stdout)

    def test_soft_limits_warn_without_failing(self):
        long_description = swap(DESCRIPTION, 'description: "Trigger: ' + "a" * 180 + '"\n')
        root = self.tree(padded(520)(long_description(VALID)))  # roughly 790 tokens
        result = self.lint(root)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(result.stdout.count("warning:"), 2)


class ContextBudgetTests(LintTestCase):
    def test_context_files_over_their_line_budget_fail(self):
        budgets = {"AGENTS.md": 100, "core/constitution.md": 60, "README.md": 80, "templates/AGENTS.md.tmpl": 100}
        for n, (rel, limit) in enumerate(budgets.items()):
            with self.subTest(rel):
                root = self.tmp / f"case-{n}"
                write(root / rel, "line\n" * limit)
                self.assertEqual(self.lint(root).returncode, 0, "exactly at the budget is fine")
                write(root / rel, "line\n" * (limit + 1))
                result = self.lint(root)
                self.assertEqual(result.returncode, 1)
                self.assertIn(f"{rel}: has {limit + 1} lines (max {limit})", result.stdout)


if __name__ == "__main__":
    unittest.main()
