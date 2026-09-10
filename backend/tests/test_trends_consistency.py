"""Analytics-consistency slice: trends honor corrections, sync discovery safe, served keys."""
H = {"X-API-Key": "dev-key-change-me"}


def _upload_sample(client):
    r = client.post("/api/uploads", files={"file": ("t.csv", open("sample_reviews.csv", "rb"), "text/csv")}, headers=H)
    assert r.status_code == 200, r.text
    return r.json()


def _neg_total(client):
    t = client.get("/api/dashboard/trends?granularity=day&days=90").json()
    assert "series" in t, t
    return sum(b["negative"] for b in t["series"])


def test_trends_follow_corrections(client):
    _upload_sample(client)
    assert _neg_total(client) >= 0
    items = client.get("/api/reviews?limit=100").json()["items"]
    target = next(x for x in items if x["sentiment"] != "negative")
    before = _neg_total(client)
    rc = client.patch(f"/api/reviews/{target['id']}/correction", json={"sentiment": "negative"}, headers=H)
    assert rc.status_code == 200, rc.text
    assert _neg_total(client) == before + 1


def test_trends_rejects_unserved_combo(client):
    _upload_sample(client)
    assert client.get("/api/dashboard/trends?granularity=day&days=60").status_code == 400
    assert client.get("/api/dashboard/trends?granularity=day&days=30").status_code == 200


def test_sync_upload_survives_offline_discovery(client):
    body = _upload_sample(client)  # <=500 rows -> discovery attempted, skipped offline
    assert body["ok"] > 0
    cl = client.get("/api/dashboard/clusters").json()
    assert "clusters" in cl  # [] with message when embeddings unavailable
