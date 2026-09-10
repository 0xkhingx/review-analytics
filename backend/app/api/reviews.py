from datetime import datetime
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select, or_, func
from sqlalchemy.orm import Session
from app.core.ratelimit import limiter
from app.db import get_db, engine
from app.models.review import Review, AggregateCache
from app.services.aggregates import template_narrative

router = APIRouter()
IS_PG = engine.dialect.name == "postgresql"


def _serialize(r: Review) -> dict:
    return {
        "id": r.id, "source": r.source, "author": r.author, "text": r.text[:500],
        "rating": r.rating, "created_at": r.created_at.isoformat() if r.created_at else None,
        "sentiment": r.corrected_sentiment or r.sentiment, "topics": r.corrected_topics or r.topics,
        "open_cluster": r.open_cluster,
    }


@router.get("/reviews")
@limiter.limit("60/minute")
def list_reviews(
    request: Request,
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1), limit: int = Query(20, ge=1, le=100),
    search: str | None = None, sentiment: str | None = None, topic: str | None = None,
    source: str | None = None, rating_min: float | None = None, rating_max: float | None = None,
    date_from: datetime | None = None, date_to: datetime | None = None,
):
    q = select(Review).order_by(Review.created_at.desc())
    if search:
        if IS_PG:  # real FTS on postgres; ILIKE fallback elsewhere
            q = q.where(func.to_tsvector("english", Review.text).op("@@")(func.plainto_tsquery("english", search)))
        else:
            q = q.where(Review.text.ilike(f"%{search}%"))
    if sentiment:
        q = q.where(or_(Review.sentiment == sentiment, Review.corrected_sentiment == sentiment))
    if topic:  # denormalized topics_str column — SQL-side, correct totals
        q = q.where(Review.topics_str.like(f"%{topic}%"))
    if source:
        q = q.where(Review.source == source)
    if rating_min is not None:
        q = q.where(Review.rating >= rating_min)
    if rating_max is not None:
        q = q.where(Review.rating <= rating_max)
    if date_from is not None:
        q = q.where(Review.created_at >= date_from)
    if date_to is not None:
        q = q.where(Review.created_at <= date_to)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.execute(q.offset((page - 1) * limit).limit(limit)).scalars().all()
    return {"total": total, "page": page, "limit": limit, "items": [_serialize(r) for r in rows]}


@router.get("/dashboard/summary")
@limiter.limit("60/minute")
def summary(request: Request, db: Session = Depends(get_db)):
    cached = db.get(AggregateCache, "dashboard")
    if cached:
        return {**cached.payload, "computed_at": cached.computed_at.isoformat(), "cached": True}
    return {"cached": False, "message": "No imports yet — upload data first."}


@router.get("/dashboard/narrative")
@limiter.limit("60/minute")
def narrative(request: Request, db: Session = Depends(get_db)):
    cached = db.get(AggregateCache, "dashboard")
    if not cached:
        return {"narrative": "No data yet. Upload reviews to generate a summary."}
    return {"narrative": template_narrative(cached.payload)}
