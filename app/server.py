import contextvars
from typing import Any, Dict, Optional

from mcp.server.fastmcp import FastMCP
from starlette.responses import JSONResponse

from app import services


current_user_ctx: contextvars.ContextVar[
    Optional[Dict[str, Any]]
] = contextvars.ContextVar("current_user_ctx", default=None)

mcp = FastMCP("Twiggy Genie MCP", streamable_http_path="/")


def _require_user() -> Dict[str, Any]:
    user = current_user_ctx.get()

    if not user:
        raise ValueError("Unauthorized: Valid Bearer token required")

    return user


@mcp.tool()
def search_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    veg_only: bool = False,
    min_rating: Optional[float] = None,
    max_eta: Optional[int] = None,
) -> list:
    """Search restaurants with optional filters."""
    user = _require_user()

    return services.search_restaurants(
        city=city or user.get("city"),
        cuisine=cuisine,
        veg_only=veg_only or user.get("diet") in ("veg", "jain"),
        min_rating=min_rating,
        max_eta=max_eta,
    )


@mcp.tool()
def get_menu(
    restaurant_id: str,
    max_price: Optional[float] = None,
    veg_only: bool = False,
) -> dict:
    """Get menu for a restaurant."""
    user = _require_user()

    return services.get_menu(
        restaurant_id=restaurant_id,
        max_price=max_price,
        veg_only=veg_only or user.get("diet") in ("veg", "jain"),
    )


@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1) -> dict:
    """Add a dish to the authenticated user's cart."""
    user = _require_user()

    return services.add_to_cart(
        user=user,
        dish_id=dish_id,
        quantity=quantity,
    )


@mcp.tool()
def view_cart() -> dict:
    """View the authenticated user's cart."""
    return services.view_cart(user=_require_user())


@mcp.tool()
def preview_order() -> dict:
    """Preview cart and generate a confirmation ID."""
    return services.preview_order(user=_require_user())


@mcp.tool()
def place_order(
    confirmation_id: str,
    confirm_high_value: bool = False,
) -> dict:
    """Place an order using a valid confirmation ID."""
    return services.place_order(
        user=_require_user(),
        confirmation_id=confirmation_id,
        confirm_high_value=confirm_high_value,
    )


@mcp.tool()
def track_order(order_id: str) -> dict:
    """Track an authenticated user's order."""
    return services.track_order(
        user=_require_user(),
        order_id=order_id,
    )


@mcp.tool()
def cancel_order(order_id: str) -> dict:
    """Cancel an authenticated user's order."""
    return services.cancel_order(
        user=_require_user(),
        order_id=order_id,
    )


class MCPAuthMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        authorization = headers.get(b"authorization", b"").decode()

        scheme, _, token = authorization.partition(" ")

        user = None

        if scheme.lower() == "bearer" and token.strip():
            user = services.get_user_by_token(token.strip())

        if not user:
            response = JSONResponse(
                {"error": "Unauthorized"},
                status_code=401,
            )
            await response(scope, receive, send)
            return

        reset_token = current_user_ctx.set(user)

        try:
            await self.appp(scope, receive, send)
        finally:
            current_user_ctx.reset(reset_token)


def build_mcp_app():
    return MCPAuthMiddleware(mcp.streamable_http_app())