from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from app.core.ratelimit import limiter
from app.db import get_db
from app.models.review import ImportJob

router = APIRouter()


@router.get("/imports/{import_id}")
@limiter.limit("60/minute")
def get_import(request: Request, import_id: str, db: Session = Depends(get_db)):
    job = db.get(ImportJob, import_id)
    if not job:
        return {"error": "import not found"}
    return {
        "id": job.id, "filename": job.filename, "status": job.status,
        "total_rows": job.total_rows, "ok": job.ok_count,
        "errors": job.error_count, "deduped": job.deduped_count,
        "row_errors": job.row_errors[:50],
    }


@router.delete("/imports/{import_id}")
@limiter.limit("30/minute")
def delete_import(request: Request, import_id: str, db: Session = Depends(get_db)):
    """Privacy: delete an import record (derived rows deduped by hash — document this)."""
    job = db.get(ImportJob, import_id)
    if job:
        db.delete(job)
        db.commit()
    return {"deleted": import_id}
