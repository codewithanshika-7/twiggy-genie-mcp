# 🍽️ Twiggy Genie — MCP Food Ordering Assistant

Twiggy Genie is an AI-powered food ordering assistant that allows users to discover restaurants, explore menus, manage carts, and place orders through natural-language conversations.

Built with FastAPI, Groq, SQLite, and the Model Context Protocol (MCP).

## 🚀 Live Demo

**[Try Twiggy Genie Live](https://twiggy-genie-mcp-qpb2.onrender.com)**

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
git clone [https://github.com/codewithanshika-7/twiggy-genie-mcp.git](https://github.com/codewithanshika-7/twiggy-genie-mcp.git)
cd twiggy-genie-mcp