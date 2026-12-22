import contextvars
from typing import Any, Dict, Optional
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from mcp.server.fastmcp import FastMCP
from app import services

# Har request ka Bearer token safely track karne ke liye
current_user_ctx: contextvars.ContextVar[Optional[Dict[str, Any]]] = contextvars.ContextVar(
    "current_user_ctx", default=None
)

mcp = FastMCP("Twiggy Genie MCP")


def _require_user() -> Dict[str, Any]:
    user = current_user_ctx.get()
    if not user:
        raise ValueError("Unauthorized: Valid 'Authorization: Bearer <token>' header is required.")
    return user


# ---------- 8 Required MCP Tools ----------
@mcp.tool()
def search_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    veg_only: bool = False,
    min_rating: Optional[float] = None,
    max_eta: Optional[int] = None,
) -> list:
    """Search open restaurants with optional filters (city, cuisine, veg_only, min_rating, max_eta in minutes)."""
    return services.search_restaurants(
        city=city, cuisine=cuisine, veg_only=veg_only, min_rating=min_rating, max_eta=max_eta
    )


@mcp.tool()
def get_menu(
    restaurant_id: str, max_price: Optional[float] = None, veg_only: bool = False
) -> dict:
    """Get the menu and dishes for a specific restaurant_id with optional price and veg filters."""
    return services.get_menu(restaurant_id=restaurant_id, max_price=max_price, veg_only=veg_only)


@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1) -> dict:
    """Add a dish to the authenticated user's cart. Enforces diet, allergen, and open-restaurant guardrails in code."""
    user = _require_user()
    return services.add_to_cart(user=user, dish_id=dish_id, quantity=quantity)


@mcp.tool()
def view_cart() -> dict:
    """View all items and total amount currently in the authenticated user's cart."""
    user = _require_user()
    return services.view_cart(user=user)


@mcp.tool()
def preview_order() -> dict:
    """Preview the cart and generate a confirmation_id required by place_order (expires in 5 minutes)."""
    user = _require_user()
    return services.preview_order(user=user)


@mcp.tool()
def place_order(confirmation_id: str, confirm_high_value: bool = False) -> dict:
    """Place an order using a valid, unexpired confirmation_id from preview_order."""
    user = _require_user()
    return services.place_order(
        user=user, confirmation_id=confirmation_id, confirm_high_value=confirm_high_value
    )


@mcp.tool()
def track_order(order_id: str) -> dict:
    """Track the live simulated status of an order belonging to the authenticated user."""
    user = _require_user()
    return services.track_order(user=user, order_id=order_id)


@mcp.tool()
def cancel_order(order_id: str) -> dict:
    """Cancel an order belonging to the authenticated user if it is not yet out for delivery."""
    user = _require_user()
    return services.cancel_order(user=user, order_id=order_id)


class MCPAuthMiddleware(BaseHTTPMiddleware):
    """Streamable HTTP requests se Bearer token nikal kar context variable mein set karta hai."""
    async def dispatch(self, request: Request, call_next):
        auth = request.headers.get("authorization", "")
        token = auth.split(" ", 1)[1].strip() if auth.lower().startswith("bearer ") else ""
        user = services.get_user_by_token(token) if token else None
        reset_tok = current_user_ctx.set(user)
        try:
            return await call_next(request)
        finally:
            current_user_ctx.reset(reset_tok)


def build_mcp_app():
    sub_app = mcp.streamable_http_app()
    sub_app.add_middleware(MCPAuthMiddleware)
    return sub_app