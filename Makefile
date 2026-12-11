.PHONY: setup dev css watch test lint migrate revision seed check

setup:
	uv sync --python 3.13
	npm install
	npm run build
	uv run alembic upgrade head
	uv run python -m scripts.seed

dev:
	uv run uvicorn app.main:app --reload --port 8000

css:
	npm run build

watch:
	npm run watch:css

test:
	uv run pytest

lint:
	uv run ruff check app tests

migrate:
	uv run alembic upgrade head

revision:
	uv run alembic revision --autogenerate -m "$(m)"

seed:
	uv run python -m scripts.seed

check:
	uv run ruff check app tests
	uv run pytest
