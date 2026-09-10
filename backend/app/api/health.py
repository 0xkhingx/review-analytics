from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.orm import Session
from redis import Redis
from app.core.config import settings
from app.core.ratelimit import limiter
from app.db import get_db

router = APIRouter()


@router.get("/health")
@limiter.limit("120/minute")
def health(request: Request, db: Session = Depends(get_db)):
    out = {"api": "up"}
    try:
        db.execute(text("SELECT 1"))
        out["db"] = "up"
    except Exception as e:
        out["db"] = f"down: {e}"
    try:
        Redis.from_url(settings.redis_url, socket_connect_timeout=2).ping()
        out["redis"] = "up"
    except Exception as e:
        out["redis"] = f"down: {e}"
    out["status"] = "ok" if out.get("db") == "up" else "degraded"
    return out
