# Contributing to FiscalFixtures BR

Thank you for your interest in contributing to **FiscalFixtures BR**! We welcome bug reports, new fictional XML fixtures, testing scenarios, documentation improvements, and code contributions.

## Golden Rule: Fictional Data Only

- **NEVER** submit real company data, real customer CNPJs/CPFs, real addresses, production access keys, or digital certificates (`.pfx`, `.p12`, private keys).
- Always use `tpAmb=2` (homologation) and clearly fictional names (e.g., `EMPRESA FICTICIA DE TESTE LTDA`).

## Getting Started

1. Fork the repository on GitHub.
2. Clone your fork and create a feature branch:
   ```bash
   git checkout -b feat/my-new-fixture
   ```
3. Set up the development environment with `uv`:
   ```bash
   uv sync --all-extras
   ```
4. Install pre-commit hooks (optional, recommended):
   ```bash
   uv run pre-commit install
   ```

## Running Tests and Quality Checks

Every pull request must pass all automated checks:

```bash
uv run ruff check src tests
uv run mypy src tests
uv run pytest --cov=fiscalfixtures --cov-report=term-missing
```

## Adding a New Fixture

1. Place your fictional XML file in `src/fiscalfixtures/data/fixtures/<doc_type>/` (and optionally mirror it in `examples/` or `invalid-examples/`).
2. Add an entry to `src/fiscalfixtures/data/fixtures/manifest.json` with:
   - `id`, `document_type`, `description`, `scenario`, `layout_version`, `created_at`, `expected_valid`, `documentation`, and `filename`.
3. Verify that `tests/integration/test_end_to_end.py` passes (it automatically validates every fixture in `manifest.json` against its `expected_valid` flag).

## Code Style

- Follow PEP 8 / Ruff formatting (`line-length = 100`).
- Use full Python 3.11+ type hints (`mypy --strict` must pass).
- Write clear docstrings for public classes, functions, and models.

## Reporting Bugs

Please open an issue using the Bug Report template and include:
- Python version and OS
- Steps to reproduce
- Expected vs. actual behavior
