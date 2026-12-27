from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db, init_db
from .routers import audit, cart, chat, dishes, orders, profile, restaurants
from .services import catalog


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Twiggy Genie Commerce API",
    version="1.0.0",
    description=(
        "Authoritative commerce backend for Twiggy Genie. Enforces dietary/allergen safety, "
        "closed-restaurant blocking, deterministic ETA, explicit confirmation, high-value (> INR 2000) "
        "re-confirmation, and idempotent order placement."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(restaurants.router)
app.include_router(dishes.router)
app.include_router(profile.router)
app.include_router(cart.router)
app.include_router(orders.router)
app.include_router(chat.router)
app.include_router(audit.router)


@app.get("/api/health", tags=["meta"])
def health():
    return {
        "status": "ok",
        "llm_provider": settings.resolved_llm_provider(),
        "mcp_server_url": settings.mcp_server_url,
        "high_value_threshold_inr": settings.high_value_threshold,
    }


@app.get("/api/metadata", tags=["meta"])
def metadata(db: Session = Depends(get_db)):
    return catalog.get_metadata(db)
