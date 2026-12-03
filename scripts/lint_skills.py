#!/usr/bin/env python3
"""Lint the skills in this repo against the LLM-first skill style (stdlib only).

Skills named std-* are authored here and get the strict rules. Any other skill
directory is an imported skill kept as authored: only its structure is checked
(SKILL.md exists, frontmatter parses, `name` equals the directory, `description`
is present; folded `>-` and `|` descriptions are fine).

Usage: lint_skills.py [--root PATH]

Prints `file: message` for errors and `file: warning: message` for warnings.
Exit 1 when there is at least one error.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

SECTIONS = [
    "Activation Contract",
    "Hard Rules",
    "Decision Gates",
    "Execution Steps",
    "Output Contract",
    "References",
]
REQUIRED_SECTIONS = {"Activation Contract", "Hard Rules", "Output Contract"}
STRICT_PREFIX = "std-"
BLOCK_SCALARS = {">", "|", ">-", "|-", ">+", "|+"}
NAME_RE = re.compile(r"[a-z0-9-]{1,64}")
KEY_RE = re.compile(r"^([A-Za-z0-9_-]+):[ \t]*(.*)$")
PATH_RE = re.compile(r"(?<![\w./-])((?:references|assets)/[\w./-]+)")
URL_RE = re.compile(r"https?://")

DESCRIPTION_MAX = 250
DESCRIPTION_WARN = 160
TOKENS_WARN = 700
TOKENS_ERROR = 1000
TOKENS_PER_WORD = 1.4

LINE_LIMITS = [
    ("AGENTS.md", 100),
    ("core/constitution.md", 60),
    ("README.md", 80),
]


class Report:
    def __init__(self) -> None:
        self.errors = 0
        self.warnings = 0

    def error(self, file: str, message: str) -> None:
        self.errors += 1
        print(f"{file}: {message}")

    def warn(self, file: str, message: str) -> None:
        self.warnings += 1
        print(f"{file}: warning: {message}")


def split_frontmatter(text: str) -> tuple[list[str], str] | None:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return lines[1:i], "\n".join(lines[i + 1 :])
    return None


def parse_frontmatter(lines: list[str]) -> tuple[dict[str, str], dict[str, str], bool]:
    """Minimal YAML subset: top-level scalars plus a one-level `metadata:` map.

    Returns (top-level raw values, metadata values, description_spans_lines).
    """
    top: dict[str, str] = {}
    meta: dict[str, str] = {}
    multiline_description = False
    current = None
    for line in lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0] in " \t":
            if current == "metadata":
                match = KEY_RE.match(line.strip())
                if match:
                    meta[match.group(1)] = match.group(2).strip().strip("\"'")
            elif current == "description":
                multiline_description = True
            continue
        match = KEY_RE.match(line)
        if match:
            current = match.group(1)
            top[current] = match.group(2).strip()
    return top, meta, multiline_description


def check_description(report: Report, file: str, raw: str, multiline: bool) -> None:
    if multiline or raw in ("", ">", "|", ">-", "|-", ">+", "|+"):
        report.error(file, "description must be ONE physical line")
        return
    if len(raw) < 2 or raw[0] != '"' or raw[-1] != '"':
        report.error(file, "description must be double-quoted")
        return
    inner = raw[1:-1]
    if not inner.startswith("Trigger:"):
        report.error(file, 'description must start with "Trigger:"')
    if len(inner) > DESCRIPTION_MAX:
        report.error(file, f"description is {len(inner)} chars (max {DESCRIPTION_MAX})")
    elif len(inner) > DESCRIPTION_WARN:
        report.warn(file, f"description is {len(inner)} chars (aim for <= {DESCRIPTION_WARN})")


def check_sections(report: Report, file: str, body: str) -> dict[str, str]:
    """Validate section names/order; return {section: text}."""
    lines = body.splitlines()
    headings: list[tuple[str, int]] = []
    in_fence = False
    for i, line in enumerate(lines):
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
        elif not in_fence and line.startswith("## "):
            headings.append((line[3:].strip(), i))

    last_index = -1
    for name, _ in headings:
        if name not in SECTIONS:
            report.error(file, f'unknown section "{name}" (allowed: {", ".join(SECTIONS)})')
            continue
        index = SECTIONS.index(name)
        if index <= last_index:
            report.error(file, f'section "{name}" is out of order or duplicated')
        last_index = max(last_index, index)
    present = {name for name, _ in headings}
    for name in SECTIONS:
        if name in REQUIRED_SECTIONS and name not in present:
            report.error(file, f'missing required section "{name}"')

    texts: dict[str, str] = {}
    for n, (name, start) in enumerate(headings):
        end = headings[n + 1][1] if n + 1 < len(headings) else len(lines)
        texts.setdefault(name, "\n".join(lines[start + 1 : end]))
    return texts


def has_description(top: dict[str, str], multiline: bool) -> bool:
    raw = top.get("description")
    if raw is None:
        return False
    # `description: >-` (or `|`, or an empty value) only counts when text follows on indented lines.
    return multiline if raw == "" or raw in BLOCK_SCALARS else True


def lint_imported(report: Report, file: str, skill_dir: Path, top: dict[str, str], multiline: bool) -> None:
    """Imported skills are kept as authored: structure only."""
    name = top.get("name", "").strip("\"'")
    if not name:
        report.error(file, "frontmatter is missing `name`")
    elif name != skill_dir.name:
        report.error(file, f'name "{name}" must equal the directory name "{skill_dir.name}"')
    if not has_description(top, multiline):
        report.error(file, "frontmatter is missing `description`")


def lint_skill(report: Report, root: Path, skill_dir: Path) -> None:
    skill_md = skill_dir / "SKILL.md"
    file = str(skill_md.relative_to(root))
    if not skill_md.is_file():
        report.error(str(skill_dir.relative_to(root)), "missing SKILL.md")
        return
    parts = split_frontmatter(skill_md.read_text(encoding="utf-8"))
    if parts is None:
        report.error(file, "missing or unterminated frontmatter (--- ... ---)")
        return
    front_lines, body = parts
    top, meta, multiline = parse_frontmatter(front_lines)
    if not skill_dir.name.startswith(STRICT_PREFIX):
        lint_imported(report, file, skill_dir, top, multiline)
        return

    for key in ("name", "description", "license"):
        if not top.get(key):
            report.error(file, f"frontmatter is missing `{key}`")
    for key in ("author", "version"):
        if not meta.get(key):
            report.error(file, f"frontmatter is missing `metadata.{key}`")

    name = top.get("name", "").strip("\"'")
    if name:
        if name != skill_dir.name:
            report.error(file, f'name "{name}" must equal the directory name "{skill_dir.name}"')
        if not NAME_RE.fullmatch(name):
            report.error(file, f'name "{name}" must match ^[a-z0-9-]{{1,64}}$')
    if "description" in top:
        check_description(report, file, top["description"], multiline)

    sections = check_sections(report, file, body)

    tokens = round(len(body.split()) * TOKENS_PER_WORD)
    if tokens > TOKENS_ERROR:
        report.error(file, f"body is ~{tokens} tokens (max {TOKENS_ERROR})")
    elif tokens > TOKENS_WARN:
        report.warn(file, f"body is ~{tokens} tokens (aim for <= {TOKENS_WARN})")

    seen: set[str] = set()
    for match in PATH_RE.finditer(body):
        ref = match.group(1).rstrip(".,;:)")
        if ref not in seen and not (skill_dir / ref).exists():
            report.error(file, f"referenced path does not exist: {ref}")
        seen.add(ref)

    if URL_RE.search(sections.get("References", "")):
        report.error(file, "References section must not contain http(s) URLs (use local references/ files)")


def lint_repo_docs(report: Report, root: Path) -> None:
    targets = [(root / rel, limit) for rel, limit in LINE_LIMITS]
    targets += [(p, 100) for p in sorted((root / "templates").glob("**/AGENTS.md.tmpl"))]
    for path, limit in targets:
        if path.is_file():
            lines = len(path.read_text(encoding="utf-8").splitlines())
            if lines > limit:
                report.error(str(path.relative_to(root)), f"has {lines} lines (max {limit})")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Lint skills and context-file budgets.")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent), help="repo root to lint")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()

    report = Report()
    skills_dir = root / "skills"
    skill_dirs = sorted(p for p in skills_dir.iterdir() if p.is_dir()) if skills_dir.is_dir() else []
    for skill_dir in skill_dirs:
        lint_skill(report, root, skill_dir)
    lint_repo_docs(report, root)

    print(f"lint_skills: {len(skill_dirs)} skill(s), {report.errors} error(s), {report.warnings} warning(s)")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
