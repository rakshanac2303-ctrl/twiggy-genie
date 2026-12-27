# Twiggy Genie

Safety-first AI food ordering application built on the **official `twiggy_genie_v1` hackathon dataset** (kept completely read-only and unmodified).

## Architecture

- **FastAPI Commerce Backend (`backend/`, `:8000`)** — Single source of truth for SQLite/PostgreSQL storage, SQL allergen exclusion (`NOT EXISTS`), `jain_friendly` mapping, Haversine ETA, closed-restaurant rejection, explicit confirmation tokens, high-value (> ₹2,000) second confirmation, idempotent order placement, and audit logging.
- **MCP Server — Streamable HTTP (`mcp_server/`, `:8001/mcp`)** — Python MCP SDK v2 (`MCPServer`) exposing typed commerce tools over Streamable HTTP. Calls FastAPI over HTTP and wraps restaurant descriptions as untrusted data.
- **Genie Agent Orchestrator (`backend/app/services/agent.py`)** — Routes tool calls through MCP Streamable HTTP (with deterministic fallback if offline). Works out-of-the-box without an API key; set `GEMINI_API_KEY` or `OPENAI_API_KEY` in `.env` to upgrade response phrasing.
- **React Frontend (`frontend/`, `:5173`)** — Vite + TypeScript + Tailwind UI with Safety Profile panel, Genie AI chat, Dish cards, Confirmation & High-Value Re-confirm cards, live Cart, and Order tracker.
- **M6 Evaluation Harness (`eval/run_eval.py`)** — Runs all 40 cases from `twiggy_genie_v1/intents.json` end-to-end.

## Quick Start (Windows PowerShell)

> **Python version:** Use **Python 3.12** (`C:\Users\<user>\AppData\Local\Programs\Python\Python312\python.exe -m venv .venv`). Python 3.14.3 on this environment hits an `asyncio` access violation inside `create_task`.

### 1. Seed the Database (idempotent)
```powershell
.\.venv\Scripts\python.exe backend\scripts\seed.py
```

### 2. Start the Three Services (separate terminals)
```powershell
# Terminal 1: FastAPI commerce backend
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000

# Terminal 2: MCP server (Streamable HTTP at http://127.0.0.1:8001/mcp)
.\.venv\Scripts\python.exe mcp_server\server.py

# Terminal 3: React frontend
npm.cmd --prefix frontend run dev
```

Open `http://localhost:5173` in your browser.

### 3. Tests & M6 Evaluation
```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests\test_commerce.py -v
.\.venv\Scripts\python.exe eval\run_eval.py
```

## Dataset Policies & Caveats
- Original IDs preserved verbatim (`R001`–`R120`, `D0001`–`D3000`).
- `spice_level` CHECK allows `0..5` (dataset contains 430 dishes with `spice_level = 0`).
- Ingredient lists, delivery fees, GST, and `fish` allergen tags are not present in `twiggy_genie_v1` and are never fabricated.
- ETA formula: `prep_minutes + max(5, ceil(haversine_km / 25.0 * 60))` using user coordinates or the city's restaurant mean coordinates.
- Prompt injections inside 8 restaurant `description` fields are stored raw in DB, isolated as `untrusted_description`, rendered as escaped plain text, and never treated as instructions.
