# Twiggy Genie - System Architecture

## Overview

Twiggy Genie is an AI-powered food-ordering assistant built using FastAPI, SQLite, Groq, and the Model Context Protocol (MCP).

Users can search restaurants, explore menus, manage carts, and place orders through natural-language conversations.

## Tech Stack

- Frontend: HTML, CSS, JavaScript
- Backend: Python, FastAPI
- Database: SQLite
- AI Model: Groq (GPT-OSS 20B)
- MCP: Python MCP SDK
- Deployment: Render

## System Architecture

```text
User
  |
  v
Genie Web Interface
  |
  v
FastAPI Backend
  |
  +--> Groq AI Agent
  |       |
  |       v
  |   Food Ordering Tools
  |
  +--> MCP Server (/mcp)
  |       |
  |       v
  |   Eight MCP Tools
  |
  +--> Commerce Services
          |
          v
      SQLite Database
```

## Main Components

### 1. Commerce Backend

The FastAPI backend handles restaurant searches, menus, user profiles, carts, and orders.

### 2. MCP Server

The MCP server exposes eight tools:

1. search_restaurants
2. get_menu
3. add_to_cart
4. view_cart
5. preview_order
6. place_order
7. track_order
8. cancel_order

### 3. Genie AI Assistant

Genie uses Groq to understand user requests and call food-ordering functions.

It supports restaurant discovery, menu browsing, cart updates, and order confirmation.

### 4. Database

SQLite stores users, restaurants, dishes, carts, order confirmations, and orders.

## Order Flow

1. User searches for food.
2. Genie retrieves restaurant and menu information.
3. User selects dishes.
4. Backend checks dietary restrictions and allergens.
5. Items are added to the cart.
6. Genie previews the order.
7. User confirms the order.
8. Backend validates the confirmation ID and places the order.
9. User can track the simulated delivery status.

## Safety

- Dietary restrictions and allergens are checked in backend code.
- Closed restaurants cannot accept orders.
- Order placement requires a valid confirmation ID.
- Confirmation IDs expire after five minutes.
- Cart changes invalidate previous confirmations.
- High-value orders require additional confirmation.

## Design Decisions

- FastAPI provides a lightweight Python backend.
- SQLite keeps local development simple.
- MCP makes food-ordering tools available to compatible AI assistants.
- Groq powers natural-language interactions.
- Render provides a public deployment for the project.

## Current Limitations

- AI responses may occasionally require clarification.
- Groq API rate limits can affect response speed.
- SQLite persistence on cloud deployments needs improvement.
- Automated evaluation coverage can be expanded.

## Future Improvements

- More reliable multi-turn conversations.
- Faster AI responses.
- Persistent cloud database.
- Real-time order tracking.
- More automated safety tests.