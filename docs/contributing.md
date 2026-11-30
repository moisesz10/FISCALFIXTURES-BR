# Contributing

Thank you for your interest in contributing to **FiscalFixtures BR**!

## Golden Rule: Fictional Data Only

- Never submit real company data, real customer CNPJs/CPFs, production access keys, or digital certificates.
- Always use `tpAmb=2` (homologation) and clearly fictional names.

## Development Workflow

```bash
uv sync --all-extras
uv run ruff check src tests
uv run mypy src tests
uv run pytest --cov=fiscalfixtures --cov-report=term-missing
```

See `CONTRIBUTING.md` in the repository root for full contribution guidelines, fixture submission steps, and code style rules.
