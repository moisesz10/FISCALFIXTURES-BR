.PHONY: install dev test cov lint format typecheck check clean docs

install:
	uv sync

dev:
	uv sync --all-extras

test:
	uv run pytest

cov:
	uv run pytest --cov=fiscalfixtures --cov-report=term-missing --cov-report=xml

lint:
	uv run ruff check src tests

format:
	uv run ruff format src tests

typecheck:
	uv run mypy src tests

check: lint typecheck cov

docs:
	uv run mkdocs build --strict

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache htmlcov dist build site .coverage coverage.xml
