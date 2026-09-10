"""Full pipeline: upload -> reviews -> correction -> accuracy -> trends -> clusters."""
H = {"X-API-Key": "dev-key-change-me"}


def test_pipeline(client):
    r = client.post("/api/uploads", files={"file": ("t.csv", open("sample_reviews.csv", "rb"), "text/csv")}, headers=H)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ok"] > 0

    rv = client.get("/api/reviews?limit=5", headers=H).json()
    assert rv["total"] == body["ok"]
    rid = rv["items"][0]["id"]

    rc = client.patch(f"/api/reviews/{rid}/correction", json={"sentiment": "negative", "topics": ["support"]}, headers=H)
    assert rc.status_code == 200, rc.text

    acc = client.get("/api/corrections/accuracy").json()
    assert acc["reviewed"] >= 1 and acc["accuracy"] is not None

    s = client.get("/api/dashboard/summary").json()
    assert s["cached"] is True and s["total"] == body["ok"]

    t = client.get("/api/dashboard/trends?granularity=day&days=90").json()
    assert "series" in t and sum(b["total"] for b in t["series"]) == body["ok"]

    cl = client.get("/api/dashboard/clusters").json()
    assert "clusters" in cl

    # topic filter is SQL-side: positive-topic query can't exceed total
    f = client.get("/api/reviews?topic=delivery").json()
    assert f["total"] <= body["ok"]


def test_async_lifecycle(client):
    r = client.post("/api/uploads/async", files={"file": ("t.csv", open("sample_reviews.csv", "rb"), "text/csv")}, headers=H)
    assert r.status_code == 200
    jid = r.json()["import_id"]
    import time
    for _ in range(60):
        j = client.get(f"/api/imports/{jid}").json()
        if j["status"] in ("completed", "failed"):
            break
        time.sleep(0.5)
    assert j["status"] == "completed", j


def test_auth_required(client):
    r = client.post("/api/uploads", files={"file": ("t.csv", b"a,b\nc,d", "text/csv")})
    assert r.status_code == 401
    r = client.get("/api/dashboard/summary")
    assert r.status_code in (200, 429)  # reads are public + rate-limited
