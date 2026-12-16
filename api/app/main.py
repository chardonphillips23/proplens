"""PropLens API entry point."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import auth, health, listings, saved_searches

settings = get_settings()

app = FastAPI(
    title="PropLens API",
    version="0.2.0",
    description="Map-based home search with comparable sales and saved-search alerts. "
    "All listing and sales data is generated sample data.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,  # Tokens go in the Authorization header, not cookies.
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(listings.router)
app.include_router(saved_searches.router)
