.PHONY: install test lint demo demo-bad clean

install:
	pip install -e ".[dev]"

test:
	pytest

lint:
	ruff check src tests

demo:
	agent-chaos run -c chaos.toml

demo-bad:
	agent-chaos run -c chaos-no-guard.toml

clean:
	rm -rf reports/*.html reports/*.xml .pytest_cache .ruff_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
