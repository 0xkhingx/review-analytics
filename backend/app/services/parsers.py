import csv
import hashlib
import io
import json
import re
from datetime import datetime

WS = re.compile(r"\s+")
REQUIRED_TEXT_KEYS = {"text", "review", "body", "comment", "content"}


def normalize_text(t: str) -> str:
    return WS.sub(" ", (t or "").strip().lower())


def content_hash(text: str) -> str:
    return hashlib.sha256(normalize_text(text).encode()).hexdigest()


def parse_csv(raw: bytes) -> list[dict]:
    text = raw.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV has no header row")
    return [dict(r) for r in reader]


def parse_json(raw: bytes) -> list[dict]:
    data = json.loads(raw.decode("utf-8"))
    if isinstance(data, dict) and "reviews" in data:
        data = data["reviews"]
    if not isinstance(data, list):
        raise ValueError("JSON must be an array of review objects")
    return data


def to_canonical(row: dict, idx: int) -> dict:
    """Map flexible column names -> canonical schema. Raises ValueError per-row on failure."""
    low = {(k or "").strip().lower(): v for k, v in row.items()}
    text = next((low.get(k) for k in REQUIRED_TEXT_KEYS if low.get(k)), None)
    if not text or not str(text).strip():
        raise ValueError(f"row {idx}: missing review text")
    created = low.get("created_at") or low.get("date") or low.get("timestamp")
    try:
        created_at = datetime.fromisoformat(str(created)) if created else datetime.utcnow()
    except Exception:
        raise ValueError(f"row {idx}: bad created_at '{created}'")
    rating = low.get("rating") or low.get("stars") or low.get("score")
    try:
        rating = float(rating) if rating not in (None, "") else None
    except Exception:
        raise ValueError(f"row {idx}: bad rating '{rating}'")
    return {
        "source": str(low.get("source") or "upload"),
        "external_id": str(low.get("external_id") or low.get("id") or "") or None,
        "author": str(low.get("author") or low.get("user") or "") or None,
        "text": str(text).strip(),
        "rating": rating,
        "created_at": created_at,
        "metadata": {k: v for k, v in low.items()},
    }
