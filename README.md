# Twiggy Genie — MCP Food Ordering Assistant
## Live Demo
Try it live here: [Twiggy Genie — Live App](https://twiggy-genie-mcp-1.onrender.com)

MCP-based food ordering backend, authenticated `/mcp` server (8 typed tools), and **Genie** AI chat UI with code-level guardrails.

## Features
- **Commerce API (FastAPI + SQLite):** 120 restaurants & 3,000 dishes, filters, ETA calculation, and simulated order lifecycle (`PLACED` → `ACCEPTED` → `PREPARING` → `OUT_FOR_DELIVERY` → `DELIVERED`).
- **MCP Server (`/mcp`):** Streamable HTTP endpoint with Bearer token auth and 8 typed tools (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`).
- **Genie Web UI (`#c85656` theme):** Chat interface with live cart panel and visible MCP tool-call trace.
- **Guardrails in Code:** Diet & allergen enforcement in `add_to_cart`, expiring `confirmation_id` required for `place_order`, >₹2,000 high-value confirmation, and restaurant description sanitization.

## Quick Start

```bash
uv venv
.venv\Scripts\activate
uv add fastapi uvicorn pydantic "mcp<2" groq python-dotenv
python -m app.seed
uvicorn app.main:app --reload
```

Open `[http://127.0.0.1:8000](http://127.0.0.1:8000)` for the Genie UI and `[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)` for API docs.

## Getting a Test Token (Automated Eval Contract)

```bash
curl -X POST http://127.0.0.1:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet": "veg", "allergens": ["peanuts"], "city": "Bengaluru", "budget": 500}'
```