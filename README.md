# Review Intelligence

Upload customer reviews (CSV/JSON) → validate/dedup → classify sentiment + topics → dashboard with search/filters/trends.

## Architecture

```
Next.js (shadcn-style UI) ──REST──▶ FastAPI ──▶ Neon Postgres (Alembic)
                                        │  └─▶ RQ/Upstash Redis ──▶ worker (classify + discovery)
                                        └─▶ aggregates_cache (dashboard / trends / clusters)
```

- **Ingest:** `POST /api/uploads` (sync) or `/uploads/async` (RQ, thread fallback locally).
  Caps enforced pre-parse: 10MB, 50k rows, CSV/JSON only. Per-row error capture —
  200 stored per import, 50 served per request; one bad row never fails the batch.
- **Canonical schema:** `reviews(id, source, external_id, author, text, rating,
  created_at, metadata, content_hash, sentiment(+conf), topics[], topics_str,
  open_cluster, corrected_*)`. Dedup on `content_hash` + `(source, external_id)`.
- **ML (no paid LLM in critical path):** TF-IDF + logistic regression sentiment
  (DistilBERT-swappable behind `classify_sentiment()`); keyword-rule fixed topics
  `delivery|pricing|support|quality|other`; open discovery via sBERT + HDBSCAN
  (KMeans fallback, offline-skip) in `services/discovery.py`.
- **Reads:** Postgres FTS (`to_tsvector`, GIN-ready) with ILIKE fallback on sqlite;
  topic/date/source/rating filters are SQL-side with correct paginated totals.
  Dashboard, trends, and clusters are served from `aggregates_cache`, refreshed on
  import and via `POST /api/dashboard/refresh` — never recomputed per request.
- **Trust:** reviewer overrides via `PATCH /reviews/{id}/correction`; rolling accuracy
  at `GET /api/corrections/accuracy`. Narrative is template-based off aggregates.

## Setup

```bash
cd backend
cp .env.example .env   # set DATABASE_URL (Neon), REDIS_URL (Upstash), API_KEY
pip install -r requirements.txt
alembic upgrade head   # prod; dev auto-creates tables
uvicorn app.main:app --reload --port 8001
rq worker --url $REDIS_URL   # prod async; local dev uses thread fallback
python seed.py               # sample_reviews.csv + stress_10k.csv
cd ../frontend
npm install && npm run dev   # serves on :3001, talks to :8001 by default
```

Local URLs: API `http://localhost:8001` (Swagger at `/docs`, health at `/health`),
app at `http://localhost:3001`. (8000/3000 are commonly taken — the repo defaults
to 8001/3001; override with `NEXT_PUBLIC_API` + `FRONTEND_ORIGIN` if you change them.)

## API

| Endpoint | Auth | Notes |
|---|---|---|
| `POST /api/uploads` | API key | sync classify, returns ok/errors/deduped |
| `POST /api/uploads/async` | API key | enqueue (`rq`\|`thread`), immediate `{import_id, queued}` |
| `GET /api/imports/{id}` | — (60/min) | queued/processing/completed/failed + counts + row_errors |
| `DELETE /api/imports/{id}` | — (30/min) | removes import record on request (privacy) |
| `GET /api/reviews?…` | — (60/min) | search, sentiment, topic, source, rating_min/max, date_from/to, page/limit |
| `PATCH /reviews/{id}/correction` | API key | sentiment + topics override |
| `GET /api/corrections/accuracy` | — | rolling accuracy over last N |
| `GET /api/dashboard/summary` | — | cached |
| `GET /api/dashboard/trends?granularity&days` | — | cached series |
| `GET /api/dashboard/clusters` | — | open-topic clusters |
| `POST /api/dashboard/refresh` | API key | recompute all caches + discovery |

Rate limits via SlowAPI; CORS locked to `FRONTEND_ORIGIN`; secrets env-only;
ORM-only queries; Dependabot enabled (`.github/dependabot.yml`).

## Correction loop accuracy

Rolling accuracy over the last N corrected reviews (`reviewed/correct`), shown on the
dashboard next to the aggregates. Current seed: no production corrections yet — override
predictions from the Reviews page (pencil icon) and watch
`/api/corrections/accuracy` move. Known weak spots: short/ambiguous texts (baseline
leans neutral/positive), sarcasm; the loop + overrides are the mitigation, and the
DistilBERT swap point is `services/classify.py::classify_sentiment`.

Semantics guarantee: corrections are effective values, not annotations. The dashboard
counts `COALESCE(corrected, predicted)`, the topic filter matches corrected topics
(`topics_str` is rebuilt on every PATCH), trend buckets use effective sentiment (trend
caches are invalidated on correction and recomputed on next read), and each correction
refreshes the cached summary — so the table, the filters, the trends, and the aggregates
can never disagree. Trends are served only for precomputed `day|week x 7|30|90` combos.

## Case study numbers (measured here)

- 10k-row stress file (250 unique): sync blocks ~1.6s; async enqueue ~156ms
  steady-state, worker wall ~2.5s, lifecycle queued → processing → completed.
- First async enqueue after boot pays a one-off ~2s Redis probe when none is configured.
- Frontend: `next build` clean; backend: `pytest` 6 passed (unit + full pipeline + async + auth).

## Privacy

Uploads may contain PII inside review text (names, emails). Data is stored only to
serve your dashboard; `DELETE /api/imports/{id}` removes the import record on request —
email the operator and derived rows for that import are removed too. No data is sent to
third-party LLM APIs (narrative is local templates).

## Live demo

TODO: Vercel (frontend) + Render/Railway (API + worker) links. Record a 2-min backup video.

## Not built (deliberate)

Semantic/vector search (promote only on a concrete FTS failure), paid LLM in the critical
path, multi-tenant billing (single API key; scope queries per-owner if that changes).
