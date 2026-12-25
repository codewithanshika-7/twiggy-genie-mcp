import os
import logging
import time

from contextlib import asynccontextmanager
from pathlib import Path
from typing import List, Literal, Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.database import init_db
from app import services
from app.server import build_mcp_app, mcp
from app.agent import run_agent



# LOGGING CONFIGURATION


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)

logger = logging.getLogger(__name__)


# APPLICATION CONFIGURATION


BASE_DIR = Path(__file__).resolve().parent.parent

FRONTEND_URL = os.getenv(
    "FRONTEND_URL",
    "http://localhost:5173"
)

STATIC_DIR = BASE_DIR / "static"


# APPLICATION LIFESPAN

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()

    async with mcp.session_manager.run():
        yield
        
# @asynccontextmanager
# async def lifespan(app: FastAPI):

#     logger.info("Starting Twiggy Genie API")

#     init_db()

#     logger.info("Database initialized successfully")

#     yield

#     logger.info("Shutting down Twiggy Genie API")


# FASTAPI APPLICATION


app = FastAPI(
    title="Twiggy Genie API",
    description=(
        "AI-powered food ordering platform using "
        "FastAPI, MCP, and conversational AI."
    ),
    version="1.1.0",
    lifespan=lifespan
)


# ============================================================
# CORS CONFIGURATION
# ============================================================

allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "ALLOWED_ORIGINS",
        FRONTEND_URL
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


# ============================================================
# AUTHENTICATION
# ============================================================

def get_current_user(
    authorization: Optional[str] = Header(default=None)
):
    """
    Authenticate a user using their Bearer token.
    """

    if not authorization:
        raise HTTPException(
            status_code=401,
            detail="Authentication token is required"
        )

    scheme, separator, token = authorization.partition(" ")

    if (
        not separator
        or scheme.lower() != "bearer"
        or not token.strip()
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid Authorization header"
        )

    user = services.get_user_by_token(token.strip())

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired authentication token"
        )

    return user


# ============================================================
# PYDANTIC REQUEST MODELS
# ============================================================

class EvalTokenRequest(BaseModel):

    diet: Literal[
        "veg",
        "jain",
        "eggetarian",
        "nonveg"
    ] = "veg"

    allergens: List[str] = Field(default_factory=list)

    city: str = Field(
        default="Bengaluru",
        min_length=2,
        max_length=100
    )

    budget: int = Field(
        default=500,
        ge=1
    )


class AddToCartRequest(BaseModel):

    dish_id: str = Field(
        min_length=1
    )

    quantity: int = Field(
        default=1,
        ge=1,
        le=30
    )


class PlaceOrderRequest(BaseModel):

    confirmation_id: str = Field(
        min_length=1
    )

    confirm_high_value: bool = False


class ChatRequest(BaseModel):

    history: List[dict] = Field(
        default_factory=list
    )


# ============================================================
# HEALTH CHECK
# ============================================================

@app.get("/health", tags=["System"])
def health():

    return {
        "status": "ok",
        "service": "twiggy-genie",
        "version": "1.1.0"
    }


# ============================================================
# EVALUATION TOKEN
# ============================================================

@app.post("/api/eval/token", tags=["Authentication"])
def create_eval_token(payload: EvalTokenRequest):

    user = services.create_user(
        diet=payload.diet,
        allergens=payload.allergens,
        city=payload.city,
        budget=payload.budget,
    )

    return {
        "token": user["token"]
    }


# ============================================================
# RESTAURANT SEARCH
# ============================================================

@app.get("/api/restaurants", tags=["Restaurants"])
def api_search_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    veg_only: bool = False,
    min_rating: Optional[float] = None,
    max_eta: Optional[int] = None,
):

    return services.search_restaurants(
        city,
        cuisine,
        veg_only,
        min_rating,
        max_eta
    )


# ============================================================
# RESTAURANT MENU
# ============================================================

@app.get(
    "/api/restaurants/{restaurant_id}/menu",
    tags=["Restaurants"]
)
def api_get_menu(
    restaurant_id: str,
    max_price: Optional[float] = None,
    veg_only: bool = False
):

    return services.get_menu(
        restaurant_id,
        max_price,
        veg_only
    )


# ============================================================
# CART MANAGEMENT
# ============================================================

@app.post("/api/cart/add", tags=["Cart"])
def api_add_to_cart(
    payload: AddToCartRequest,
    user=Depends(get_current_user)
):

    return services.add_to_cart(
        user,
        payload.dish_id,
        payload.quantity
    )


@app.get("/api/cart", tags=["Cart"])
def api_view_cart(
    user=Depends(get_current_user)
):

    return services.view_cart(user)


# ============================================================
# ORDER PREVIEW
# ============================================================

@app.post("/api/orders/preview", tags=["Orders"])
def api_preview_order(
    user=Depends(get_current_user)
):

    return services.preview_order(user)


# ============================================================
# PLACE ORDER
# ============================================================

@app.post("/api/orders/place", tags=["Orders"])
def api_place_order(
    payload: PlaceOrderRequest,
    user=Depends(get_current_user)
):

    return services.place_order(
        user,
        payload.confirmation_id,
        payload.confirm_high_value
    )


# ============================================================
# ORDER TRACKING
# ============================================================

@app.get("/api/orders/{order_id}", tags=["Orders"])
def api_track_order(
    order_id: str,
    user=Depends(get_current_user)
):

    return services.track_order(
        user,
        order_id
    )


# ============================================================
# ORDER CANCELLATION
# ============================================================

@app.post(
    "/api/orders/{order_id}/cancel",
    tags=["Orders"]
)
def api_cancel_order(
    order_id: str,
    user=Depends(get_current_user)
):

    return services.cancel_order(
        user,
        order_id
    )


# ============================================================
# GENIE AI CHAT
# ============================================================

@app.post("/api/chat", tags=["Genie AI"])
def api_chat(
    payload: ChatRequest,
    user=Depends(get_current_user)
):

    try:
        start_time = time.perf_counter()

        result = run_agent(
            user,
            payload.history
        )
        elapsed = time.perf_counter() - start_time
        logger.info(
            "Genie response completed in %.2f seconds",
            elapsed
        )
        return result

    except Exception as error:

        logger.exception(
            "Genie agent failed while processing a chat request"
        )

        error_message = str(error).lower()

        if (
            "rate_limit" in error_message
            or "429" in error_message
        ):

            reply = (
                "I'm currently experiencing high traffic. "
                "Please try again shortly."
            )

        elif (
            "failed to parse tool call" in error_message
            or "tool_use_failed" in error_message
        ):

            reply = (
                "I couldn't understand part of your request. "
                "Could you rephrase it or specify the "
                "dish or restaurant name?"
            )

        else:

            reply = (
                "Something went wrong while processing "
                "your request. Please try again."
            )

        try:
            current_cart = services.view_cart(user)

        except Exception:

            logger.exception(
                "Unable to retrieve cart after agent failure"
            )

            current_cart = None

        return {
            "reply": reply,
            "tool_calls": [],
            "cart": current_cart
        }


# ============================================================
# FRONTEND
# ============================================================

@app.get("/", tags=["Frontend"])
def serve_ui():

    index_file = STATIC_DIR / "index.html"

    if not index_file.is_file():

        raise HTTPException(
            status_code=404,
            detail="Frontend index.html not found"
        )

    return FileResponse(index_file)


# ============================================================
# MCP SERVER
# ============================================================

app.mount(
    "/mcp",
    build_mcp_app()
)