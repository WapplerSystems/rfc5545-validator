.PHONY: install test coverage lint clean help

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-15s\033[0m %s\n", $$1, $$2}'

install: ## Install package in editable mode with dev dependencies
	pip install -e ".[dev]"

test: ## Run all tests
	python -m pytest

coverage: ## Run tests with coverage report
	python -m pytest --cov=rfc5545_validator --cov-report=term-missing --cov-report=html

lint: ## Type-check with mypy (if installed)
	python -m mypy src/rfc5545_validator --ignore-missing-imports || true

clean: ## Remove build artifacts and caches
	rm -rf build/ dist/ *.egg-info src/*.egg-info
	rm -rf .pytest_cache htmlcov .coverage
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true

validate: ## Validate a file: make validate FILE=path/to/file.ics
	python -m rfc5545_validator $(FILE)

validate-json: ## Validate with JSON output: make validate-json FILE=path/to/file.ics
	python -m rfc5545_validator $(FILE) --format json
