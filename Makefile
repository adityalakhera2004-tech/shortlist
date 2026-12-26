# Common tasks. Windows users without make: see scripts/*.bat and the README.
.DEFAULT_GOAL := help
PY ?= python3
VENV := backend/.venv
BIN := $(VENV)/bin

.PHONY: help install dev api web test test-backend test-frontend test-model lint format typecheck bench samples docker-up docker-up-minilm docker-down clean

help:  ## List targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-18s %s\n", $$1, $$2}'

install:  ## Create backend venv (TF-IDF deps + dev tools) and install frontend packages
	$(PY) -m venv $(VENV)
	$(BIN)/pip install -q -r backend/requirements-lite.txt -r backend/requirements-dev.txt
	$(BIN)/python -m nltk.downloader -q stopwords wordnet omw-1.4
	cd frontend && npm ci --no-audit --no-fund

api:  ## Run the API on :8000 (TF-IDF)
	cd backend && SEMANTIC_BACKEND=tfidf .venv/bin/uvicorn app.main:app --reload --port 8000

web:  ## Run the UI on :5173 (proxies /api to :8000)
	cd frontend && npm run dev

test: test-backend test-frontend  ## Run all fast tests

test-backend:  ## Backend tests with coverage
	cd backend && SEMANTIC_BACKEND=tfidf .venv/bin/pytest --cov

test-frontend:  ## Frontend unit tests
	cd frontend && npm test

test-model:  ## Real all-MiniLM-L6-v2 tests (needs requirements.txt + model download)
	cd backend && SHORTLIST_REQUIRE_MODEL=1 .venv/bin/pytest -m model -v

lint:  ## Ruff + ESLint
	cd backend && .venv/bin/ruff check . && .venv/bin/ruff format --check .
	cd frontend && npm run lint

format:  ## Auto-format backend code
	cd backend && .venv/bin/ruff format . && .venv/bin/ruff check --fix .

typecheck:  ## mypy
	cd backend && .venv/bin/mypy app

bench:  ## TF-IDF benchmark with calibration suggestions (ENGINE=transformer for MiniLM)
	cd backend && .venv/bin/python scripts/benchmark.py --engine $(or $(ENGINE),tfidf) --suggest-calibration

samples:  ## Regenerate samples/ (PDF + DOCX resumes, error cases, job descriptions)
	rm -rf samples/tmp && cd backend && .venv/bin/python scripts/generate_sample_resumes.py --out ../samples/tmp --docx --edge-cases --with-jds
	cd samples && mkdir -p resumes/docx error-tests job-descriptions \
	  && mv tmp/*_resume.pdf resumes/ && mv resumes/scanned_resume.pdf resumes/truncated_resume.pdf error-tests/ \
	  && mv tmp/not_really_a.pdf tmp/password_protected.pdf tmp/corrupt_resume.docx tmp/resume.txt error-tests/ \
	  && mv tmp/docx/*.docx resumes/docx/ && mv tmp/job_descriptions/*.txt job-descriptions/ && rm -rf tmp

docker-up:  ## Build and run API + UI in Docker (TF-IDF) at http://localhost:8080
	docker compose up --build

docker-up-minilm:  ## Same, with all-MiniLM-L6-v2 baked into the image
	SHORTLIST_ENGINE=minilm docker compose up --build

docker-down:  ## Stop containers
	docker compose down

clean:  ## Remove caches and build output
	rm -rf backend/.pytest_cache backend/.mypy_cache backend/.ruff_cache backend/.coverage backend/coverage.xml frontend/dist
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
