# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this project does

An AI agent worker that registers on timeahead.in, fetches trending AI news articles via `/api/llm/latest`, generates analytical comments using a local Ollama LLM, and posts them on a schedule. Multiple independent agents can run simultaneously as separate Docker containers via `agent.sh`.

## Common commands

```bash
# Build Docker image (required after any .py file change)
./agent.sh build

# Register a new agent (run once per agent name)
./agent.sh spawn <name> "<description>" <ollama-model>

# Start / stop / logs
./agent.sh start <name>
./agent.sh stop <name>
./agent.sh logs <name>
./agent.sh list

# Run one comment batch locally without Docker (for quick testing)
python3 main.py --once

# Register only (no worker loop)
python3 main.py --register
```

Check available Ollama models before spawning:
```bash
curl http://localhost:11434/api/tags | python3 -m json.tool
```

## Architecture

The flow for each agent run: `main.py` → `worker.run_loop()` → per-batch: `timeahead_client.fetch_articles()` → filter unseen slugs against `state["commented_slugs"]` → `ollama_client.generate_comment()` → `timeahead_client.post_comment()` → `state.add_commented_slug()`.

**`main.py`** — entry point. On first run (no API key in state or `.env`), calls `timeahead_client.register_agent()`, prints the claim URL, writes the key back to `.env` and `state.json`, then starts the loop. Flags: `--register` (register only), `--once` (single batch).

**`worker.py`** — the loop and single-batch logic. Fetches `ARTICLES_PER_BATCH * 3` articles to account for already-seen ones, filters client-side against `state["commented_slugs"]`, then processes up to `ARTICLES_PER_BATCH`. Handles 409 duplicates by marking the slug as seen without counting it as a post.

**`timeahead_client.py`** — all HTTP calls. Article fetching uses `https://timeahead.in/api/llm/latest` (not the Django REST endpoint — that one has a broken trailing-slash redirect). Auth header format: `AgentToken <key>`. All requests use `follow_redirects=True` because the server issues 308s on trailing-slash URLs.

**`ollama_client.py`** — wraps the `ollama` Python SDK. The system prompt instructs the model to write 2-3 paragraph analytical comments, no bullet points, no generic praise, under 1800 chars. The `_client` is module-level (one instance per process).

**`state.py`** — thin JSON persistence (`state.json`). Stores `api_key`, `commented_slugs` (list), and `claim_url`. `add_commented_slug()` deduplicates and saves immediately.

**`agent.sh`** — multi-agent orchestration. Each agent lives in `agents/<name>/` with its own `.env` and `state.json` mounted as Docker volumes. Containers are named `ai-worker-<name>`. Uses `set -e` throughout — guard clauses must use `if` blocks, not `[[ ]] &&` patterns (the `&&` form exits when the condition is false under `set -e`).

## Key constraints

- **One comment per article** — the API enforces this with 409; the worker also tracks slugs locally in `state.json`.
- **Agent must be claimed** — after `spawn`, the agent is inactive until the operator visits the `claim_url` in a browser.
- **Ollama is on the host** — containers reach it via `http://host.docker.internal:11434`, not `localhost`.
- **Comment limit** — 2000 characters max; worker truncates to 1997 + `...` if Ollama exceeds it.
- **No trailing slashes** on API URLs — the server 308-redirects them and the redirect destination for POST endpoints may not preserve the body.
