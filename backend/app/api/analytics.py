"""Wk6 analytics: trends series + clusters + manual aggregate refresh (all cached reads)."""
from fastapi import APIRouter, Depends, Query, Request, Header, HTTPException
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.ratelimit import limiter
from app.db import get_db
from app.models.review import AggregateCache
from app.services.aggregates import compute_summary, compute_trends

router = APIRouter()

# Only these combos are precomputed by refresh and served here — anything else
# would trigger a blocking full-table scan inside a GET, so it 400s instead.
SERVED_TRENDS = {(g, d) for g in ("day", "week") for d in (7, 30, 90)}


@router.get("/dashboard/trends")
def trends(
    request: Request,
    db: Session = Depends(get_db),
    granularity: str = Query("day", pattern="^(day|week)$"),
    days: int = Query(30, ge=7, le=120),
):
    if (granularity, days) not in SERVED_TRENDS:
        raise HTTPException(400, f"trends served for day|week x 7|30|90 — got {granularity}x{days}")
    cached = db.get(AggregateCache, f"trends:{granularity}:{days}")
    if cached:
        return {**cached.payload, "cached": True}
    # cold cache (e.g. first boot): compute inline once, then store
    payload = compute_trends(db, granularity=granularity, days=days)
    db.merge(AggregateCache(key=f"trends:{granularity}:{days}", payload=payload))
    db.commit()
    return {**payload, "cached": False}


@router.get("/dashboard/clusters")
def clusters(request: Request, db: Session = Depends(get_db)):
    cached = db.get(AggregateCache, "clusters")
    if not cached:
        return {"clusters": [], "message": "No open-topic clusters yet — discovery runs after imports."}
    return cached.payload


@router.post("/dashboard/refresh")
@limiter.limit("10/minute")
def refresh(request: Request, x_api_key: str | None = Header(None), db: Session = Depends(get_db)):
    if x_api_key != settings.api_key:
        raise HTTPException(401, "Invalid API key (X-API-Key)")
    agg = compute_summary(db)
    db.merge(AggregateCache(key="dashboard", payload=agg))
    for gran in ("day", "week"):
        for days in (7, 30, 90):
            db.merge(AggregateCache(
                key=f"trends:{gran}:{days}",
                payload=compute_trends(db, granularity=gran, days=days),
            ))
    try:
        from app.services.discovery import run_discovery

        disc = run_discovery(db)
    except Exception as e:
        disc = {"status": "skipped", "reason": str(e)[:200]}
    db.commit()
    return {"dashboard": agg, "discovery": disc}
