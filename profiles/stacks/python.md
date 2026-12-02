# Stack profile: python

Conventions for Python repos. Facts come from `app-conciliaciones` (`backend/pyproject.toml`) unless marked **Proposal**.

## Tooling

| Concern | Convention |
| --- | --- |
| Environment | `uv`; commit `uv.lock`; run tools as `uv run <tool>`. |
| Lint and format | `ruff`. Conciliaciones config: `line-length = 100`, `target-version = "py312"`, rules `E, F, I, B, UP, SIM`, isort `known-first-party = ["app"]`. |
| Tests | `pytest`, `testpaths = ["tests"]`; tests mirror the layers (`tests/domain`, `tests/adapters`, per-context folders). |
| Boundaries | `import-linter` contract: see `skills/std-architecture/assets/importlinter-contract.toml`. **Proposal:** not yet configured in any NASINI repo. |
| Typing | GAP: no typing tool (mypy, pyright) is configured in `app-conciliaciones` or `OMS-Backend`. Not a rule yet; choosing one is open. |

## Verify

```sh
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

The Stop hook (`hooks/std_verify.py`) runs `ruff check .` and `ruff format --check .` when ruff is configured, and `pytest -x -q` when a `tests/` directory or `[tool.pytest` exists. It uses `uv run` when `uv.lock` exists and `uv` is on PATH.

## Rules

- Keep tests behavior-first; use real in-memory SQLite or a test database for persistence, not mocks of internal collaborators.
- Keep `domain` free of SQLAlchemy, FastAPI, httpx and other IO or framework imports.
- Run `uv run ruff format .` before committing; the format check fails otherwise.
