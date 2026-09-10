from collections import Counter
from datetime import datetime, timedelta
from sqlalchemy import select, func
from app.models.review import Review


def compute_summary(db) -> dict:
    total = db.scalar(select(func.count(Review.id))) or 0
    # Effective values: reviewer corrections win over model predictions, so the
    # dashboard agrees with the reviews table (H1 fix).
    eff_sent = func.coalesce(Review.corrected_sentiment, Review.sentiment)
    by_sent = dict(db.execute(select(eff_sent, func.count()).group_by(eff_sent)).all())
    # Effective topics per row: corrected_topics if set, else model topics.
    topic_rows = db.execute(select(Review.topics, Review.corrected_topics)).all()
    topics = Counter(t for ts, cts in topic_rows for t in (cts if cts is not None else (ts or [])))
    # week-over-week: last 7d vs prior 7d share of negatives
    now = datetime.utcnow()
    cur = db.scalar(select(func.count(Review.id)).where(Review.created_at >= now - timedelta(days=7))) or 0
    prev = db.scalar(select(func.count(Review.id)).where(Review.created_at.between(now - timedelta(days=14), now - timedelta(days=7)))) or 0
    wow_delta = (cur - prev) / prev if prev else 0.0
    # trending terms: naive top tokens from recent negatives
    recent = [r[0].lower() for r in db.execute(select(Review.text).order_by(Review.created_at.desc()).limit(500)).all()]
    stop = {"the", "and", "was", "for", "with", "this", "that", "have", "from", "they", "your"}
    terms = Counter(w.strip(".,!?") for t in recent for w in t.split() if len(w) > 4 and w not in stop)
    return {
        "total": total,
        "by_sentiment": by_sent,
        "by_topic": dict(topics.most_common(10)),
        "wow_volume_delta": round(wow_delta, 3),
        "trending_terms": [w for w, _ in terms.most_common(10)],
    }


def compute_trends(db, granularity: str = "day", days: int = 30) -> dict:
    """Bucketed sentiment counts over trailing `days`. Computed on refresh, served from cache.
    Buckets use effective sentiment (corrections win), matching compute_summary."""
    since = datetime.utcnow() - timedelta(days=days)
    eff_sent = func.coalesce(Review.corrected_sentiment, Review.sentiment)
    rows = db.execute(
        select(Review.created_at, eff_sent).where(Review.created_at >= since)
    ).all()
    buckets: dict[str, dict] = {}
    for created, sent in rows:
        if not created:
            continue
        if granularity == "week":
            key = (created - timedelta(days=created.weekday())).strftime("%Y-%m-%d")
        else:
            key = created.strftime("%Y-%m-%d")
        b = buckets.setdefault(key, {"date": key, "positive": 0, "neutral": 0, "negative": 0, "total": 0})
        b[sent if sent in ("positive", "neutral", "negative") else "neutral"] += 1
        b["total"] += 1
    return {"granularity": granularity, "days": days, "series": [buckets[k] for k in sorted(buckets)]}


def template_narrative(agg: dict) -> str:
    s = agg.get("by_sentiment", {})
    tot = agg.get("total", 0) or 1
    neg_share = s.get("negative", 0) / tot * 100
    top_topic = max(agg.get("by_topic", {}).items(), key=lambda x: x[1], default=("none", 0))[0]
    wow = agg.get("wow_volume_delta", 0) * 100
    direction = "up" if wow >= 0 else "down"
    return (
        f"{tot} reviews analysed. {neg_share:.1f}% negative. "
        f"Volume {direction} {abs(wow):.1f}% week-over-week. Top issue area: {top_topic}."
    )
