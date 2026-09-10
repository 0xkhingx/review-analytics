"""Wk5 open topic discovery: cluster recent unclustered reviews, persist ids + summaries."""
from collections import Counter
from sqlalchemy import select, func
from app.models.review import Review, AggregateCache
from app.services.classify import discover_clusters
from app.core.logging import log

STOP = {"the", "and", "was", "for", "with", "this", "that", "have", "from", "they", "your", "about", "there", "which"}


def _top_terms(texts: list[str], n: int = 5) -> list[str]:
    c = Counter(w.strip(".,!?()\"'").lower() for t in texts for w in t.split())
    return [w for w, _ in [(w, c) for w, c in c.most_common(40) if len(w) > 4 and w not in STOP][:n]]


def run_discovery(db, batch_cap: int = 2000) -> dict:
    rows = db.execute(
        select(Review).where(Review.open_cluster.is_(None)).order_by(Review.created_at.desc()).limit(batch_cap)
    ).scalars().all()
    if len(rows) < 10:
        return {"status": "skipped", "reason": "need >=10 unclustered reviews", "pending": len(rows)}
    texts = [r.text for r in rows]
    labels = discover_clusters(texts)
    if set(labels) <= {-1}:
        return {"status": "skipped", "reason": "embeddings unavailable offline", "pending": len(rows)}
    base = (db.scalar(select(func.max(Review.open_cluster))) or -1) + 1
    by_cluster: dict[int, list] = {}
    for r, lb in zip(rows, labels):
        if lb == -1:
            continue
        cid = base + int(lb)
        r.open_cluster = cid
        by_cluster.setdefault(cid, []).append(r)
    db.flush()
    clusters = []
    for cid, members in sorted(by_cluster.items()):
        sents = Counter(m.sentiment for m in members)
        clusters.append({
            "id": cid, "size": len(members),
            "top_terms": _top_terms([m.text for m in members]),
            "neg_share": round(sents.get("negative", 0) / len(members), 3),
        })
    prev = db.get(AggregateCache, "clusters")
    merged = (prev.payload.get("clusters", []) if prev else []) + clusters
    db.merge(AggregateCache(key="clusters", payload={"clusters": merged[-50:]}))
    db.commit()
    log.info("discovery_completed", clusters=len(clusters), members=sum(len(v) for v in by_cluster.values()))
    return {"status": "ok", "clusters": len(clusters), "members": sum(len(v) for v in by_cluster.values())}
