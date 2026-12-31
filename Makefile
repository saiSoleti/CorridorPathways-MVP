.PHONY: install db migrate run test lint fmt check

install:
	uv sync

db:
	docker compose up -d db

migrate:
	uv run alembic upgrade head

run:
	uv run uvicorn app.main:app --reload

test:
	uv run pytest -q

lint:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy app

fmt:
	uv run ruff check --fix .
	uv run ruff format .

check: lint test
