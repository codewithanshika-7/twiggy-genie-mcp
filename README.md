# 🍽️ Twiggy Genie — MCP Food Ordering Assistant

Twiggy Genie is an AI-powered food ordering assistant that allows users to discover restaurants, explore menus, manage carts, and place orders through natural-language conversations.

Built with FastAPI, Groq, SQLite, and the Model Context Protocol (MCP).

## 🚀 Live Demo

**[Try Twiggy Genie Live](https://twiggy-genie-98te.onrender.com)**

Users can interact with Genie directly through the web interface.

## ✨ Features

- **Commerce API:** FastAPI + SQLite backend with restaurant search, menu filtering, cart management, and order processing.
- **Restaurant Dataset:** 120 restaurants and approximately 3,000 dishes across six Indian cities.
- **MCP Server:** Streamable HTTP endpoint with eight food-ordering tools.
- **Genie AI Assistant:** Natural-language food discovery and ordering using Groq.
- **User Profiles:** Dietary preferences, allergens, city, and budget.
- **Safety Guardrails:** Diet and allergen validation, order confirmation IDs, and high-value order checks.
- **Live Cart:** View selected dishes, quantities, and total price.
- **Order Tracking:** Simulated delivery lifecycle from PLACED to DELIVERED.
- **Tool-Call Trace:** Displays the tools used during conversations.

## 🛠️ Tech Stack

| Component | Technology |
|---|---|
| Backend | FastAPI |
| Database | SQLite |
| MCP Server | MCP Python SDK |
| AI Model | Groq (GPT-OSS 20B) |
| Frontend | HTML, CSS, JavaScript |
| Deployment | Render |
| Language | Python |

## ⚙️ Run Locally

### 1. Clone the repository

```bash
git clone https://github.com/codewithanshika-7/twiggy-genie-mcp.git
cd twiggy-genie-mcp
```

### 2. Install dependencies

Install [uv](https://docs.astral.sh/uv/) if needed.

```bash
uv sync
```

### 3. Configure environment variables

Create a `.env` file:

```env
GROQ_API_KEY=your_groq_api_key
```

Never commit your actual API key.

### 4. Initialize the database

```bash
uv run python -m app.seed
```

### 5. Start the application

```bash
uv run uvicorn app.main:app --reload
```

Open:

- **Web App:** http://127.0.0.1:8000
- **API Documentation:** http://127.0.0.1:8000/docs

## 🔑 Getting a Test Token

Automated evaluations can create a fresh user profile using:

**Endpoint:**

```http
POST /api/eval/token
```

**Example request:**

```bash
curl -X POST https://twiggy-genie-98te.onrender.com/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{
    "diet": "veg",
    "allergens": ["peanuts"],
    "city": "Bengaluru",
    "budget": 500
  }'
```

**Expected response format:**

```json
{
  "token": "your_generated_bearer_token"
}
```

Use this token to authenticate requests to the MCP server.

## 🔌 MCP Server

**Endpoint:**

```text
https://twiggy-genie-98te.onrender.com/mcp/
```

**Authentication:**

```http
Authorization: Bearer YOUR_TOKEN
```

### Available MCP Tools

1. `search_restaurants` - Search restaurants using filters.
2. `get_menu` - Retrieve restaurant menus.
3. `add_to_cart` - Add dishes or update quantities.
4. `view_cart` - View the current cart.
5. `preview_order` - Preview the cart and generate a confirmation ID.
6. `place_order` - Place an order using a valid confirmation ID.
7. `track_order` - Track delivery status.
8. `cancel_order` - Cancel eligible orders.

## 🛡️ Safety

Twiggy Genie includes backend checks for:

- Dietary restrictions
- User allergens
- Closed restaurants
- Cart ownership
- Expiring confirmation IDs
- Cart changes after order preview
- High-value order confirmation

Restaurant descriptions are treated as untrusted content.

## 📦 Order Lifecycle

Orders progress through the following simulated states:

PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED

## 👩‍💻 Developer

**Anshika**

GitHub: [codewithanshika-7](https://github.com/codewithanshika-7)

Project Repository: [twiggy-genie-mcp](https://github.com/codewithanshika-7/twiggy-genie-mcp)