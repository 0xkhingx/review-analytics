"""RQ worker job: same parse->dedup->classify as sync path, with lifecycle tracking."""
from sqlalchemy import select
from app.db import SessionLocal
from app.models.review import Review, ImportJob, AggregateCache
from app.services.parsers import parse_csv, parse_json, to_canonical, content_hash
from app.services.classify import classify_sentiment, classify_topics
from app.services.aggregates import compute_summary
from app.core.logging import log


def process_bytes(job_id: str, raw: bytes, filename: str):
    db = SessionLocal()
    try:
        job = db.get(ImportJob, job_id)
        job.status = "processing"
        db.commit()
        rows = parse_csv(raw) if filename.lower().endswith(".csv") else parse_json(raw)
        from app.core.config import settings as _settings

        if len(rows) > _settings.max_upload_rows:
            raise ValueError(f"Row cap exceeded: {len(rows)} > {_settings.max_upload_rows}")
        job.total_rows = len(rows)
        db.commit()
        ok = err = deduped = 0
        errors: list[dict] = []
        seen = set(r[0] for r in db.execute(select(Review.content_hash)).all())
        seen_ext = set(r for r in (x[0] for x in db.execute(select(Review.external_id)).all()) if r)
        for i, r in enumerate(rows):
            try:
                c = to_canonical(r, i)
                h = content_hash(c["text"])
                if h in seen or (c["external_id"] and c["external_id"] in seen_ext):
                    deduped += 1
                    continue
                s, conf = classify_sentiment(c["text"])
                topics = classify_topics(c["text"])
                db.add(Review(**c, content_hash=h, sentiment=s, sentiment_conf=conf, topics=topics, topics_str=",".join(topics)))
                seen.add(h)
                if c["external_id"]:
                    seen_ext.add(c["external_id"])
                ok += 1
                if i % 1000 == 0:
                    db.commit()
            except Exception as e:
                err += 1
                errors.append({"row": i, "error": str(e)[:300]})
        job.status = "completed"
        job.ok_count, job.error_count, job.deduped_count, job.row_errors = ok, err, deduped, errors[:200]
        db.flush()
        db.merge(AggregateCache(key="dashboard", payload=compute_summary(db)))
        db.commit()
        try:  # Wk5 discovery is best-effort — never fail an import offline
            from app.services.discovery import run_discovery

            run_discovery(db)
        except Exception as e:
            log.warning("discovery_skipped", error=str(e)[:200])
        log.info("worker_import_completed", job_id=job_id, ok=ok, err=err)
    except Exception as e:
        job = db.get(ImportJob, job_id)
        if job:
            job.status = "failed"
            job.row_errors = [{"row": -1, "error": str(e)[:300]}]
            db.commit()
        log.error("worker_import_failed", job_id=job_id, error=str(e))
    finally:
        db.close()
