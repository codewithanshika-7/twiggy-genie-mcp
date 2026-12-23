from fastapi.responses import FileResponse
from typing import List, Optional
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.database import init_db
from app import services
from app.server import build_mcp_app
from app.agent import run_agent

app = FastAPI(title="Twiggy Genie API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    init_db()


def get_current_user(authorization: Optional[str] = Header(default=None)):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer token")
    token = authorization.split(" ", 1)[1].strip()
    user = services.get_user_by_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid token")
    return user


# ---------- Models ----------
class EvalTokenRequest(BaseModel):
    diet: str = "veg"
    allergens: List[str] = []
    city: str = "Bengaluru"
    budget: int = 500


class AddToCartRequest(BaseModel):
    dish_id: str
    quantity: int = 1


class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    confirm_high_value: bool = False


class ChatRequest(BaseModel):
    history: List[dict]


# ---------- Routes ----------
@app.get("/health")
def health():
    return {"status": "ok", "service": "twiggy-genie"}


@app.post("/api/eval/token")
def create_eval_token(payload: EvalTokenRequest):
    user = services.create_user(
        diet=payload.diet,
        allergens=payload.allergens,
        city=payload.city,
        budget=payload.budget,
    )
    return {"token": user["token"]}


@app.get("/api/restaurants")
def api_search_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    veg_only: bool = False,
    min_rating: Optional[float] = None,
    max_eta: Optional[int] = None,
):
    return services.search_restaurants(city, cuisine, veg_only, min_rating, max_eta)


@app.get("/api/restaurants/{restaurant_id}/menu")
def api_get_menu(restaurant_id: str, max_price: Optional[float] = None, veg_only: bool = False):
    return services.get_menu(restaurant_id, max_price, veg_only)


@app.post("/api/cart/add")
def api_add_to_cart(payload: AddToCartRequest, user=Depends(get_current_user)):
    return services.add_to_cart(user, payload.dish_id, payload.quantity)


@app.get("/api/cart")
def api_view_cart(user=Depends(get_current_user)):
    return services.view_cart(user)


@app.post("/api/orders/preview")
def api_preview_order(user=Depends(get_current_user)):
    return services.preview_order(user)


@app.post("/api/orders/place")
def api_place_order(payload: PlaceOrderRequest, user=Depends(get_current_user)):
    return services.place_order(user, payload.confirmation_id, payload.confirm_high_value)


@app.get("/api/orders/{order_id}")
def api_track_order(order_id: str, user=Depends(get_current_user)):
    return services.track_order(user, order_id)


@app.post("/api/orders/{order_id}/cancel")
def api_cancel_order(order_id: str, user=Depends(get_current_user)):
    return services.cancel_order(user, order_id)


@app.post("/api/chat")
def api_chat(payload: ChatRequest, user=Depends(get_current_user)):
  try:
    return run_agent(user, payload.history)
  except Exception as e:
    err = str(e).lower()
    if "rate_limit" in err or "429" in err:
      msg = (
          "I'm currently experiencing high traffic. Please wait a few seconds"
          " and try your request again."
      )
    elif "failed to parse tool call" in err or "tool_use_failed" in err:
      msg = (
          "I had trouble processing that request. Could you please rephrase it"
          " slightly (for example, specifying the dish or restaurant name)?"
      )
    else:
      msg = (
          "I encountered a temporary issue while processing your request."
          " Please try again in a moment."
      )
    return {
        "reply": msg,
        "tool_calls": [],
        "cart": services.view_cart(user),
    }

@app.get("/")
def serve_ui():
    return FileResponse("static/index.html")


app.mount("/mcp", build_mcp_app())