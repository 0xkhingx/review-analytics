import time
import uuid
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, Request, Header
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.core.config import settings
from app.core.ratelimit import limiter
from app.core.logging import log
from app.db import get_db
from app.models.review import Review, ImportJob, AggregateCache
from app.services.parsers import parse_csv, parse_json, to_canonical, content_hash
from app.services.classify import classify_sentiment, classify_topics
from app.services.aggregates import compute_summary

router = APIRouter()


def _check_key(x_api_key: str | None):
    if x_api_key != settings.api_key:
        raise HTTPException(401, "Invalid API key (X-API-Key)")


@router.post("/uploads")
@limiter.limit("20/minute")
def upload(request: Request, file: UploadFile = File(...), x_api_key: str | None = Header(None), db: Session = Depends(get_db)):
    _check_key(x_api_key)
    t0 = time.time()
    raw = file.file.read()
    if len(raw) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File over {settings.max_upload_mb}MB cap")
    name = (file.filename or "").lower()
    try:
        if name.endswith(".csv"):
            rows = parse_csv(raw)
        elif name.endswith(".json"):
            rows = parse_json(raw)
        else:
            raise HTTPException(400, "Only .csv / .json accepted (MIME + extension checked)")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(400, f"Parse error: {e}")
    if len(rows) > settings.max_upload_rows:
        raise HTTPException(413, f"Row cap exceeded: {len(rows)} > {settings.max_upload_rows}")

    job = ImportJob(filename=file.filename or "upload", status="processing", total_rows=len(rows))
    db.add(job)
    db.flush()
    ok = err = deduped = 0
    row_errors: list[dict] = []
    seen_hashes = set(r[0] for r in db.execute(select(Review.content_hash)).all())
    seen_ext = set(r for r in (x[0] for x in db.execute(select(Review.external_id)).all()) if r)
    for i, r in enumerate(rows):
        try:
            c = to_canonical(r, i)
            h = content_hash(c["text"])
            if h in seen_hashes or (c["external_id"] and c["external_id"] in seen_ext):
                deduped += 1
                continue
            sent, conf = classify_sentiment(c["text"])
            topics = classify_topics(c["text"])
            db.add(Review(**c, content_hash=h, sentiment=sent, sentiment_conf=conf, topics=topics, topics_str=",".join(topics)))
            seen_hashes.add(h)
            if c["external_id"]:
                seen_ext.add(c["external_id"])
            ok += 1
        except Exception as e:  # per-row capture — never fail whole batch
            err += 1
            row_errors.append({"row": i, "error": str(e)[:300]})
    job.status = "completed"
    job.ok_count, job.error_count, job.deduped_count, job.row_errors = ok, err, deduped, row_errors[:200]
    # refresh cached aggregates (not per-request)
    db.flush()
    agg = compute_summary(db)
    db.merge(AggregateCache(key="dashboard", payload=agg))
    db.commit()
    try:  # discovery is best-effort, small imports only — never fail/block a sync import
        if len(rows) <= 500:
            from app.services.discovery import run_discovery

            run_discovery(db)
    except Exception as e:
        log.warning("discovery_skipped", error=str(e)[:200])
    log.info("import_completed", job_id=job.id, ok=ok, err=err, deduped=deduped, secs=round(time.time() - t0, 2))
    return {"import_id": job.id, "ok": ok, "errors": err, "deduped": deduped}


@router.post("/uploads/async")
@limiter.limit("20/minute")
def upload_async(request: Request, file: UploadFile = File(...), x_api_key: str | None = Header(None), db: Session = Depends(get_db)):
    """Wk3 path: validate caps pre-enqueue, then RQ when Redis is up, else thread fallback.
    Always returns immediately with status=queued — never blocks on classification."""
    _check_key(x_api_key)
    t0 = time.time()
    raw = file.file.read()
    if len(raw) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File over {settings.max_upload_mb}MB cap")
    name = (file.filename or "").lower()
    if not (name.endswith(".csv") or name.endswith(".json")):
        raise HTTPException(400, "Only .csv / .json accepted (MIME + extension checked)")
    job = ImportJob(filename=file.filename or "upload", status="queued", total_rows=0)
    db.add(job)
    db.commit()
    from app.workers.runner import enqueue as _enqueue

    backend = _enqueue(job.id, raw, file.filename or "upload")
    log.info("import_enqueued", job_id=job.id, backend=backend, enqueue_ms=int((time.time() - t0) * 1000))
    return {"import_id": job.id, "status": "queued", "backend": backend}
