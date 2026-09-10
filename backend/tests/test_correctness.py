"""Correctness slice: corrections propagate, dedup/idempotency, caps, lifecycle."""
H = {"X-API-Key": "dev-key-change-me"}


def _upload_sample(client):
    r = client.post("/api/uploads", files={"file": ("t.csv", open("sample_reviews.csv", "rb"), "text/csv")}, headers=H)
    assert r.status_code == 200, r.text
    return r.json()


def test_correction_changes_summary_and_topic_filter(client):
    body = _upload_sample(client)
    before = client.get("/api/dashboard/summary").json()
    neg_before = before["by_sentiment"].get("negative", 0)

    items = client.get("/api/reviews?limit=100").json()["items"]
    target = next(x for x in items if x["sentiment"] != "negative")
    rc = client.patch(
        f"/api/reviews/{target['id']}/correction",
        json={"sentiment": "negative", "topics": ["pricing"]},
        headers=H,
    )
    assert rc.status_code == 200, rc.text

    after = client.get("/api/dashboard/summary").json()
    assert after["total"] == body["ok"] == before["total"]
    assert after["by_sentiment"].get("negative", 0) == neg_before + 1
    assert after["by_topic"].get("pricing", 0) >= 1

    f = client.get("/api/reviews?topic=pricing").json()
    assert f["total"] >= 1
    assert target["id"] in {x["id"] for x in f["items"]}


def test_reupload_is_idempotent(client):
    first = _upload_sample(client)
    assert first["ok"] > 0
    second = _upload_sample(client)
    assert second["ok"] == 0
    assert second["deduped"] > 0


def test_row_cap_rejects(client, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "max_upload_rows", 1)
    r = client.post("/api/uploads", files={"file": ("t.csv", open("sample_reviews.csv", "rb"), "text/csv")}, headers=H)
    assert r.status_code == 413


def test_refresh_requires_key_and_recomputes(client):
    _upload_sample(client)
    assert client.post("/api/dashboard/refresh").status_code == 401
    r = client.post("/api/dashboard/refresh", headers=H)
    assert r.status_code == 200, r.text
    assert "dashboard" in r.json() and "discovery" in r.json()


def test_delete_import_removes_record(client):
    body = _upload_sample(client)
    assert client.delete(f"/api/imports/{body['import_id']}").status_code == 200
    assert client.get(f"/api/imports/{body['import_id']}").json().get("error") == "import not found"


def test_discovery_skips_with_few_reviews(client):
    from app.db import SessionLocal
    from app.services.discovery import run_discovery

    db = SessionLocal()
    try:
        assert run_discovery(db)["status"] == "skipped"
    finally:
        db.close()
