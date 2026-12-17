install:
	uv sync

data:  # database, documents and search index (first time: a few minutes)
	uv run python scripts/generate_analytics_db.py
	uv run python scripts/download_corpus.py
	uv run python scripts/ingest.py

user:  # create an account for the login page (or change its password)
	uv run python -m creatorops.auth

run:
	HF_HUB_OFFLINE=1 uv run streamlit run app.py

mcp:
	HF_HUB_OFFLINE=1 uv run python -m creatorops.mcp_server.server

test:
	uv run ruff check .
	uv run ruff format --check .
	uv run pytest

eval:
	HF_HUB_OFFLINE=1 uv run python eval/run_retrieval_eval.py
	HF_HUB_OFFLINE=1 uv run python eval/run_agent_eval.py
	HF_HUB_OFFLINE=1 uv run python eval/run_generation_eval.py

.PHONY: install data user run mcp test eval
