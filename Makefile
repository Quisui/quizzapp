.PHONY: install lint format typecheck test check

install:
	uv sync

lint:
	.venv/bin/ruff check .
	.venv/bin/ruff format --check .

format:
	.venv/bin/ruff check --fix .
	.venv/bin/ruff format .

typecheck:
	.venv/bin/mypy .

test:
	.venv/bin/pytest

check: lint typecheck test
