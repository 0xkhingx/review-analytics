import sentry_sdk
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from app.core.config import settings
from app.core.ratelimit import limiter
from app.db import engine
from app.models.review import Base
from app.api import uploads, imports, reviews, corrections, health, analytics

if settings.sentry_dsn:
    sentry_sdk.init(dsn=settings.sentry_dsn)

if settings.env == "dev":
    Base.metadata.create_all(bind=engine)  # dev convenience only; prod uses Alembic

# Loud startup schema check: create_all creates tables but never adds columns,
# so a prod DB that skipped `alembic upgrade head` must fail fast, not 500 later.
def _assert_schema_current() -> None:
    from sqlalchemy import inspect as _inspect

    try:
        cols = {c["name"] for c in _inspect(engine).get_columns("reviews")}
    except Exception as e:
        raise RuntimeError(f"DB schema unreadable — run `alembic upgrade head` ({e})")
    missing = {"content_hash", "sentiment", "topics", "topics_str"} - cols
    if missing:
        raise RuntimeError(f"DB schema behind (missing {sorted(missing)}) — run `alembic upgrade head`")


_assert_schema_current()

app = FastAPI(title="Review Intelligence API", version="0.1.0")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(uploads.router, prefix="/api", tags=["uploads"])
app.include_router(imports.router, prefix="/api", tags=["imports"])
app.include_router(reviews.router, prefix="/api", tags=["reviews"])
app.include_router(corrections.router, prefix="/api", tags=["corrections"])
app.include_router(analytics.router, prefix="/api", tags=["analytics"])
app.include_router(health.router, tags=["health"])


@app.get("/")
def root():
    return {"service": "review-intelligence", "docs": "/docs"}
