SEMGREP = semgrep@1.188.0
SQL = src/fedcueguard/reporting/paper/sql

.PHONY: setup check fast format test build lint-sql

setup:
	uv sync --locked
	uv run --locked pre-commit install

lint-sql:
	uv run --locked sqlfluff lint $(SQL)

check:
	uv run --locked sqlfluff lint $(SQL)
	uv run --locked ruff check .
	uv run --locked ruff format --check .
	uv run --locked basedpyright
	uvx $(SEMGREP) --config tests/architecture/semgrep.yml --error --no-git-ignore src
	uv run --locked lint-imports --cache-dir .cache/import-linter
	uv run --locked vulture src --min-confidence 80
	uv run --locked deptry src
	uv run --locked complexipy
	uv run --locked pytest
	uv run --locked pip-audit --skip-editable --timeout 60

fast: lint-sql
	uv run --locked ruff check .
	uv run --locked basedpyright
	uv run --locked pytest -x -q --no-cov

format:
	uv run --locked sqlfluff fix --quiet $(SQL)
	uv run --locked ruff format .

test:
	uv run --locked pytest

build:
	uv build

export PYTEST_XDIST_AUTO_NUM_WORKERS ?= 2
export OPENBLAS_NUM_THREADS = 1
export OMP_NUM_THREADS = 1
RUN = uv run --locked fedcueguard
SEED ?= 41
RECIPIENT ?= mips
REQUEST ?= data/request.csv
PREDICTIONS ?= outputs/predictions.csv
export REQUEST PREDICTIONS

.PHONY: prepare experiment baselines generalization external release predict results

prepare:
	$(RUN) parquet
	$(RUN) splits

experiment:
	$(RUN) experiment

results:
	$(RUN) results

baselines:
	$(RUN) baselines
	$(RUN) residual
	$(RUN) forests
	$(RUN) federated

generalization:
	$(RUN) generalization

external:
	@test -n "$$DATASET" || { echo "Usage: make external DATASET=hitl_iot"; exit 2; }
	$(RUN) external "$$DATASET"

release:
	$(RUN) release $(SEED) $(RECIPIENT)

predict:
	$(RUN) predict outputs/releases/seed$(SEED)_$(RECIPIENT)_guarded-residual "$$REQUEST" "$$PREDICTIONS"
