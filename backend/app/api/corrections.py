from fastapi import APIRouter, Depends, Query, Request, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.ratelimit import limiter
from app.db import get_db
from app.models.review import Review, AggregateCache
from app.services.aggregates import compute_summary

router = APIRouter()


class Correction(BaseModel):
    sentiment: str | None = None
    topics: list[str] | None = None


@router.patch("/reviews/{review_id}/correction")
@limiter.limit("60/minute")
def correct(request: Request, review_id: str, body: Correction, x_api_key: str | None = Header(None), db: Session = Depends(get_db)):
    if x_api_key != settings.api_key:
        raise HTTPException(401, "Invalid API key (X-API-Key)")
    r = db.get(Review, review_id)
    if not r:
        return {"error": "review not found"}
    if body.sentiment:
        if body.sentiment not in ("positive", "neutral", "negative"):
            raise HTTPException(400, "sentiment must be positive|neutral|negative")
        r.corrected_sentiment = body.sentiment
    if body.topics is not None:
        r.corrected_topics = body.topics
    # Keep denormalized filter column + cached aggregates consistent with the
    # effective (corrected) values, so filters and dashboard agree with the table.
    effective_topics = r.corrected_topics if r.corrected_topics is not None else (r.topics or [])
    r.topics_str = ",".join(effective_topics)
    db.flush()
    db.merge(AggregateCache(key="dashboard", payload=compute_summary(db)))
    # Trends buckets embed sentiment — a correction invalidates them; next GET recomputes.
    db.execute(delete(AggregateCache).where(AggregateCache.key.like("trends:%")))
    db.commit()
    return {"id": r.id, "sentiment": r.corrected_sentiment or r.sentiment}


@router.get("/corrections/accuracy")
@limiter.limit("60/minute")
def accuracy(request: Request, db: Session = Depends(get_db), last_n: int = Query(100, ge=1, le=1000)):
    rows = db.execute(select(Review).where(Review.corrected_sentiment.is_not(None)).order_by(Review.created_at.desc()).limit(last_n)).scalars().all()
    reviewed = len(rows)
    correct = sum(1 for r in rows if r.sentiment == r.corrected_sentiment)
    return {
        "reviewed": reviewed,
        "correct": correct,
        "accuracy": round(correct / reviewed, 3) if reviewed else None,
        "window": last_n,
    }
