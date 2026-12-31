.PHONY: setup test demo lint compose
setup:
	uv sync --frozen --extra dev --extra explain
test:
	uv run --frozen --extra dev pytest --cov=stocksoon --cov-report=term-missing
demo:
	uv run --frozen --extra explain python -m stocksoon demo
lint:
	uv run --frozen --extra dev ruff check .
	uv run --frozen --extra dev ruff format --check .
compose:
	docker compose up --build
